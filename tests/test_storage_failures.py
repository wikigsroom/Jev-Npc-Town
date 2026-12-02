import copy
import json
import sqlite3

import pytest

from backend.storage import Storage
from backend.world import World


def test_full_database_rolls_back_save_backup_and_events(tmp_path):
    store=Storage(tmp_path);world=World()
    try:
        store.save('home','原存档',world.export())
        before=store.load('home')
        counts=[store.db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in ('backups','events')]
        pages=store.db.execute('PRAGMA page_count').fetchone()[0]
        store.db.execute(f'PRAGMA max_page_count={pages}')
        world.event('test',['player'],'新事件 '+'x'*100000)
        with pytest.raises(sqlite3.OperationalError) as failed:store.save('home','未成功的标题',world.export())
        assert failed.value.sqlite_errorcode==sqlite3.SQLITE_FULL
        assert store.load('home')==before
        assert store.list()[0]['title']=='原存档'
        assert counts==[store.db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in ('backups','events')]
        store.db.execute('PRAGMA max_page_count=1000')
        store.save('home','恢复后保存',world.export())
        assert store.load('home')==json.loads(json.dumps(world.export()))
        assert store.restore_backup('home')==before
    finally:store.close()


def test_unwritten_decisions_finish_action_and_commit_with_checkpoint(tmp_path):
    store=Storage(tmp_path);world=World();world.attach_journal(store)
    errors=[]
    def pause(error):
        errors.append(str(error));world.paused=True;world.input_ttl=0
    store.on_write_error=pause
    try:
        store.save('home','原存档',world.export())
        old=store.load('home')
        store.db.execute('PRAGMA query_only=ON')
        world.paused=False
        # Real action mutation continues to its complete, valid boundary even
        # when its decision revision cannot be written to the read-only DB.
        assert world.start_action(world.people['n1'],'wait',source='schedule')['ok']
        assert errors and world.paused and world.assert_invariants()
        pending=copy.deepcopy(store.pending_decisions)
        assert len(pending)==3 and 0<store.pending_decision_bytes<4_000_000
        with pytest.raises(sqlite3.OperationalError):store.save('home','待保存',world.export())
        assert store.pending_decisions==pending and store.load('home')==old
        store.db.execute('PRAGMA query_only=OFF')
        store.save('home','恢复后保存',world.export())
        assert store.pending_decisions=={} and store.pending_decision_bytes==0
        assert store.db.execute('SELECT COUNT(*) FROM decision_revisions').fetchone()[0]==3
        page=store.decision_page(world,'n1')
        assert len(page['records'])==1 and page['records'][0]['status']=='walking'
        for record in pending.values():
            assert store.db.execute('SELECT payload FROM decision_revisions WHERE world=? AND branch=? AND revision=?',record[:3]).fetchone()[0]==record[-1]
        store.save('home','再次保存',world.export())
        assert store.db.execute('SELECT COUNT(*) FROM decision_revisions').fetchone()[0]==3
    finally:store.close()


def test_failed_checkpoint_does_not_partially_flush_pending_history(tmp_path):
    store=Storage(tmp_path);world=World();world.attach_journal(store)
    store.on_write_error=lambda error:None
    try:
        store.save('home','原存档',world.export())
        store.db.execute('PRAGMA query_only=ON')
        world.begin_decision_record(world.people['n1'],[{'id':'wait','target':None}],context='真实输入')
        pending=copy.deepcopy(store.pending_decisions)
        store.db.execute('PRAGMA query_only=OFF')
        pages=store.db.execute('PRAGMA page_count').fetchone()[0]
        store.db.execute(f'PRAGMA max_page_count={pages+8}')
        world.event('test',['player'],'x'*100000)
        with pytest.raises(sqlite3.OperationalError):store.save('home','未提交',world.export())
        assert store.pending_decisions==pending
        assert store.db.execute('SELECT COUNT(*) FROM decision_revisions').fetchone()[0]==0
        assert store.list()[0]['title']=='原存档'
    finally:store.close()
