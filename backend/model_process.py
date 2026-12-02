"""One owned native child process keeps NanoJev off the simulation thread."""
from __future__ import annotations
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time


def model_worker(model_path,threads=4):
    try:
        from inference.nanojev import NanoJev
        model=NanoJev(model_path,threads=threads,embedding_storage='source')
        model.load()
        print(json.dumps({'ready':model.status()}),flush=True)
    except Exception as exc:
        print(json.dumps({'fatal':str(exc),'memory_protection':memory_failure(exc)}),flush=True)
        return 1
    for line in sys.stdin:
        try:
            request=json.loads(line)
            if request.get('op')=='shutdown':break
            print(json.dumps({'id':request['id'],'started':True}),flush=True)
            result=model.choose(request['state'],request['candidates'],request['question'])
            print(json.dumps({'id':request['id'],'result':result}),flush=True)
        except Exception as exc:
            if memory_failure(exc):
                print(json.dumps({'fatal':'内存保护：本地推理申请的内存超过预算，已释放引擎。','memory_protection':True}),flush=True)
                return 2
            print(json.dumps({'id':request.get('id') if isinstance(request,dict) else None,'error':str(exc)}),flush=True)
    return 0


def memory_failure(exc):
    return isinstance(exc,MemoryError) or any(word in str(exc).lower() for word in
        ('not enough memory','out of memory','paging file is too small','页面文件太小'))


class ModelBroker:
    def __init__(self,model_path,log_dir,threads=4,memory_guard=None):
        self.model_path=Path(model_path).resolve()
        self.loaded=False;self.failed=False;self.error=None;self.calls=0;self.requests=0
        self.ready_info={};self.outstanding={};self.timed_out=set();self.results=queue.Queue();self.lock=threading.Lock()
        self.memory_guard=memory_guard;self.process=None;self.reader=None;self.log=None
        if memory_guard:
            from .memory_guard import MemoryBudgetError
            try:memory_guard.admit_model()
            except MemoryBudgetError as exc:
                self.failed=True;self.error=str(exc);return
        Path(log_dir).mkdir(parents=True,exist_ok=True)
        self.log=open(Path(log_dir)/'model-runtime.log','a',encoding='utf-8')
        command=[sys.executable,'--model-worker'] if getattr(sys,'frozen',False) else [sys.executable,'-m','backend.service','--model-worker']
        command+=['--models',str(self.model_path),'--threads',str(threads)]
        env=os.environ.copy()
        env.update(PYTHONUNBUFFERED='1',PYTHONIOENCODING='utf-8',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',
                   OMP_WAIT_POLICY='PASSIVE',KMP_BLOCKTIME='0')
        self.process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,
                                      text=True,encoding='utf-8',bufsize=1,env=env,
                                      creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        self.reader=threading.Thread(target=self._read,daemon=True);self.reader.start()

    def _read(self):
        try:
            for line in self.process.stdout:
                try:message=json.loads(line)
                except json.JSONDecodeError:
                    self.log.write(line);self.log.flush();continue
                self._receive(message)
        finally:
            if self.process.poll() is not None:
                self.failed=True;self.loaded=False
                self.error=self.error or '本地推理进程已退出'
                with self.lock:
                    for rid in self.outstanding:self.results.put({'id':rid,'error':self.error})
                    self.outstanding.clear()

    def _receive(self,message):
        if 'ready' in message:
            if not self.failed:self.loaded=True;self.ready_info=message['ready']
            return
        if 'fatal' in message:
            self.error=message['fatal'];self.failed=True;self.loaded=False
            if message.get('memory_protection') and self.memory_guard:self.memory_guard.reason=self.error
            return
        now=time.monotonic();rid=message.get('id')
        with self.lock:
            if message.get('started'):
                timing=self.outstanding.get(rid)
                if timing is not None and timing['started'] is None:timing['started']=now
                return
            timing=self.outstanding.pop(rid,None);self.timed_out.discard(rid)
        if 'result' in message:
            self.calls+=1
            if timing is not None and timing['started'] is not None:
                message['result']['queue_seconds']=timing['started']-timing['submitted']
                message['result']['round_trip_seconds']=now-timing['submitted']
        self.results.put(message)

    def available(self):
        with self.lock:return self.loaded and not self.failed and len(self.outstanding)<3

    def submit(self,request):
        if not self.available():return False
        payload={'id':request['id'],'state':request['state'],'candidates':[{'id':o['id'],'text':o['text']} for o in request['options']], 'question':request['question']}
        try:
            with self.lock:
                self.outstanding[request['id']]={'submitted':time.monotonic(),'started':None}
                self.process.stdin.write(json.dumps(payload,ensure_ascii=True)+'\n');self.process.stdin.flush()
                self.requests+=1
            return True
        except (BrokenPipeError,OSError):
            with self.lock:self.outstanding.pop(request['id'],None)
            self.failed=True;self.error='无法连接本地 NanoJev 进程';return False

    def poll(self):
        now=time.monotonic()
        with self.lock:
            for rid,timing in self.outstanding.items():
                running=timing['started'] is not None
                elapsed=now-(timing['started'] if running else timing['submitted'])
                if elapsed>(12 if running else 30) and rid not in self.timed_out:
                    reason='本地实际推理超过 12 秒期限' if running else '本地推理排队等待超过 30 秒期限'
                    self.timed_out.add(rid);self.results.put({'id':rid,'error':reason+'；底层任务仍受在途上限约束'})
            hung=any(now-(t['started'] if t['started'] is not None else t['submitted'])>
                     (35 if t['started'] is not None else 45) for t in self.outstanding.values())
        if hung and not self.failed:
            self.failed=True;self.loaded=False;self.error='本地推理长时间无响应，已停止本次拥有的推理进程'
            self._terminate_owned()
        try:return self.results.get_nowait()
        except queue.Empty:return None

    def status(self):
        with self.lock:
            pending=len(self.outstanding)
            running=sum(t['started'] is not None for t in self.outstanding.values())
        return {**self.ready_info,'loaded':self.loaded,'error':self.error,'calls':self.calls,'pending':pending,
                'running':running,'queued':pending-running,'requests':self.requests,
                'provider':'local-nanojev','model':'C-Tianyu/NanoJev','offline':True,'device':'cpu'}

    def stop_for_memory(self,reason):
        self.failed=True;self.loaded=False;self.error=reason
        if self.process and self.process.poll() is None:self._terminate_owned()

    def _terminate_owned(self):
        # A Windows venv redirector has its own Python child. Stopping only the
        # redirector can leave the actual model resident after the parent exits.
        if os.name=='nt' and hasattr(self.process,'pid'):
            subprocess.run(['taskkill','/PID',str(self.process.pid),'/T','/F'],
                           creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,timeout=5)
        else:self.process.terminate()

    def close(self):
        if self.process is None:return
        if self.process.poll() is None:
            try:
                self.process.stdin.write('{"op":"shutdown"}\n');self.process.stdin.flush()
                self.process.wait(timeout=8)
            except (OSError,subprocess.TimeoutExpired):self._terminate_owned();self.process.wait(timeout=5)
        self.reader.join(timeout=1);self.log.close()
