"""Timing contract at the worker boundary, independent of model speed or weights."""
import io
import queue
import threading
from types import SimpleNamespace
from backend.model_process import ModelBroker


def broker(monkeypatch):
    clock=SimpleNamespace(now=0.)
    monkeypatch.setattr('backend.model_process.time.monotonic',lambda:clock.now)
    b=ModelBroker.__new__(ModelBroker)
    b.loaded=True;b.failed=False;b.error=None;b.calls=0;b.requests=0;b.ready_info={}
    b.outstanding={};b.timed_out=set();b.results=queue.Queue();b.lock=threading.Lock()
    b.process=SimpleNamespace(stdin=io.StringIO(),terminated=False)
    b.process.terminate=lambda:setattr(b.process,'terminated',True)
    return b,clock


def submit(b,rid):
    return b.submit({'id':rid,'state':'Local facts','options':[{'id':'a','text':'First'},{'id':'b','text':'Second'}],'question':'Choose'})


def test_queue_wait_does_not_consume_active_inference_deadline(monkeypatch):
    b,clock=broker(monkeypatch)
    for rid in ['a','b','c']:assert submit(b,rid)
    assert not submit(b,'over-capacity')
    b._receive({'id':'a','started':True})
    clock.now=10;b._receive({'id':'a','result':{'id':'a','seconds':10.}})
    assert b.poll()['result']['queue_seconds']==0
    b._receive({'id':'b','started':True})
    clock.now=19
    assert b.poll() is None  # Nineteen seconds since submission, only nine computing.
    assert b.status()['running']==1 and b.status()['queued']==1
    b._receive({'id':'b','result':{'id':'b','seconds':9.}})
    result=b.poll()['result']
    assert result['queue_seconds']==10 and result['round_trip_seconds']==19
    assert b.status()['requests']==3 and b.status()['calls']==2
    b._receive({'id':'c','started':True})
    clock.now=28
    assert b.poll() is None and not b.process.terminated


def test_timed_out_computation_still_occupies_its_worker_slot(monkeypatch):
    b,clock=broker(monkeypatch)
    for rid in ['a','b','c']:assert submit(b,rid)
    b._receive({'id':'a','started':True});clock.now=13
    timeout=b.poll()
    assert timeout['id']=='a' and '实际推理' in timeout['error']
    assert b.poll() is None and not b.available() and b.status()['pending']==3
    assert b.status()['requests']==3 and b.status()['calls']==0
    clock.now=14;b._receive({'id':'a','result':{'id':'a','seconds':14.}})
    assert b.poll()['result']['seconds']==14 and b.available()
    assert b.status()['pending']==2 and not b.process.terminated


def test_queue_has_separate_timeout_and_late_result_cannot_reset_start(monkeypatch):
    b,clock=broker(monkeypatch);assert submit(b,'queued')
    clock.now=31
    assert '排队等待' in b.poll()['error'] and b.status()['pending']==1
    assert b.poll() is None
    b._receive({'id':'queued','started':True});clock.now=40
    b._receive({'id':'queued','started':True})
    assert b.outstanding['queued']['started']==31
    assert b.poll() is None and not b.process.terminated


def test_hung_active_worker_is_stopped_without_waiting_for_queue_timeout(monkeypatch):
    b,clock=broker(monkeypatch);assert submit(b,'hung')
    b._receive({'id':'hung','started':True});clock.now=36
    b.poll()
    assert b.failed and b.process.terminated and not b.available() and not b.status()['loaded']


def test_worker_that_never_acknowledges_start_is_bounded(monkeypatch):
    b,clock=broker(monkeypatch);assert submit(b,'never-started');clock.now=46
    b.poll()
    assert b.failed and b.process.terminated
