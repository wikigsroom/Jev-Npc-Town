"""Read-only foreground ownership for a native game test; no titles or input capture."""
import argparse
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.memory_guard import WindowsMemory

parser = argparse.ArgumentParser()
parser.add_argument('--parent', type=int, required=True)
parser.add_argument('--out', required=True)
args = parser.parse_args()
destination = Path(args.out).resolve()
if not destination.is_relative_to(ROOT / 'docs/evaluations') or destination.exists():
    raise ValueError('Use a new file in the project evaluation directory')
native = WindowsMemory()
pids, _ = native.tree(args.parent)
if os.getpid() not in pids:
    raise ValueError('The requested parent must own this monitor')
parent = native.checked(native.k.OpenProcess(0x1000 | 0x100000, False, args.parent))
native.k.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
native.k.WaitForSingleObject.restype = W.DWORD
native.k.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD)]
native.k.QueryFullProcessImageNameW.restype = W.BOOL
native.k.GetTickCount.argtypes = []
native.k.GetTickCount.restype = W.DWORD
user = C.WinDLL('user32', use_last_error=True)
user.GetForegroundWindow.argtypes = []
user.GetForegroundWindow.restype = W.HWND
user.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
user.GetWindowThreadProcessId.restype = W.DWORD


class LastInputInfo(C.Structure):
    _fields_ = [('size', W.UINT), ('tick', W.DWORD)]


user.GetLastInputInfo.argtypes = [C.POINTER(LastInputInfo)]
user.GetLastInputInfo.restype = W.BOOL
stopped = threading.Event()


def stop_on_stdin():
    # A normal parent shutdown or an interrupted pipe both release our handles.
    sys.stdin.buffer.read()
    stopped.set()


threading.Thread(target=stop_on_stdin, daemon=True).start()
started = time.monotonic()
previous = None
peak_ws = peak_private = samples = changes = 0
reason = 'stop-requested'
destination.parent.mkdir(parents=True, exist_ok=True)
try:
    with destination.open('x', encoding='utf-8') as log:
        def emit(value):
            log.write(json.dumps({'time': datetime.now(timezone.utc).isoformat(), **value}) + '\n')
            log.flush()

        emit({'event': 'monitor-started', 'pid': os.getpid(), 'parent_pid': args.parent,
              'scope': 'Foreground PID, executable basename and time since last input only; no window titles, keys, screenshots or focus changes',
              'sample_interval_ms': 200})
        print('FOCUS_MONITOR_READY', flush=True)
        while not stopped.is_set():
            if native.k.WaitForSingleObject(parent, 0) != 258:
                reason = 'parent-exited'
                break
            if time.monotonic() - started > 10_800:
                reason = 'three-hour-safety-timeout'
                break
            hwnd = user.GetForegroundWindow()
            pid = W.DWORD()
            if hwnd:
                user.GetWindowThreadProcessId(hwnd, C.byref(pid))
            identity = (int(hwnd or 0), pid.value)
            if identity != previous:
                name = None
                if pid.value:
                    handle = native.k.OpenProcess(0x1000, False, pid.value)
                    if handle:
                        try:
                            buffer = C.create_unicode_buffer(32768)
                            length = W.DWORD(len(buffer))
                            if native.k.QueryFullProcessImageNameW(handle, 0, buffer, C.byref(length)):
                                name = Path(buffer.value).name
                        finally:
                            native.k.CloseHandle(handle)
                last = LastInputInfo(); last.size = C.sizeof(last)
                idle = ((native.k.GetTickCount() - last.tick) & 0xFFFFFFFF) / 1000 if user.GetLastInputInfo(C.byref(last)) else None
                emit({'event': 'foreground-changed', 'seconds': time.monotonic() - started,
                      'hwnd': identity[0], 'pid': identity[1], 'executable': name, 'idle_seconds': idle})
                previous = identity
                changes += 1
            own = native.process(os.getpid())
            if own:
                peak_ws = max(peak_ws, own['working_set_bytes'])
                peak_private = max(peak_private, own['private_bytes'])
            samples += 1
            stopped.wait(.2)
        emit({'event': 'monitor-stopped', 'reason': reason, 'samples': samples, 'changes': changes,
              'seconds': time.monotonic() - started, 'monitor_peak_working_set_bytes': peak_ws,
              'monitor_peak_private_bytes': peak_private})
finally:
    native.k.CloseHandle(parent)
