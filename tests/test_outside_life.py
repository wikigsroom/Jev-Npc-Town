import copy
import json
from unittest.mock import patch

import pytest

from backend.content import DAY
from backend.world import World


def pending_family():
    w=World();father,mother=w.people['n1'],w.people['n2']
    assert w.settle_visitor(w.spawn_visitor())
    assert w.start_pregnancy(father,mother)
    father['stress']=90
    return w,father,mother,w.households[father['household']]


def leave(w,father,mother):
    assert w.prepare_exit(father,'move_out')
    w.complete_exit(father,'move_out');w.complete_exit(mother,'move_out')
    assert mother['presence']=='outside'


def born_outside():
    w,father,mother,h=pending_family();leave(w,father,mother)
    w.time=mother['pregnancy']['due'];w.advance_life(w.time-1,w.time)
    child=w.people[father['children'][0]]
    return w,father,mother,child,h


def test_pending_birth_transfers_only_when_whole_family_exits():
    w,father,mother,h=pending_family()
    plan=copy.deepcopy(mother['pregnancy']);crib=w.objects[plan['crib']]
    money,food=h['money'],h['food'];home=h['home'];population=len(w.residents())
    assert w.prepare_exit(father,'move_out')
    w.complete_exit(father,'move_out')
    assert mother['presence']=='resident' and h['home']==home
    assert w.birth_reservations()==1 and plan['id'] in crib['protected']
    w.complete_exit(mother,'move_out')
    transferred=mother['pregnancy']
    assert transferred['place']=='outside' and transferred['crib'] is None
    assert transferred['id']==plan['id'] and transferred['due']==plan['due']
    assert h['money']==money and h['food']==food and h['reserved_money']==45000
    assert h['reservations']==[plan['id']] and plan['id'] not in crib['protected']
    assert h['home'] is None and w.birth_reservations()==0 and len(w.residents())==population-2
    assert w.town['emigrations']==2
    w.complete_exit(mother,'move_out');assert w.town['emigrations']==2
    assert w.assert_invariants()


def test_outside_birth_survives_save_is_unique_and_does_not_consume_town_capacity():
    w,father,mother,h=pending_family();leave(w,father,mother)
    plan=copy.deepcopy(mother['pregnancy']);initial_residents=len(w.residents());money=h['money']
    w.config['resident_cap']=initial_residents
    w=World(state=json.loads(json.dumps(w.export())))
    w.time=plan['due'];w.advance_life(w.time-1,w.time)
    mother=w.people[mother['id']];h=w.households[h['id']]
    children=[p for p in w.people.values() if p.get('birth_plan')==plan['id']]
    assert len(children)==1
    child=children[0]
    assert child['presence']=='outside' and child['bed'] is None and child['id'] not in {p['id'] for p in w.active()}
    assert set(child['guardians'])=={'n1','n2'} and set(child['parents'])=={'n1','n2'}
    assert w.town['births']==0 and w.town['outside_births']==1 and len(w.residents())==initial_residents
    assert h['money']==money-45000 and h['reserved_money']==0 and not h['reservations']
    w=World(state=w.export());w.advance_life(w.time,w.time);w.deliver_birth(w.people['n2'])
    assert len([p for p in w.people.values() if p.get('birth_plan')==plan['id']])==1
    assert len([row for row in w.ledger if row['reason']=='birth-care' and row['source']==plan['id']])==1
    assert w.assert_invariants()


def test_outside_birth_and_death_are_known_to_family_but_not_town_neighbors():
    w,father,mother,child,h=born_outside();neighbor=w.people['n3']
    birth=next(e for e in w.events if e['kind']=='growth' and child['id'] in e['subjects'] and 'milestone birth' in e['summary'])
    assert not birth['public'] and set(h['members'])<=set(birth['observers'])
    assert birth['id'] not in neighbor['memories']
    # Even a stale/incorrect memory reference cannot grant access to the event.
    neighbor['memories'].append(birth['id'])
    assert birth['id'] not in [e['id'] for e in w.memory_search(neighbor,focus=[child['id']])]
    w.die(father)
    death=next(e for e in w.events if e['kind']=='death' and father['id'] in e['subjects'])
    assert not death['public'] and death['id'] in mother['memories'] and death['id'] in child['memories']
    assert death['id'] not in neighbor['memories'] and child['guardians']==[mother['id']]
    assert w.assert_invariants()


