"""Complete rule workflows through movement and commands; no model or UI claims."""
import copy
import pytest
from backend.world import World
from backend.storage import Storage
from backend.navigation import object_anchor, distance


def advance_until(w,condition,limit=600):
    for _ in range(limit):
        if condition():return
        w.step(.5,allow_decisions=False)
    raise AssertionError('Workflow did not reach its expected state within 300 game minutes')


@pytest.mark.parametrize('actor',['player','n1'])
def test_groceries_cooking_and_eating_use_routes_and_consistent_resources(actor):
    w=World();p=w.people[actor];h=w.households[p['household']]
    h['food']=h['meals']=0;p['needs']['hunger']=30
    money=h['money'];stock=w.town['stock'];start=(p['x'],p['z'])
    assert w.command({'op':'pause','value':False})['ok']
    if actor=='player':assert w.command({'op':'action','kind':'buy'})['ok']
    else:assert w.start_action(p,'buy',source='safety-rule')['ok']
    visited=[]
    for _ in range(600):
        action=p['action']
        if action and action['phase']=='active' and (not visited or visited[-1]['kind']!=action['kind']):
            target=w.objects[action['target']]
            visited.append({'kind':action['kind'],'building':target['building'],'source':action['source']})
            assert distance([p['x'],p['z']],object_anchor(target))<1.1
        if not action:
            if actor=='player' and len(visited)<3:
                assert w.command({'op':'action','kind':['buy','cook','eat'][len(visited)]})['ok']
            else:break
        w.step(.5,allow_decisions=False)
    assert [row['kind'] for row in visited]==['buy','cook','eat']
    assert [row['building'] for row in visited]==['shop',h['home'],h['home']]
    assert [row['source'] for row in visited]==(['player']*3 if actor=='player' else ['safety-rule','plan','plan'])
    assert not p['action'] and not p['queue'] and distance(start,[p['x'],p['z']])>1
    assert h['money']==money-1200 and w.town['stock']==stock-4
    assert h['food']==3 and h['meals']==1 and p['needs']['hunger']>70
    purchases=[row for row in w.ledger if row['reason']=='groceries']
    assert len(purchases)==1 and purchases[0]['delta']==-1200
    assert all(actor not in o['users'] for o in w.objects.values())
    assert w.stats['model']==0 and w.assert_invariants()


def test_save_during_cooking_preserves_consumption_and_finishes_only_once(tmp_path):
    w=World();p=w.people['player'];h=w.households['house0'];h['food']=5;h['meals']=0
    assert w.command({'op':'pause','value':False})['ok']
    assert w.command({'op':'action','kind':'cook'})['ok']
    advance_until(w,lambda:p['action']['started'])
    assert h['food']==4 and h['meals']==0
    assert w.command({'op':'pause','value':True})['ok']
    frozen=w.export();w.step(120,allow_decisions=False)
    assert w.export()==frozen
    with_storage=Storage(tmp_path)
    try:
        with_storage.save('cooking','Cooking in progress',w.export())
        loaded=World(state=with_storage.load('cooking'))
    finally:with_storage.close()
    actor=loaded.people['player'];house=loaded.households['house0']
    saved_action=actor['action']
    assert loaded.paused and saved_action['started'] and saved_action['elapsed']==p['action']['elapsed']
    assert loaded.command({'op':'pause','value':False})['ok']
    advance_until(loaded,lambda:actor['action'] is None)
    assert house['food']==4 and house['meals']==2
    loaded.finish_action(actor,saved_action)
    assert house['food']==4 and house['meals']==2
    assert all('player' not in o['users'] for o in loaded.objects.values())
    assert loaded.assert_invariants()


def test_furniture_buy_move_use_and_sell_preserves_occupancy_navigation_and_money():
    w=World();p=w.people['player'];h=w.households['house0'];money=h['money']
    bought=w.command({'id':'buy-chair','op':'furniture','action':'buy','kind':'chair','x':-18,'z':16.5,'rotation':0})
    assert bought['ok'];oid=bought['object'];assert h['money']==money-3500
    assert w.command({'id':'buy-chair','op':'furniture','action':'buy','kind':'chair','x':-18,'z':16.5})==bought
    assert h['money']==money-3500
    assert w.command({'op':'furniture','action':'move','object':oid,'x':-18,'z':17.4,'rotation':90})['ok']
    assert w.objects[oid]['rotation']==90
    assert w.command({'op':'pause','value':False})['ok']
    assert w.command({'op':'action','kind':'rest','target':oid})['ok']
    advance_until(w,lambda:p['action']['started'])
    assert distance([p['x'],p['z']],object_anchor(w.objects[oid]))<1.1
    assert w.command({'op':'pause','value':True})['ok']
    before=copy.deepcopy(w.objects[oid]);version=w.nav.version
    assert not w.command({'op':'furniture','action':'move','object':oid,'x':-22,'z':18,'rotation':0})['ok']
    assert not w.command({'op':'furniture','action':'sell','object':oid})['ok']
    assert w.objects[oid]==before and w.nav.version==version and h['money']==money-3500
    assert w.command({'op':'cancel'})['ok']
    sale={'id':'sell-chair','op':'furniture','action':'sell','object':oid}
    assert w.command(sale)['ok'] and w.command(sale)['ok']
    assert oid not in w.objects and h['money']==money-1750
    assert len([r for r in w.ledger if r['reason']=='furniture-buy'])==1
    assert len([r for r in w.ledger if r['reason']=='furniture-sale'])==1
    assert w.nav.path(p,[-18,17.4]) is not None and w.assert_invariants()


@pytest.mark.parametrize('operation',['buy','move'])
def test_rejected_route_blocking_furniture_preserves_world_and_navigation(operation):
    w=World();object_id=None
    if operation=='move':
        result=w.command({'op':'furniture','action':'buy','kind':'chair','x':-18,'z':16.5,'rotation':0})
        assert result['ok'];object_id=result['object']
    before=w.export();navigation=w.nav;version=navigation.version
    essential=[o for o in w.objects.values() if o['building']=='home0' and o['kind'] in ('bed','fridge','toilet','shower')]
    routes=[navigation.path(w.people['player'],object_anchor(o)) for o in essential]
    result=w.command({'op':'furniture','action':operation,'object':object_id,'kind':'chair','x':-22,'z':18,'rotation':0})
    assert not result['ok'] and '阻塞' in result['error']
    assert w.export()==before and w.nav is navigation and w.nav.version==version
    assert [navigation.path(w.people['player'],object_anchor(o)) for o in essential]==routes
