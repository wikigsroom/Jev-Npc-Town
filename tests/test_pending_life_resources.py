"""Delayed transport replies across real lifecycle and housing transactions.

Replies are controlled test doubles, not NanoJev quality or timing evidence.
"""
import copy

import pytest

from backend.content import DAY
from backend.world import World


class DelayedReplies:
    failed = False

    def __init__(self):
        self.requests = []
        self.replies = []

    def available(self):
        return True

    def submit(self, request):
        self.requests.append(copy.deepcopy(request))
        return True

    def poll(self):
        return self.replies.pop(0) if self.replies else None

    def answer(self, request_id, choice):
        self.replies.append({'id': request_id, 'result': {
            'id': choice, 'seconds': .01, 'provider': 'controlled-rule-test-double'}})


def submit(world, broker, person, kind, target=None):
    options = [{'id': kind, 'text': kind, 'target': target},
               {'id': 'wait', 'text': 'Wait before deciding.', 'target': None}]
    state, memories = world.observed_context(person)
    assert world.submit_decision(person, 'daily', state, options, 'Choose an action.', memories=memories)
    return broker.requests[-1]['id']


def visitor(world):
    person = world.spawn_visitor()
    assert person
    world.cancel_action(person)
    person.update(x=0, z=12, last_visit=world.time-121)
    return person


def funds(world):
    return world.town['fund'] + sum(h['money'] for h in world.households.values()) + sum(p['wallet'] for p in world.people.values())


def test_delayed_work_cannot_revive_a_dead_actor_or_repeat_an_estate():
    broker = DelayedReplies(); world = World(broker=broker)
    person = world.people['n1']; target = world.find_target(person, 'work')
    assert world.legal_action(person, 'work', target)[0]
    request_id = submit(world, broker, person, 'work', target)
    facts = copy.deepcopy(world.journal['records'][request_id]['facts'])
    world.die(person)
    estate = copy.deepcopy(person['estate']); total = funds(world)
    broker.answer(request_id, 'work'); world.collect_decisions()
    assert not person['alive'] and person['action'] is None
    assert person['estate'] == estate and funds(world) == total
    record = world.journal['records'][request_id]
    assert record['status'] == 'stale' and record['facts'] == facts
    assert world.stats['model'] == 0 and world.stats['stale'] == 1
    before_duplicate = world.export()
    broker.answer(request_id, 'work'); world.collect_decisions()
    assert world.export() == before_duplicate
    assert world.assert_invariants()


def test_delayed_school_choice_cannot_override_adulthood():
    broker = DelayedReplies(); world = World(broker=broker)
    person = world.people['n4']; target = world.find_target(person, 'study')
    assert person['stage'] == 'teen' and world.legal_action(person, 'study', target)[0]
    request_id = submit(world, broker, person, 'study', target)
    previous = world.time; world.time = person['birth_time'] + 19*DAY + .01
    world.advance_life(previous, world.time)
    assert person['stage'] == 'adult' and person['career']['job']
    attendance = person['education']['attendance']; skills = person['skills'].copy()
    broker.answer(request_id, 'study'); world.collect_decisions()
    assert person['action'] is None and person['education']['attendance'] == attendance
    assert person['skills'] == skills and world.stats['model'] == 0
    assert world.journal['records'][request_id]['status'] == 'stale'
    assert world.assert_invariants()


def test_delayed_care_cannot_use_an_outdated_child_stage():
    broker = DelayedReplies(); world = World(broker=broker)
    father, mother = world.people['n1'], world.people['n2']
    assert world.start_pregnancy(father, mother)
    world.time = mother['pregnancy']['due']; world.deliver_birth(mother)
    child = world.people[father['children'][0]]
    request_id = submit(world, broker, father, 'care', child['id'])
    previous = world.time; world.time = child['birth_time'] + 6*DAY + .01
    world.advance_life(previous, world.time)
    assert child['stage'] == 'child'
    care_count = child.get('care_count', 0); needs = child['needs'].copy()
    broker.answer(request_id, 'care'); world.collect_decisions()
    assert father['action'] is None and child.get('care_count', 0) == care_count and child['needs'] == needs
    assert world.stats['model'] == 0 and world.journal['records'][request_id]['status'] == 'stale'
    assert world.assert_invariants()


