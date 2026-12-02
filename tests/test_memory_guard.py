"""Budget boundaries and a real Windows kernel rejection in an owned child."""
import json
import os
from pathlib import Path
import subprocess
import sys
import pytest
from backend.memory_guard import GB, LOAD_RESERVE, SOFT_LIMIT, admission_error, pressure_error, descendant_pids, WindowsMemory


def sample(physical=8*GB, commit=8*GB, private=GB, working=GB):
    return {'host': {'available_physical_bytes': physical, 'available_commit_bytes': commit},
            'private_bytes': private, 'working_set_bytes': working}


@pytest.mark.parametrize('field', ['physical', 'commit'])
def test_no_model_allocation_when_either_host_budget_is_low(field):
    assert admission_error(sample(**{field: LOAD_RESERVE-1}))
    assert not admission_error(sample(**{field: LOAD_RESERVE}))


@pytest.mark.parametrize('field', ['private', 'working'])
def test_mapped_resident_memory_and_private_commit_both_trigger_protection(field):
    assert pressure_error(sample(**{field: SOFT_LIMIT}))
    assert not pressure_error(sample(**{field: SOFT_LIMIT-1}))


def test_host_pressure_stops_inference_even_when_game_is_small():
    assert pressure_error(sample(physical=1_499_999_999))
    assert pressure_error(sample(commit=2*GB-1))
    assert not pressure_error(sample(physical=1_500_000_000,commit=2*GB))


def test_old_app_is_not_owned_when_its_former_parent_pid_is_reused():
    entries={100:(1,'JEV-NPC.exe'),200:(100,'JEV-NPC-service.exe'),
             300:(200,'Notepad.exe'),400:(200,'JEV-NPC-service.exe'),
             500:(300,'old-app-helper.exe')}
    births={100:1000,200:1100,300:200,400:1200,500:300}
    assert descendant_pids(100,entries,births.get)==[100,200,400]


@pytest.mark.skipif(os.name != 'nt', reason='Native Windows process identity')
def test_native_child_identity_has_a_newer_creation_time():
    native=WindowsMemory();parent_birth=native.created_at(os.getpid())
    child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(10)'],
                           creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        assert parent_birth is not None and native.created_at(child.pid)>=parent_birth
        assert child.pid in native.tree(os.getpid())[0]
    finally:
        subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],
                       creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,timeout=5)
        child.wait(timeout=5)


@pytest.mark.skipif(os.name != 'nt', reason='Native Windows kernel contract')
def test_job_limit_rejects_child_allocation_before_host_oom():
    # Only this new process and its child join the job. The attempted allocation
    # is 128 MB, and should be denied without consuming that amount of RAM.
    code = '''
import ctypes as C, json, os, subprocess, sys
from backend.memory_guard import WindowsMemory, JobLimits
n=WindowsMemory();job=n.checked(n.k.CreateJobObjectW(None,None))
limit=JobLimits();limit.Basic.Flags=0x200;limit.JobMemory=96*1024*1024
n.checked(n.k.SetInformationJobObject(job,9,C.byref(limit),C.sizeof(limit)))
handle=n.k.OpenProcess(0x100|1,False,os.getpid())
n.checked(n.k.AssignProcessToJobObject(job,handle));n.k.CloseHandle(handle)
child="""import ctypes as C,json
k=C.WinDLL('kernel32',use_last_error=True)
k.VirtualAlloc.argtypes=[C.c_void_p,C.c_size_t,C.c_ulong,C.c_ulong]
k.VirtualAlloc.restype=C.c_void_p
p=k.VirtualAlloc(None,128*1024*1024,0x3000,4)
print(json.dumps({'allocation_denied':not bool(p),'windows_error':C.get_last_error()}))
"""
result=subprocess.run([sys.executable,'-c',child],capture_output=True,text=True,timeout=15)
print(result.stdout);print(result.stderr,file=sys.stderr)
sys.exit(result.returncode)
'''
    result = subprocess.run([sys.executable, '-c', code], cwd=Path(__file__).resolve().parents[1],
                            capture_output=True, text=True, timeout=25)
    assert result.returncode == 0, result.stderr
    evidence = json.loads(result.stdout)
    assert evidence['allocation_denied'] and evidence['windows_error'] in {8, 1455, 1816}
