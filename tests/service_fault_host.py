"""Test-only host: real service/SQLite, controlled read-only writes and wall clock.

No test endpoints or fault switches are added to the shipped application.
"""
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend import service
from backend import storage

control=Path(sys.argv[1]).resolve()
if not control.is_relative_to(ROOT):raise ValueError('Test data must remain in the project')


def configuration():
    return json.loads(control.read_text(encoding='utf-8'))


class FaultStorage(storage.Storage):
    def save(self,slot,title,state):
        settings=configuration();blocked=settings.get('slots',[])
        with self.lock:
            self.db.execute('PRAGMA query_only='+('ON' if slot in blocked or '*' in blocked else 'OFF'))
            try:return super().save(slot,title,state)
            finally:self.db.execute('PRAGMA query_only=OFF')

    def write_decision(self,*args):
        with self.lock:
            self.db.execute('PRAGMA query_only='+('ON' if configuration().get('journal') else 'OFF'))
            try:return super().write_decision(*args)
            finally:self.db.execute('PRAGMA query_only=OFF')


storage.Storage=FaultStorage
service.time=SimpleNamespace(monotonic=lambda:time.monotonic()+configuration().get('offset',0),time_ns=time.time_ns)
sys.argv=['service','--no-model','--data',str(control.parent/'data'),'--assets',str(ROOT/'frontend-dist')]
raise SystemExit(service.main())
