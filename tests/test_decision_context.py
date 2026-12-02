from backend.world import World


def prepared():
    world=World(seed=2301)
    actor,neighbor=world.people['n3'],world.people['n5']
    for person in world.active():
        world.cancel_action(person)
        person['needs']={k:85. for k in person['needs']}
        person['next_family']=100000.
    for household in world.households.values():household.update(food=15,meals=4)
    actor.update(x=0.,z=12.)
    neighbor.update(x=.8,z=12.)
    world.time=17*60
    return world,actor,neighbor


def memories(world,actor,neighbor):
    relevant=world.event('social',[actor['id'],neighbor['id']],'兑现约定',
                         'The neighbor kept the agreement and helped me.')
    for index in range(6):
        world.event('growth',[actor['id']],'读书',f'I practised {actor["interest_focus"]} on page {index}.')
    return relevant


def test_legal_help_and_invitations_reach_autonomous_choices():
    world,actor,neighbor=prepared()
    for kind in ['help','invite','chat']:
        assert world.legal_action(actor,kind,neighbor['id'])[0]
    offered=set()
    for minute in range(0,120,5):
        world.time=17*60+minute
        choices=world.feasible_options(actor)
        assert 2<=len(choices)<=8
        assert all(world.legal_action(actor,o['id'],o['target'])[0] for o in choices)
        offered.update(o['id'] for o in choices)
    assert {'help','invite','chat','read','exercise'}<=offered


def test_current_target_memory_survives_unrelated_recent_activity():
    world,actor,neighbor=prepared()
    relevant=memories(world,actor,neighbor)
    options=[{'id':'help','target':neighbor['id']},{'id':'read','target':None}]
    state,selected=world.observed_context(actor,options=options)
    assert relevant['id'] in selected and relevant['summary'] in state
    assert len(selected)<=5
    assert 'Your own relationship with '+neighbor['name'] in state


def test_relevance_cannot_bypass_observer_permission():
    world,actor,neighbor=prepared()
    hidden=world.event('private',[neighbor['id']],'私事','UNOBSERVED_PRIVATE_EVENT',observers=[])
    actor['memories'].append(hidden['id'])
    state,selected=world.observed_context(actor,participants=[neighbor['id']],topic='private')
    assert hidden['id'] not in selected and hidden['summary'] not in state
    assert 'none available' in state


def test_social_response_retrieves_memories_about_its_actual_requester():
    class Capture:
        failed=False
        def submit(self,request):self.request=request;return True
    world,actor,neighbor=prepared()
    world.broker=Capture()
    relevant=memories(world,neighbor,actor)
    assert world.start_action(actor,'chat',neighbor['id'])['ok']
    world.begin_social(actor,actor['action'])
    request=world.broker.request
    assert request['actor']==neighbor['id'] and request['initiator']==actor['id']
    assert relevant['id'] in request['memories'] and relevant['summary'] in request['state']
    assert {o['id'] for o in request['options']}=={'accept','decline'}


def test_urgent_physical_options_survive_variety_budget():
    world,actor,neighbor=prepared()
    actor['needs'].update(hunger=4.,bladder=3.,energy=10.)
    for minute in range(60):
        world.time=17*60+minute
        choices={o['id'] for o in world.feasible_options(actor)}
        assert {'eat','toilet'}<=choices


def test_preference_change_does_not_choose_candidates_for_the_model():
    world,actor,neighbor=prepared()
    before={o['id'] for o in world.feasible_options(actor)}
    actor['traits']['outgoing']=100-actor['traits']['outgoing']
    actor['traits']['kind']=100-actor['traits']['kind']
    after={o['id'] for o in world.feasible_options(actor)}
    assert before==after