def test_outside_mother_death_cancels_reserved_birth_without_charging_twice():
    w,father,mother,h=pending_family();leave(w,father,mother)
    plan=copy.deepcopy(mother['pregnancy']);food=h['food'];money=h['money']
    w.die(mother)
    assert mother['pregnancy'] is None and not h['reservations'] and h['reserved_money']==0
    assert h['food']==food+8 and h['money']==money
    w.die(mother);w.time=plan['due'];w.advance_life(w.time-1,w.time)
    assert h['food']==food+8 and not father['children'] and w.town['outside_births']==0
    assert w.assert_invariants()


def test_outside_orphan_uses_local_guardianship_and_grows_without_town_job_or_nursery():
    w,father,mother,child,h=born_outside()
    w.die(father);w.die(mother);fund=w.town['fund']
    assert not child['guardians'] and child['outside_care']['kind']=='outside-community'
    assert not child['community_care'] and child['bed'] is None and child['action'] is None
    w.community_care(child)
    assert w.town['fund']==fund and not child.get('care_visit')
    for stage,age in [('toddler',2),('child',6),('teen',13),('adult',19),('elder',47)]:
        previous=w.time;w.time=child['birth_time']+age*DAY;w.advance_life(previous,w.time)
        assert child['stage']==stage and child['presence']=='outside'
        assert child['career']['job'] is None and child['action'] is None
        if stage=='adult':assert not child.get('outside_care') and not child['guardians']
    loaded=World(state=w.export());same=loaded.people[child['id']]
    assert same['death_age']==child['death_age']
    loaded.time=same['birth_time']+same['death_age']*DAY
    loaded.advance_life(loaded.time-1,loaded.time)
    assert not same['alive'] and same['estate']['settled'] and same['id'] in loaded.people
    assert loaded.people['player']['age']==25 and loaded.people['player']['alive']
    assert loaded.assert_invariants()


def test_outside_calendar_checks_low_frequency_but_wakes_for_exact_deadlines():
    w,father,mother,h=pending_family();leave(w,father,mother)
    mother['pregnancy']['due']=w.time+7
    w.advance_life(w.time,w.time)
    checked=mother['outside_life_checked_at'];age=mother['age']
    assert mother['outside_life_next']==w.time+7
    w.time+=3;w.advance_life(w.time-3,w.time)
    assert mother['outside_life_checked_at']==checked and mother['age']==age
    frozen=w.export();w.step(60)
    assert w.time==frozen['time'] and mother['pregnancy']
    w.time+=4;w.advance_life(w.time-4,w.time)
    assert mother['pregnancy'] is None and w.town['outside_births']==1
    assert mother['age']==pytest.approx((w.time-mother['birth_time'])/DAY)
    assert mother['outside_life_next']==w.time+20


def test_family_returns_after_birth_with_same_child_and_compatible_beds():
    w,father,mother,h=pending_family();leave(w,father,mother)
    w.time+=DAY+1
    with patch.object(w.rng,'random',return_value=0):w.spawn_visitor()
    assert mother['presence']=='outside' and mother['pregnancy']
    w.time=mother['pregnancy']['due'];w.advance_life(w.time-1,w.time)
    child=w.people[father['children'][0]];identity=child['id'];ancestry=child['parents'][:]
    # Newborns can visit after the standard return interval and before becoming toddlers.
    w.time+=DAY+1
    with patch.object(w.rng,'random',return_value=0):w.spawn_visitor()
    assert all(w.people[pid]['presence']=='visitor' for pid in h['members'])
    assert child['id']==identity and child['parents']==ancestry and child['stage']=='infant'
    assert w.settle_visitor(father)
    assert all(w.people[pid]['presence']=='resident' for pid in h['members'])
    assert w.objects[child['bed']]['kind']=='crib'
    assert all(w.objects[w.people[pid]['bed']]['kind']=='bed' for pid in (father['id'],mother['id']))
    assert w.town['births']==0 and w.town['outside_births']==1 and w.town['immigrations']==4
    assert w.assert_invariants()


def test_returning_adult_household_cannot_treat_a_crib_as_an_adult_bed():
    w,father,mother,child,h=born_outside()
    child.update(stage='adult',age=19,guardians=[])
    for pid in h['members']:w.people[pid]['presence']='visitor'
    assert w.migration_available(father) is None
    for crib in w.objects.values():
        if crib['kind']=='crib' and not crib['assigned']:crib['kind']='bed'
    assert w.migration_available(father) is None


