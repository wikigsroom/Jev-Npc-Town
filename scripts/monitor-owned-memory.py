"""Read-only sampling of a test-launched portable wrapper and its descendants."""
import argparse
import json
from pathlib import Path
import sys
import time

root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from backend.memory_guard import WindowsMemory
ap=argparse.ArgumentParser();ap.add_argument('--pid',type=int,required=True);ap.add_argument('--out',required=True)
args=ap.parse_args();file=Path(args.out).resolve()
if not file.is_relative_to(root/'docs/evaluations'):raise ValueError('Report must remain in project evaluations')
native=WindowsMemory();started=time.monotonic();rows=[];peak_ws=peak_private=0;handles={};births={}

def retain(pid,parent=None):
    handle=native.k.OpenProcess(0x1000,False,pid)
    if not handle:return False
    birth=native.created_at(pid)
    if birth is None or (parent is not None and birth<births[parent]):
        native.k.CloseHandle(handle);return False
    handles[pid]=handle;births[pid]=birth
    return True

if not retain(args.pid):raise RuntimeError('Portable launcher exited before memory monitoring could attach')
try:
    while time.monotonic()-started<360:
        _,entries=native.tree(args.pid)
        # Keep following known parents even if a short-lived launcher has exited.
        # An old process may still report a parent PID now reused by this game.
        # Retained handles plus creation times exclude those unrelated processes.
        previous=-1
        while previous!=len(handles):
            previous=len(handles)
            for pid,(parent,_) in entries.items():
                if pid not in handles and parent in handles:retain(pid,parent)
        current=[native.process(pid) for pid in handles]
        current=[row for row in current if row]
        if not current:break
        ws=sum(row['working_set_bytes'] for row in current);private=sum(row['private_bytes'] for row in current)
        peak_ws=max(peak_ws,ws);peak_private=max(peak_private,private)
        rows.append({'seconds':round(time.monotonic()-started,3),'working_set_bytes':ws,'private_bytes':private,'processes':current})
        time.sleep(.1)
finally:
    for handle in handles.values():native.k.CloseHandle(handle)
    report={'scope':'Read-only 100 ms samples from portable wrapper launch through exit, including all observed descendants.',
            'root_pid':args.pid,'peak_working_set_bytes':peak_ws,'peak_private_bytes':peak_private,
            'seconds':time.monotonic()-started,'samples':rows}
    file.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'peak_working_set_bytes':peak_ws,'peak_private_bytes':peak_private,'samples':len(rows)}))
