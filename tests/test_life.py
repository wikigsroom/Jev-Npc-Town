import copy
import json
import pytest
from backend.world import World
from backend.content import DAY
from backend.storage import Storage
from backend.navigation import object_anchor


def world():return World(seed=2301)

def test_all_player_home_facilities_reachable():
    w=world();p=w.people['player']
    for o in w.objects.values():
        if o['building']=='home0':assert w.nav.path(p,object_anchor(o)) is not None,o['kind']
    other=w.buildings['home1']
    assert w.nav.path(p,[other['x'],other['z']]) is None

def test_player_exception_independent_of_mode_and_time():
    w=world();w.mode='manage';p=copy.deepcopy(w.people['player'])
    old=w.time;w.time+=70*DAY;w.advance_life(old,w.time)
    assert w.people['player']['age']==p['age']
    assert w.people['player']['alive'] and w.people['player']['stage']=='adult'

def test_birth_reserves_then_commits_once_and_survives_reload():
    w=world();a,b=w.people['n1'],w.people['n2']
    assert w.can_family(a,b)[0]
    assert w.start_pregnancy(a,b)
    preg=copy.deepcopy(b['pregnancy']);h=w.households[b['household']]
    assert h['reserved_money']==45000
    assert preg['id'] in w.objects[preg['crib']]['protected']
    w=World(state=json.loads(json.dumps(w.export())))
    w.time=preg['due'];w.advance_life(w.time-1,w.time)
    assert w.town['births']==1
    child=next(p for p in w.people.values() if set(p['parents'])=={'n1','n2'})
    assert child['stage']=='infant' and child['guardians']
    assert w.households[child['household']]['reserved_money']==0
    w.advance_life(w.time,w.time)
    assert w.town['births']==1
    w.assert_invariants()

def test_growth_education_retirement_and_death_are_persistent():
    w=world();p=w.people['n4']
    p['education']['attendance']=30
    w.time+=.7*DAY;w.advance_life(w.time-.7*DAY,w.time)
    assert p['stage']=='adult' and p['career']['job'] and not p['guardians']
    p['birth_time']=w.time-47*DAY
    w.advance_life(w.time,w.time)
    assert p['stage']=='elder' and p['career']['retired'] and 48<=p['death_age']<=61
    death_age=p['death_age']
    loaded=World(state=w.export())
    assert loaded.people['n4']['death_age']==death_age
    p=loaded.people['n4'];p['wallet']=12345
    loaded.die(p);fund=loaded.town['fund'];loaded.die(p)
    assert loaded.town['fund']==fund and p['estate']['settled'] and p['action'] is None

def test_orphan_guardian_reassignment_and_genealogy():
    w=world();child=w.people['n4'];parent=w.people['n3']
    w.die(parent)
    assert child['community_care'] and child['parents']==['n3']
    assert not w.people['player']['guardians']
    w.assert_invariants()

def test_pause_focus_and_save_do_not_advance_time(tmp_path):
    w=world();before=w.export();w.step(20)
    assert w.time==before['time']
    w.paused=False;w.focused=False;w.step(20)
    assert w.time==before['time']
    storage=Storage(tmp_path)
    storage.save('one','test',w.export());w2=World(state=storage.load('one'))
    assert w2.time==w.time and w2.paused
    for i in range(5):storage.save('one',str(i),w.export())
    assert storage.db.execute('SELECT COUNT(*) FROM backups').fetchone()[0]==3
    storage.close()

def test_commands_idempotent_and_diagonal_speed_bounded():
    w=world();w.paused=False;p=w.people['player']
    p['x'],p['z']=0,18
    before=p['career'].copy()
    cmd={'id':'job-1','op':'job','value':'shop'}
    assert w.command(cmd)['ok']
    p['career']['hours']=25
    w.command(cmd)
    assert p['career']['hours']==25
    w.command({'op':'input','x':1,'z':1});w.step(.1,force=True,allow_decisions=False)
    assert ((p['x'])**2+(p['z']-18)**2)**.5<=.18001

def test_reserved_birth_is_counted_in_immigration_cap():
    w=world();w.config['resident_cap']=9
    assert w.start_pregnancy(w.people['n1'],w.people['n2'])
    v=w.spawn_visitor()
    assert w.migration_available(v) is None

def test_private_memories_do_not_leak_to_another_person():
    w=world();a=w.people['n1'];b=w.people['n7']
    e=w.event('private',[a['id']],'秘密','PRIVATE SECRET THAT MUST NOT LEAK',observers=[])
    state,ids=w.observed_context(b)
    assert e['id'] not in ids and 'PRIVATE SECRET' not in state

def test_same_dead_person_cannot_receive_stale_action():
    w=world();p=w.people['n6'];w.die(p)
    assert not w.start_action(p,'wait')['ok']
    assert not p['action']
