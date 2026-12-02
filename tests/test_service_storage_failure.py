import json
from http.client import HTTPConnection
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time


def test_service_retains_world_slot_and_history_after_real_sqlite_write_failures(tmp_path):
    root=Path(__file__).resolve().parents[1]
    control=tmp_path/'faults.json'
    def configure(**values):
        # Atomic replacement also prevents the child's observer from seeing a
        # partially-written control file. This controls only this test process.
        draft=control.with_suffix('.tmp');draft.write_text(json.dumps(values),encoding='utf-8');draft.replace(control)
    configure()
    messages=queue.Queue()
    with (tmp_path/'service-errors.log').open('w',encoding='utf-8') as errors:
        process=subprocess.Popen([sys.executable,'-X','utf8',str(root/'tests/service_fault_host.py'),str(control)],
            cwd=root,stdout=subprocess.PIPE,stderr=errors,text=True,encoding='utf-8',
            creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        reader=threading.Thread(target=lambda:[messages.put(line) for line in process.stdout],daemon=True)
        reader.start()
        connection=None
        try:
            ready=json.loads(messages.get(timeout=25))
            assert ready.get('ready') is True
            connection=HTTPConnection('127.0.0.1',ready['port'],timeout=8)
            def request(route,body=None):
                data=json.dumps(body).encode() if body is not None else None
                connection.request('POST' if body is not None else 'GET',route,body=data,
                    headers={'Authorization':'Bearer '+ready['token'],'Content-Type':'application/json'})
                response=connection.getresponse()
                return response.status,json.loads(response.read())
            def state():
                code,value=request('/api/state');assert code==200;return value
            def command(**body):return request('/api/command',body)
            def wait_for(predicate):
                end=time.monotonic()+5
                while time.monotonic()<end:
                    value=state()
                    if predicate(value):return value
                    time.sleep(.03)
                raise AssertionError('Service did not reach the expected storage state')

            assert request('/api/new',{'slot':'alpha','name':'原来的旅人'})[0]==200
            assert command(op='pause',value=True)[0]==200
            original=state()['id']
            assert request('/api/save',{})[1]['slot']=='alpha'

            configure(slots=['beta'])
            assert request('/api/save',{'slot':'beta','title':'失败的另存为'})[0]==507
            frozen=state();assert frozen['id']==original and frozen['paused'] and frozen['storage']['error']
            assert command(op='pause',value=False)[0]==400
            configure()
            assert request('/api/save',{})[1]['slot']=='alpha'
            assert state()['storage']['error'] is None

            configure(slots=['replacement'])
            assert request('/api/new',{'slot':'replacement','name':'不应替换当前角色'})[0]==507
            assert state()['id']==original
            assert not any(s['slot']=='replacement' for s in request('/api/saves')[1]['saves'])
            configure()
            assert request('/api/save',{})[1]['slot']=='alpha'

            configure(slots=['*'],offset=61)
            stopped=wait_for(lambda s:bool(s['storage']['error']))
            assert stopped['paused'] and stopped['id']==original and process.poll() is None
            assert command(op='pause',value=False)[0]==400
            assert state()['time']==stopped['time']
            configure(offset=61)
            assert request('/api/save',{})[0]==200
            assert state()['paused'] and state()['storage']['error'] is None
            assert command(op='pause',value=False)[0]==200
            wait_for(lambda s:s['time']>stopped['time'])

            assert command(op='pause',value=True)[0]==200
            assert command(op='manage_house',household='house1')[0]==200
            assert request('/api/replay',{'start':True})[0]==200
            configure(offset=61,journal=True)
            assert command(op='action',actor='n1',kind='wait')[0]==200
            failed=state()
            assert failed['storage']['error'] and failed['storage']['pending_decisions']>=3
            assert failed['paused'] and failed['storage']['pending_bytes']<4_000_000
            assert failed['recording'] is False
            partials=list((tmp_path/'data/replays').glob('*.jsonl'))
            assert len(partials)==1
            assert all(json.loads(line)['type']!='footer' for line in partials[0].read_text(encoding='utf-8').splitlines())
            assert command(op='pause',value=False)[0]==400
            configure(offset=61)
            assert request('/api/save',{})[0]==200
            assert state()['storage']['pending_decisions']==0
            records=request('/api/decisions?actor=n1')[1]['records']
            assert records and records[0]['chosen']=='wait' and records[0]['status']=='walking'

            configure(offset=61,slots=['*'])
            assert request('/api/shutdown',{})[0]==507
            assert state()['id']==original and process.poll() is None
            configure(offset=61)
            assert request('/api/shutdown',{})[0]==200
            assert process.wait(timeout=15)==0
        finally:
            if connection:connection.close()
            if process.poll() is None:
                process.terminate();process.wait(timeout=10)
            reader.join(timeout=2)
            process.stdout.close()