def test_delayed_settlement_cannot_bring_back_a_departed_visitor():
    broker = DelayedReplies(); world = World(broker=broker)
    person = visitor(world)
    assert world.migration_available(person)
    request_id = submit(world, broker, person, 'settle')
    before_immigration = world.town['immigrations']; wallet = person['wallet']
    assert world.prepare_exit(person, 'leave')
    world.step(120, force=True, allow_decisions=False)
    assert person['presence'] == 'outside'
    broker.answer(request_id, 'settle'); world.collect_decisions()
    assert person['presence'] == 'outside' and person['household'] is None and person['wallet'] == wallet
    assert world.town['immigrations'] == before_immigration and world.stats['model'] == 0
    assert world.journal['records'][request_id]['status'] == 'stale'
    assert world.assert_invariants()


@pytest.mark.parametrize('reverse', [False, True])
def test_two_pending_visitors_cannot_claim_the_last_home_twice(reverse):
    broker = DelayedReplies(); world = World(broker=broker)
    assert world.settle_visitor(visitor(world))
    people = [visitor(world), visitor(world)]
    offered = [world.migration_available(person) for person in people]
    assert offered[0] and offered[0] == offered[1]
    requests = [submit(world, broker, person, 'settle') for person in people]
    order = [1, 0] if reverse else [0, 1]
    winner, loser = [people[index] for index in order]
    wallet = loser['wallet']; total = funds(world); before = world.town['immigrations']
    for index in order:broker.answer(requests[index], 'settle')
    world.collect_decisions()
    assert winner['presence'] == 'resident' and winner['bed']
    assert loser['presence'] == 'visitor' and loser['household'] is None and loser['wallet'] == wallet
    assert world.town['immigrations'] == before+1 and funds(world) == total
    assert world.stats['model'] == 1 and world.stats['stale'] == 1 and world.stats['errors'] == 0
    homes = [h['home'] for h in world.households.values() if h['home'] and h['members']]
    assert len(homes) == len(set(homes))
    assert world.journal['records'][requests[order[1]]]['status'] == 'rejected'
    assert world.assert_invariants()


def test_pending_immigration_cannot_spend_a_newly_reserved_birth_place():
    broker = DelayedReplies(); world = World(broker=broker)
    world.config['resident_cap'] = len(world.residents())+1
    person = visitor(world); assert world.migration_available(person)
    request_id = submit(world, broker, person, 'settle')
    father, mother = world.people['n1'], world.people['n2']
    assert world.start_pregnancy(father, mother)
    reservation = copy.deepcopy(mother['pregnancy']); wallet = person['wallet']
    broker.answer(request_id, 'settle'); world.collect_decisions()
    assert person['presence'] == 'visitor' and person['wallet'] == wallet and person['household'] is None
    assert mother['pregnancy'] == reservation and world.town['immigrations'] == 0
    assert world.journal['records'][request_id]['status'] == 'rejected'
    assert world.stats['model'] == 0 and world.stats['stale'] == 1
    world.time = reservation['due']; world.deliver_birth(mother)
    child = world.people[father['children'][0]]
    assert child['alive'] and child['bed'] == reservation['crib']
    assert world.town['births'] == 1 and len(world.residents()) == world.config['resident_cap']
    assert world.assert_invariants()


@pytest.mark.parametrize('all_empty_homes', [False, True])
def test_single_new_arrival_needs_an_actual_adult_bed(all_empty_homes):
    world = World(); person = visitor(world)
    homes = ['home5', 'home6'] if all_empty_homes else ['home5']
    # Explicit empty-house fixture: all cribs remain, adult beds are unavailable.
    for key, obj in list(world.objects.items()):
        if obj['building'] in homes and obj['kind'] == 'bed':
            assert not obj['users'] and not obj['assigned'] and not obj['protected']
            del world.objects[key]
    world.nav.rebuild(); assert world.assert_invariants()
    wallet = person['wallet']
    if all_empty_homes:
        assert world.migration_available(person) is None
        assert not world.settle_visitor(person)
        assert person['wallet'] == wallet and person['household'] is None
    else:
        assert world.migration_available(person) == 'home6'
        assert world.settle_visitor(person)
        assert world.objects[person['bed']]['kind'] == 'bed'
        assert world.objects[person['bed']]['building'] == 'home6'
    assert world.assert_invariants()
