"""Native localhost service. No browser, cloud, Docker or external runtime required."""
from __future__ import annotations
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import secrets
import signal
import socket
import sqlite3
import sys
import threading
import time
from urllib.parse import urlsplit,parse_qs


def main():
    # Frozen Python ignores PYTHONIOENCODING on some Windows launch paths.
    # The parent/worker protocol is UTF-8 even on a non-UTF-8 system locale.
    for stream in (sys.stdin,sys.stdout,sys.stderr):
        if stream is not None and hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8',errors='strict')
    ap=argparse.ArgumentParser()
    ap.add_argument('--model-worker',action='store_true')
    ap.add_argument('--models',default='models/nanojev')
    ap.add_argument('--data',default='data')
    ap.add_argument('--assets',default='frontend-dist')
    ap.add_argument('--threads',type=int,default=4)
    ap.add_argument('--port',type=int,default=0)
    ap.add_argument('--desktop-pid',type=int)
    ap.add_argument('--memory-bootstrap',action='store_true')
    ap.add_argument('--memory-job')
    ap.add_argument('--no-model',action='store_true',help='Explicit diagnostics only, never a shipping default')
    args=ap.parse_args()
    if args.memory_bootstrap:
        from .memory_guard import bootstrap_desktop
        print(json.dumps(bootstrap_desktop(args.desktop_pid)),flush=True)
        return 0
    if args.model_worker:
        from .model_process import model_worker
        return model_worker(args.models,args.threads)
    from .storage import Storage
    from .world import World
    from .model_process import ModelBroker
    from .replay import Recording
    from .memory_guard import MemoryGuard
    memory=MemoryGuard(Path(args.data)/'logs',args.desktop_pid,args.memory_job)
    storage=Storage(args.data)
    broker=None if args.no_model else ModelBroker(args.models,Path(args.data)/'logs',args.threads,memory)
    state_lock=threading.RLock()
    world=World(broker=broker)
    world.attach_journal(storage)
    token=secrets.token_urlsafe(32)
    asset_root=Path(args.assets).resolve()
    stop=threading.Event()
    active_slot='autosave'
    active_title='潮汐里'
    has_game=False
    recording=None
    memory_paused=False
    storage_error=None

    def pause_for_storage(exc):
        nonlocal storage_error
        world.paused=True;world.input_ttl=0
        if storage_error:return
        reason='磁盘空间不足' if getattr(exc,'sqlite_errorcode',None)==sqlite3.SQLITE_FULL else '存档目录暂时无法写入'
        storage_error=reason+'。小镇已暂停，当前进度仍在内存。请检查可用空间和目录权限，再点击保存；保存成功后可继续。'
        world.notice(storage_error,'error')
        print(json.dumps({'error':'Persistence failure: '+str(exc)}),file=sys.stderr,flush=True)

    storage.on_write_error=pause_for_storage

    def interrupt_recording():
        nonlocal recording
        if recording is None:return None
        interrupted=recording;recording=None
        try:return interrupted.abort()
        except OSError as exc:
            print(json.dumps({'error':'Partial recording could not flush: '+str(exc)}),file=sys.stderr,flush=True)
            return {'complete':False}

    def checkpoint(slot=None,title=None,state=None):
        nonlocal storage_error
        if storage_error:interrupt_recording()
        result=storage.save(slot if slot is not None else active_slot,title if title is not None else active_title,
                            world.export() if state is None else state)
        storage_error=None
        return result

    def finish_recording():
        nonlocal recording
        if storage_error:return interrupt_recording()
        result=recording.finish() if recording else None
        recording=None
        return result

    class Handler(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        def setup(self):
            super().setup()
            self.connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        def log_message(self,*args):pass

        def respond(self,status,value=None,*,data=None,mime='application/json; charset=utf-8'):
            body=data if data is not None else json.dumps(value,ensure_ascii=False,allow_nan=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Cache-Control','no-store' if mime.startswith('application/json') else 'max-age=3600')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'")
            self.end_headers()
            try:self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError):pass

        def authorized(self):
            origin=self.headers.get('Origin')
            expected=f'http://127.0.0.1:{server.server_port}'
            if origin and origin!=expected:return False
            provided=self.headers.get('Authorization','')
            return hmac.compare_digest(provided,'Bearer '+token)

        def do_GET(self):
            path=urlsplit(self.path).path
            if path=='/health':return self.respond(200,{'ok':True,'product':'JEV-NPC'})
            if path.startswith('/api/'):
                if not self.authorized():return self.respond(401,{'error':'本机会话已失效，请重新打开游戏'})
                with state_lock:
                    if path=='/api/state':return self.respond(200,{**world.snapshot(debug='debug=1' in self.path),'has_game':has_game,'recording':recording is not None,'memory':memory.status(),
                        'storage':{'error':storage_error,'pending_decisions':len(storage.pending_decisions),'pending_bytes':storage.pending_decision_bytes}})
                    if path=='/api/saves':return self.respond(200,{'saves':storage.list(),'data_dir':str(storage.root)})
                    if path=='/api/person':
                        from .profiles import person_profile
                        query=parse_qs(urlsplit(self.path).query,keep_blank_values=True);actor=query.get('actor',[''])[0]
                        if actor not in world.people:return self.respond(404,{'error':'这位居民不在当前小镇的名册中'})
                        try:
                            return self.respond(200,person_profile(world,actor,before=query.get('before',[None])[0],
                                **{key:query.get(key,[0])[0] for key in ('children','partners','wards')}))
                        except (TypeError,ValueError):return self.respond(400,{'error':'人物档案分页参数无效'})
                    if path=='/api/decisions':
                        query=parse_qs(urlsplit(self.path).query);actor=query.get('actor',[''])[0]
                        if actor not in world.people:return self.respond(404,{'error':'这位居民不在当前小镇的名册中'})
                        try:
                            return self.respond(200,storage.decision_page(world,actor,before=query.get('before',[None])[0],
                                               decision=query.get('decision',[None])[0],limit=query.get('limit',[30])[0]))
                        except (TypeError,ValueError):return self.respond(400,{'error':'记录分页参数无效'})
                    if path=='/api/context':
                        query=parse_qs(urlsplit(self.path).query)
                        target=query.get('target',[''])[0]
                        try:return self.respond(200,world.contexts(target,query.get('actor',['player'])[0]))
                        except ValueError as exc:return self.respond(400,{'error':str(exc)})
                return self.respond(404,{'error':'未知接口'})
            relative='index.html' if path=='/' else path.lstrip('/')
            file=(asset_root/relative).resolve()
            if not file.is_relative_to(asset_root) or not file.is_file():return self.respond(404,{'error':'文件不存在'})
            mime=mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
            if file.suffix=='.js':mime='text/javascript'
            self.respond(200,data=file.read_bytes(),mime=mime)

        def do_POST(self):
            nonlocal world,active_slot,active_title,has_game,broker,recording,memory_paused
            if not self.authorized():return self.respond(401,{'error':'本机会话已失效'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if length<1 or length>100000:return self.respond(413,{'error':'请求长度无效'})
                body=json.loads(self.rfile.read(length))
                path=urlsplit(self.path).path
                with state_lock:
                    if path=='/api/command':
                        if storage_error and not (body.get('op') in ('focus','mode','input') or body.get('op')=='pause' and body.get('value')):
                            raise ValueError(storage_error)
                        if memory_paused and body.get('op')=='pause' and not body.get('value'):
                            raise ValueError(broker.error if broker else memory.reason)
                        result=recording.command(body) if recording else world.command(body)
                    elif path=='/api/replay':
                        if body.get('start'):
                            if storage_error:raise ValueError(storage_error)
                            if not has_game:raise ValueError('请先进入一个小镇')
                            if recording:raise ValueError('当前已经在记录游玩')
                            file=Path(args.data)/'replays'/f'town-{world.id[:12]}-{time.time_ns()}.jsonl'
                            recording=Recording(world,file);result={'ok':True,'recording':True}
                        else:result={'ok':True,'recording':False,'saved':finish_recording()}
                    elif path=='/api/restart-model':
                        if storage_error:raise ValueError(storage_error)
                        finish_recording()
                        world.paused=True;world.invalidate_pending()
                        if broker:broker.close()
                        broker=ModelBroker(args.models,Path(args.data)/'logs',args.threads,memory)
                        memory_paused=broker.failed
                        world.broker=broker;world.pending={};result={'ok':True}
                    elif path=='/api/new':
                        slot=storage.valid_slot(body.get('slot','autosave'));title=str(body.get('title','潮汐里'))[:64]
                        replacement=World(seed=int(body.get('seed',2301)),player_name=body.get('name','旅人'),life_scale=body.get('life_scale',1),broker=broker)
                        replacement.people['player']['appearance']=max(0,min(8,int(body.get('appearance',0))))
                        replacement.paused=bool(memory_paused)
                        finish_recording()
                        if has_game:checkpoint()
                        result=checkpoint(slot,title,replacement.export())
                        replacement.attach_journal(storage)
                        world=replacement;active_slot=slot;active_title=title;has_game=True
                        result['ok']=True
                    elif path=='/api/save':
                        slot=storage.valid_slot(body.get('slot',active_slot));title=str(body.get('title',active_title))[:64]
                        result=checkpoint(slot,title)
                        active_slot=slot;active_title=title;result['ok']=True
                    elif path=='/api/load':
                        loaded=storage.restore_backup(body['slot'],body['backup']) if 'backup' in body else storage.load(body['slot'])
                        # Replace the world only after validation, so a damaged save never destroys the current session.
                        replacement=World(broker=broker,state=loaded)
                        finish_recording()
                        if has_game:checkpoint()
                        replacement.attach_journal(storage,fork=True)
                        if storage_error:raise ValueError(storage_error)
                        world=replacement;active_slot=body['slot'];has_game=True
                        active_title=next((s['title'] for s in storage.list() if s['slot']==active_slot),'潮汐里')
                        result={'ok':True}
                    elif path=='/api/delete-save':storage.remove(body['slot']);result={'ok':True}
                    elif path=='/api/shutdown':
                        finish_recording()
                        if has_game:checkpoint()
                        stop.set();result={'ok':True}
                    else:return self.respond(404,{'error':'未知接口'})
                    if storage_error:interrupt_recording()
                self.respond(200,result)
            except (ConnectionError,TimeoutError):
                # A disconnected HTTP client is not a failed disk write.
                return
            except (sqlite3.Error,OSError) as exc:
                with state_lock:pause_for_storage(exc);interrupt_recording()
                self.respond(507,{'ok':False,'error':storage_error})
            except (ValueError,TypeError,KeyError,AssertionError) as exc:
                if storage_error:
                    with state_lock:interrupt_recording()
                self.respond(400,{'ok':False,'error':str(exc) or '状态检查失败，操作没有完成'})
            except Exception as exc:
                print(json.dumps({'error':type(exc).__name__+': '+str(exc)}),file=sys.stderr,flush=True)
                self.respond(500,{'ok':False,'error':'操作未能完成，详情已写入本地日志'})

    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    server.daemon_threads=True
    http_thread=threading.Thread(target=server.serve_forever,daemon=True);http_thread.start()
    print(json.dumps({'ready':True,'port':server.server_port,'token':token,'pid':os.getpid(),'data_dir':str(storage.root)}),flush=True)
    def signal_stop(*_):stop.set()
    signal.signal(signal.SIGTERM,signal_stop);signal.signal(signal.SIGINT,signal_stop)
    last=time.monotonic();last_save=last
    try:
        while not stop.wait(.01):
            now=time.monotonic();elapsed=min(.25,now-last);last=now
            with state_lock:
                try:
                    if args.desktop_pid and not memory.status()['owner_alive']:
                        stop.set();continue
                    if memory.reason and not memory_paused:
                        world.paused=True;world.invalidate_pending();memory_paused=True
                        if broker:broker.stop_for_memory(memory.reason)
                        finish_recording()
                        if has_game:checkpoint()
                    if has_game and not storage_error:
                        if recording:recording.step(elapsed*world.speed)
                        else:world.step(elapsed*world.speed)
                    if storage_error:interrupt_recording()
                    if has_game and not storage_error and now-last_save>=60:
                        checkpoint();last_save=now
                except (sqlite3.Error,OSError) as exc:pause_for_storage(exc);interrupt_recording()
    finally:
        try:
            with state_lock:
                finish_recording()
                if has_game:checkpoint()
        except Exception as exc:
            print(json.dumps({'error':'Final save failed: '+str(exc)}),file=sys.stderr,flush=True)
        finally:
            server.shutdown();server.server_close()
            if broker:broker.close()
            storage.close()
            memory.close()
    return 0


if __name__=='__main__':raise SystemExit(main())
