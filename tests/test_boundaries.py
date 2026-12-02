import json
import pytest
from backend.world import World
from backend.content import DAY,JOBS
from backend.storage import Storage
from backend.navigation import object_anchor


def test_fast_life_keeps_complete_pregnancy_inside_adult_phase():
    w=World(life_scale=8);a,b=w.people['n1'],w.people['n2'];h=w.households[b['household']]
    food=h['food'];assert w.start_pregnancy(a,b)
    assert b['pregnancy']['due']-w.time==DAY/2 and h['food']==food-8
    w.time=b['pregnancy']['due'];w.advance_life(w.time-1,w.time)
    assert w.town['births']==1 and h['food']==food
    assert b['stage']=='adult' and not b['pregnancy']


def test_late_adult_does_not_promise_birth_after_eligibility():
    w=World();a,b=w.people['n1'],w.people['n2'];b['age']=45
    assert not w.can_family(a,b)[0]


def test_money_and_xp_cannot_be_earned_from_wrong_target_or_closed_shift():
    w=World();p=w.people['n1'];q=w.people['n2']
    assert not w.legal_action(p,'work',q['id'])[0]
    assert not w.legal_action(p,'buy',q['id'])[0]
    target=w.find_target(p,'work');assert target
    p['x'],p['z']=object_anchor(w.objects[target]);assert w.start_action(p,'work',target)['ok']
    w.advance_action(p,1);assert p['career']['earned']>0
    earned=p['career']['earned'];hours=p['career']['hours'];w.time=JOBS[p['career']['job']]['hours'][1]*60
    w.advance_action(p,60)
    assert not p['action'] and p['career']['earned']==earned and p['career']['hours']==hours


def test_duplicate_resource_claim_releases_only_own_reservation():
    w=World();a,b=w.people['n1'],w.people['n2'];bed=a['bed']
    assert w.start_action(a,'sleep',bed)['ok']
    assert not w.start_action(b,'sleep',bed)['ok']
    w.cancel_action(b);assert a['id'] in w.objects[bed]['users']
    w.cancel_action(a);assert not w.objects[bed]['users']


def test_corrupt_save_is_rejected_and_valid_backup_can_restore(tmp_path):
    w=World();s=Storage(tmp_path);s.save('town','town',w.export());time=w.time
    w.time+=15;s.save('town','town',w.export())
    with s.db:s.db.execute('UPDATE saves SET state=? WHERE slot=?',('{"broken":true}','town'))
    with pytest.raises(ValueError,match='校验'):s.load('town')
    restored=World(state=s.restore_backup('town'));assert restored.time==time
    s.close()
