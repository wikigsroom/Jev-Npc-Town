"""Run a project-owned Python experiment under the game's native memory budget.

This launcher never enters the game package or changes another Python install.
The watchdog exits only this process if the host/game pressure guard fires.
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.memory_guard import MemoryGuard

parser = argparse.ArgumentParser()
parser.add_argument('--log-dir', required=True)
parser.add_argument('--cuda-runtime', action='store_true')
target = parser.add_mutually_exclusive_group(required=True)
target.add_argument('--module')
target.add_argument('--script')
parser.add_argument('arguments', nargs=argparse.REMAINDER)
args = parser.parse_args()
logs = (ROOT / args.log_dir).resolve()
if not logs.is_relative_to(ROOT):
    raise ValueError('Experiment logs must stay inside JEV-NPC')
logs.mkdir(parents=True, exist_ok=True)
os.chdir(ROOT)
sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
os.environ['OMP_WAIT_POLICY'] = 'PASSIVE'
os.environ['KMP_BLOCKTIME'] = '0'
guard = MemoryGuard(logs)
started = time.monotonic()
stopped = threading.Event()
report_lock = threading.Lock()


def report(code, reason=None):
    with report_lock:
        data = {'scope': 'Native project experiment with aggregate 8 GB commit budget; 10 GB RAM ceiling monitored separately',
                'python': sys.executable, 'target': args.script or args.module,
                'seconds': time.monotonic() - started, 'exit_code': code,
                'reason': reason, 'memory': guard.sample()}
        torch = sys.modules.get('torch')
        if torch is not None and torch.cuda.is_initialized():
            data['cuda'] = {'peak_allocated_bytes': torch.cuda.max_memory_allocated(),
                            'peak_reserved_bytes': torch.cuda.max_memory_reserved()}
        (logs / 'process-report.json').write_text(json.dumps(data, indent=2), encoding='utf-8')


def monitor():
    while not stopped.wait(.2):
        if guard.reason:
            try:
                report(70, guard.reason)
                print(json.dumps({'memory_protection': guard.reason}), flush=True)
            finally:
                os._exit(70)


watcher = threading.Thread(target=monitor, daemon=True)
watcher.start()
code = 0
try:
    guard.admit_model()
    if args.cuda_runtime:
        runtime = ROOT / '.cache/cuda-runtime'
        if not (runtime / 'torch').is_dir():
            raise RuntimeError('Project-local CUDA runtime is not installed')
        sys.path.insert(0, str(runtime))
    trailing = args.arguments[1:] if args.arguments[:1] == ['--'] else args.arguments
    sys.argv = [args.script or args.module, *trailing]
    if args.module:
        runpy.run_module(args.module, run_name='__main__', alter_sys=True)
    else:
        script = (ROOT / args.script).resolve()
        if not script.is_relative_to(ROOT):
            raise ValueError('Only project-owned scripts may be run')
        runpy.run_path(str(script), run_name='__main__')
except SystemExit as exc:
    code = int(exc.code or 0) if isinstance(exc.code, (int, type(None))) else 1
    raise
except BaseException:
    code = 1
    raise
finally:
    stopped.set()
    watcher.join(timeout=2)
    report(code)
    guard.close()