def test_departing_child_releases_growth_bed_as_a_crib_before_readmission():
    w=World();father,mother=w.people['n1'],w.people['n2']
    assert w.start_pregnancy(father,mother)
    w.time=mother['pregnancy']['due'];w.deliver_birth(mother);child=w.people[father['children'][0]]
    w.change_stage(child,'toddler');crib=w.objects[child['bed']]
    assert crib['kind']=='bed' and crib['assigned']==child['id']
    father['stress']=90;assert w.prepare_exit(father,'move_out')
    for p in (father,mother,child):w.complete_exit(p,'move_out')
    assert child['presence']=='outside' and child['bed'] is None and crib['assigned'] is None
    assert crib['kind']=='crib' and w.assert_invariants()


def test_save_restores_interrupted_household_exit_and_keeps_pending_birth():
    w,father,mother,h=pending_family();assert w.prepare_exit(father,'move_out')
    w.cancel_action(mother,'路线变化')
    w=World(state=json.loads(json.dumps(w.export())));mother=w.people['n2'];h=w.households['house1']
    w.town['visitor_next']=w.time+DAY;w.town_decision()
    assert h['exit_plan'] and mother['action']['kind']=='leave' and mother['pregnancy']['place']=='town'
    assert w.birth_reservations()==1 and w.assert_invariants()


def test_unreachable_family_member_prevents_partial_departure(monkeypatch):
    w,father,mother,h=pending_family();before=copy.deepcopy(mother['pregnancy']);path=w.nav.path
    monkeypatch.setattr(w.nav,'path',lambda p,destination: None if p['id']==mother['id'] else path(p,destination))
    assert not w.prepare_exit(father,'move_out')
    assert not h.get('exit_plan') and not father.get('exit_kind') and father['action'] is None
    assert mother['pregnancy']==before and w.birth_reservations()==1


def test_legacy_outside_guardianship_migrates_without_advancing_calendar_or_rng():
    w,father,mother,child,h=born_outside();state=w.export()
    state['config'].pop('outside_life_version');state['town'].pop('outside_births')
    legacy=state['people'][child['id']];legacy['guardians']=[];legacy['community_care']=True
    loaded=World(state=state);restored=loaded.people[child['id']]
    assert loaded.time==state['time'] and loaded.rng.getstate()==w.rng.getstate()
    assert restored['guardians'] and not restored['community_care'] and restored['id']==child['id']
    assert loaded.config['outside_life_version']==1 and loaded.assert_invariants()


def test_birth_during_departure_stays_in_town_until_family_reaches_boundary():
    w,father,mother,h=pending_family();mother['pregnancy']['due']=w.time+1
    assert w.prepare_exit(father,'move_out')
    w.step(1,force=True,allow_decisions=False)
    child=w.people[father['children'][0]]
    assert child['presence']=='resident' and child['bed'] and w.town['births']==1
    w.step(180,force=True,allow_decisions=False)
    assert all(w.people[pid]['presence']=='outside' for pid in h['members'])
    assert child['bed'] is None and w.town['emigrations']==3 and w.town['outside_births']==0
    assert len(w.residents())==8+w.town['births']+w.town['immigrations']-w.town['emigrations']
    assert w.assert_invariants()


def test_last_adult_dying_during_departure_keeps_child_with_town_care():
    w=World();parent,child=w.people['n3'],w.people['n4']
    assert w.settle_visitor(w.spawn_visitor());parent['stress']=90
    assert w.prepare_exit(parent,'move_out')
    w.die(parent);w.town_decision()
    h=w.households[child['household']]
    assert not h.get('exit_plan') and child['presence']=='resident' and not child.get('exit_kind')
    assert child['community_care'] and w.town['emigrations']==0
    assert w.assert_invariants()


def test_member_who_walks_away_from_boundary_is_not_teleported_outside():
    w,father,mother,h=pending_family();assert w.prepare_exit(father,'move_out')
    father.update(x=0,z=30.5);w.complete_exit(father,'move_out')
    father.update(x=0,z=26)
    mother.update(x=0,z=30.5);w.complete_exit(mother,'move_out')
    assert father['presence']=='resident' and mother['presence']=='resident'
    assert not father.get('exit_ready') and h['home'] and w.birth_reservations()==1
    w.town_decision();assert father['action']['kind']=='leave'
    w.step(120,force=True,allow_decisions=False)
    assert father['presence']=='outside' and mother['presence']=='outside'
    assert w.assert_invariants()
