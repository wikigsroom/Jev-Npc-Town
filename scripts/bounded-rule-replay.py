"""Native, low-priority rules-only replay with a separate 0.9 GB commit budget.

This can accompany the 8 GB training job without starting another model.
It limits only this launcher and its descendants, never other applications.
"""
import argparse
import ctypes as C
from ctypes import wintypes as W
import json
import mmap
import os
from pathlib import Path
import runpy
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.memory_guard import WindowsMemory,JobLimits

parser=argparse.ArgumentParser()
parser.add_argument('--out',required=True)
parser.add_argument('--seeds',default='2301,7142,9027')
args=parser.parse_args()
out=(ROOT/args.out).resolve()
if not out.is_relative_to(ROOT) or out.exists():raise ValueError('Use a new output directory inside JEV-NPC')
out.mkdir(parents=True)
os.chdir(ROOT)
sys.dont_write_bytecode=True
os.environ['PYTHONDONTWRITEBYTECODE']='1'
native=WindowsMemory()
job=native.k.CreateJobObjectW(None,None)
native.checked(job)
commit_budget=(900_000_000//mmap.PAGESIZE)*mmap.PAGESIZE
limits=JobLimits();limits.Basic.Flags=0x200;limits.JobMemory=commit_budget
native.checked(native.k.SetInformationJobObject(job,9,C.byref(limits),C.sizeof(limits)))
native.checked(native.k.AssignProcessToJobObject(job,native.k.GetCurrentProcess()))
native.k.SetPriorityClass.argtypes=[W.HANDLE,W.DWORD];native.k.SetPriorityClass.restype=W.BOOL
native.checked(native.k.SetPriorityClass(native.k.GetCurrentProcess(),0x4000))
started=time.monotonic();stopped=threading.Event();lock=threading.Lock()
peaks={'working_set_bytes':0,'private_bytes':0}


def sample():
    row=native.process(os.getpid())
    if row is None:raise RuntimeError('Cannot inspect the replay process')
    for key in peaks:peaks[key]=max(peaks[key],row[key])
    measured=JobLimits()
    native.checked(native.k.QueryInformationJobObject(job,9,C.byref(measured),C.sizeof(measured),None))
    return {'time':time.time(),'process':row,'host':native.host(),'peaks':dict(peaks),
            'kernel_commit_limit_bytes':measured.JobMemory,'kernel_peak_commit_bytes':measured.PeakJobMemory}


def report(code,reason=None):
    with lock:
        data={'scope':'Rules-only native replay; no model loaded','pid':os.getpid(),'python':sys.executable,
              'priority':'below-normal','seconds':time.monotonic()-started,'exit_code':code,'reason':reason,
              'memory':sample()}
        (out/'process-report.json').write_text(json.dumps(data,indent=2),encoding='utf-8')


def monitor():
    next_log=0
    while not stopped.wait(.2):
        with lock:
            state=sample()
            if time.monotonic()>=next_log:
                with (out/'memory.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(state)+'\n')
                next_log=time.monotonic()+5
        reason=None
        if max(state['process']['private_bytes'],state['process']['working_set_bytes'])>=750_000_000:
            reason='Rules replay reached its 0.75 GB early-stop threshold'
        if state['host']['available_physical_bytes']<1_500_000_000 or state['host']['available_commit_bytes']<2_000_000_000:
            reason='Host memory headroom is too low for the additional replay'
        if reason:
            try:report(70,reason)
            finally:os._exit(70)


watcher=threading.Thread(target=monitor,daemon=True);watcher.start()
code=0;failure=None
try:
    initial=sample()
    if initial['kernel_commit_limit_bytes']!=commit_budget:raise RuntimeError('Replay memory limit was not installed')
    if min(initial['host'].values())<2_000_000_000:raise RuntimeError('Insufficient host memory for replay')
    print(json.dumps({'phase':'rule-budget','pid':os.getpid(),'memory':initial}),flush=True)
    sys.argv=['scripts/long_life_replay.py','--out',str(out),'--seeds',args.seeds]
    runpy.run_path(str(ROOT/'scripts/long_life_replay.py'),run_name='__main__')
except BaseException as exc:
    code=1;failure=type(exc).__name__+': '+str(exc)
    raise
finally:
    stopped.set();watcher.join(timeout=2)
    report(code,failure)
    native.k.CloseHandle(job)
