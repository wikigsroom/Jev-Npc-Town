from backend.world import World
from backend.navigation import object_anchor


def test_new_household_member_can_exit_old_door_without_reentering():
    w=World();p=w.people['n4'];b=w.buildings['home4']
    # The member belongs to home2, but was crossing home4 when permission ended.
    p.update(x=b['x']+.5,z=b['z']+b['d']/2)
    fridge=next(o for o in w.objects.values() if o['building']=='shop' and o['kind']=='fridge')
    assert not w.nav.allowed(p,b)
    assert w.nav.path(p,object_anchor(fridge)) is not None
    assert w.nav.move(p,0,1,.5)
    assert not w.nav.segment_clear([p['x'],p['z']],[p['x'],p['z']-1],p)
    assert w.nav.path(p,[b['x'],b['z']]) is None


def test_failed_urgent_route_has_bounded_retry_and_reacts_to_geometry(monkeypatch):
    w=World();p=w.people['n1'];p['needs']['hunger']=1;calls=[]
    def no_route(*args):calls.append(1);return None
    monkeypatch.setattr(w.nav,'path',no_route)
    for _ in range(200):w.interrupt_for_needs(p)
    assert len(calls)==1 and p['action'] is None
    w.nav.rebuild();w.interrupt_for_needs(p)
    assert len(calls)==2
    w.time+=11;w.interrupt_for_needs(p)
    assert len(calls)==3
