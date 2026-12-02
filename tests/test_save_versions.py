import copy
import hashlib
import json

import pytest

from backend.storage import Storage
from backend.world import World


def test_legacy_save_upgrades_on_explicit_save_without_rewriting_original(tmp_path):
    w=World();assert w.start_pregnancy(w.people['n1'],w.people['n2'])
    legacy=w.export();legacy['schema']=1;legacy['config'].pop('outside_life_version')
    legacy['town'].pop('outside_births');legacy['people']['n2']['pregnancy'].pop('place')
    storage=Storage(tmp_path)
    try:
        original=storage.save('legacy','旧小镇',legacy)
        loaded=World(state=storage.load('legacy'));upgraded=loaded.export()
        assert upgraded['schema']==2 and upgraded['time']==legacy['time']
        assert upgraded['people']['n2']['pregnancy']==legacy['people']['n2']['pregnancy']
        assert upgraded['config']['outside_life_version']==1
        assert storage.db.execute('SELECT digest FROM saves WHERE slot=?',('legacy',)).fetchone()[0]==original['digest']
        assert storage.load('legacy')['schema']==1
        storage.save('current','新格式',upgraded)
        assert storage.load('current')['schema']==2 and storage.load('legacy')==json.loads(json.dumps(legacy))
    finally:storage.close()


def test_new_format_retains_outside_birth_in_save_and_backup(tmp_path):
    w=World();father,mother=w.people['n1'],w.people['n2']
    assert w.settle_visitor(w.spawn_visitor()) and w.start_pregnancy(father,mother)
    father['stress']=90;assert w.prepare_exit(father,'move_out')
    w.complete_exit(father,'move_out');w.complete_exit(mother,'move_out')
    plan=copy.deepcopy(mother['pregnancy']);storage=Storage(tmp_path)
    try:
        storage.save('family','镇外待出生',w.export())
        w.time+=1;storage.save('family','继续等待',w.export())
        for state in [storage.load('family'),storage.restore_backup('family')]:
            assert state['schema']==2
            restored=World(state=state)
            assert restored.people['n2']['pregnancy']==plan
            assert restored.households['house1']['reserved_money']==45000 and restored.assert_invariants()
    finally:storage.close()


def test_unknown_format_cannot_replace_a_save_and_is_preserved_when_read_fails(tmp_path):
    storage=Storage(tmp_path);state=World().export()
    try:
        previous=storage.save('one','可用存档',state)
        future=copy.deepcopy(state);future['schema']=99
        with pytest.raises(ValueError):storage.save('one','未来存档',future)
        assert storage.db.execute('SELECT digest FROM saves WHERE slot=?',('one',)).fetchone()[0]==previous['digest']
        text=json.dumps(future);digest=hashlib.sha256(text.encode()).hexdigest()
        with storage.db:storage.db.execute('INSERT INTO saves VALUES(?,?,?,?,?,?)',('future','未来格式',0,99,digest,text))
        with pytest.raises(ValueError):storage.load('future')
        with pytest.raises(ValueError):World(state=future)
        assert storage.db.execute('SELECT state FROM saves WHERE slot=?',('future',)).fetchone()[0]==text
        assert storage.load('one')==json.loads(json.dumps(state))
    finally:storage.close()
