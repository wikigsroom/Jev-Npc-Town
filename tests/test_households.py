from backend.world import World
from backend.content import DAY


def test_queue_order_cancel_and_command_replay():
    w=World();p=w.people['player']
    assert w.command({'op':'action','kind':'wait'})['ok']
    for kind in ['read','shower','eat']:
        assert w.command({'op':'enqueue','kind':kind,'id':'queued-'+kind})['ok']
    assert len(p['queue'])==3
    w.command({'op':'enqueue','kind':'read','id':'queued-read'})
    assert len(p['queue'])==3
    last=p['queue'][-1]['id']
    assert w.command({'op':'queue_move','entry':last,'direction':-1})['ok']
    assert p['queue'][1]['kind']=='eat'
    w.finish_action(p,p['action'])
    assert p['action']['kind']=='read' and len(p['queue'])==2
    w.command({'op':'cancel'})
    assert not p['action'] and not p['queue']


def test_household_management_does_not_exempt_npc_from_aging():
    w=World();p=w.people['n4']
    assert w.command({'op':'manage_house','household':p['household']})['ok']
    assert w.command({'op':'autonomy','value':False})['ok']
    assert w.command({'op':'action','actor':'n4','kind':'wait'})['ok']
    old=w.time;w.time+=DAY;w.advance_life(old,w.time)
    assert p['stage']=='adult' and w.people['player']['age']==25
    assert not w.command({'op':'action','actor':'n7','kind':'wait'})['ok']


def test_cohabitation_conserves_funds_food_and_dependencies():
    w=World();p,q=w.people['n4'],w.people['n5']
    p['stage']='adult';p['guardians']=[];p['partner']=q['id'];q['partner']=p['id']
    before=sum(h['money'] for h in w.households.values());food=sum(h['food'] for h in w.households.values())
    assert w.cohabit(p,q)
    assert p['household']==q['household']
    assert sum(h['money'] for h in w.households.values())==before
    assert sum(h['food'] for h in w.households.values())==food
    assert p['bed'] and q['bed'] and p['bed']!=q['bed']
    assert w.ledger and w.assert_invariants()


def test_community_care_requires_capacity_money_arrival_and_time():
    w=World();child=w.people['n4'];w.die(w.people['n3'])
    child['needs']={k:20 for k in child['needs']}
    w.town['fund']=0;w.community_care(child)
    assert not child.get('care_visit')
    w.town['fund']=1000;w.community_care(child)
    assert child.get('care_visit') and child['needs']['hunger']==20
    assert w.town['fund']==900
    for _ in range(240):w.advance_action(child,1)
    assert child['needs']['hunger']>90 and not child.get('care_visit')
    assert w.ledger[-1]['reason']=='nursery-service'


def test_duplicate_completion_does_not_duplicate_growth_reward():
    w=World();a,b=w.people['n1'],w.people['n2']
    w.start_pregnancy(a,b);w.time=b['pregnancy']['due'];w.deliver_birth(b)
    child=w.people[a['children'][0]]
    assert w.start_action(a,'care',child['id'])['ok']
    action=a['action'];w.finish_action(a,action);count=child['care_count']
    w.finish_action(a,action)
    assert child['care_count']==count


def test_household_exit_commits_all_members_together():
    w=World();p,q=w.people['n1'],w.people['n2']
    w.settle_visitor(w.spawn_visitor());p['stress']=90
    assert w.prepare_exit(p,'move_out')
    w.complete_exit(p,'move_out')
    assert p['presence']=='resident' and q['presence']=='resident'
    w.complete_exit(q,'move_out')
    assert p['presence']=='outside' and q['presence']=='outside'
    assert w.town['emigrations']==2
    assert w.assert_invariants()


def test_emergency_interrupt_releases_social_lock_without_iteration_crash():
    w=World();p,q=w.people['n1'],w.people['n2']
    w.start_action(p,'chat',q['id']);q['social_lock']=p['action']['id'];q['needs']['hunger']=1
    w.interrupt_for_needs(q)
    assert 'social_lock' not in q and p['action'] is None


def test_outside_child_growth_cannot_resize_a_reassigned_town_crib():
    w=World();p,q=w.people['n1'],w.people['n2'];w.start_pregnancy(p,q)
    w.time=q['pregnancy']['due'];w.deliver_birth(q);child=w.people[p['children'][0]]
    crib=w.objects[child['bed']];old_home=w.households[child['household']]['home'];p['stress']=90
    assert w.prepare_exit(p,'move_out')
    w.complete_exit(p,'move_out');w.complete_exit(q,'move_out')
    assert child['presence']=='outside' and child['bed'] is None and crib['assigned'] is None
    h=w.new_household('replacement-house',old_home)
    baby=w.create_person('replacement-baby','新邻居','f',0,h['id'],None,0,parents=['n3']);baby['guardians']=['n3']
    crib['assigned']=baby['id'];baby['bed']=crib['id']
    w.change_stage(child,'toddler')
    assert crib['kind']=='crib' and crib['assigned']==baby['id']
    w.assert_invariants()
