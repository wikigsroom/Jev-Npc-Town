from backend.world import World
from backend.content import DAY


def meeting(w,p='n1',q='n2'):
    m={'id':'meeting-test','host':p,'guest':q,'place':'home1','start':w.time+30,'end':w.time+150,'status':'scheduled','attended':False}
    w.town['meetings']=[m];return m


def test_private_memory_requires_participation_and_retelling_keeps_source():
    w=World();a,b,c=[w.people[k] for k in ['n1','n2','n3']]
    for p in [a,b,c]:p.update(x=0,z=12)
    original=w.event('personal',[a['id']],'独自完成的私人练习','I privately practiced a skill.')
    assert original['id'] not in b['memories'] and original['id'] not in c['memories']
    report=w.retell_memory(a,b)
    assert report['source_event']==original['id'] and report['knowledge']=='reported'
    assert report['id'] in b['memories'] and report['id'] not in c['memories']
    assert original['id'] not in b['memories']
    assert 'not something I witnessed' in report['summary']


def test_meeting_requires_both_attendees_and_releases_permission():
    w=World();m=meeting(w);w.people['n2'].update(x=0,z=12);w.time=m['start'];w.town_decision()
    assert m['status']=='meeting' and not m['attended']
    assert w.people['n2']['permissions']['home1']==m['end']
    w.time=m['end']+1;w.town_decision()
    assert m['status']=='missed' and 'home1' not in w.people['n2']['permissions']
    assert w.events[-2]['kind']=='meeting' or any(e['kind']=='meeting' and 'without both' in e['summary'] for e in w.events)


def test_meeting_attendance_and_explicit_cancellation():
    w=World();m=meeting(w);b=w.buildings[m['place']]
    for pid in ['n1','n2']:w.people[pid].update(x=b['x'],z=b['z']+b['d']/2+1)
    w.time=m['start'];w.town_decision()
    assert m['attended']
    assert not w.meeting_available(w.people['n1'],w.people['n3'])
    w.command({'op':'manage_house','household':'house1'})
    assert w.command({'op':'meeting_cancel','actor':'n1','meeting':m['id']})['ok']
    assert m['status']=='cancelled'
    assert not w.command({'op':'meeting_cancel','actor':'n1','meeting':m['id']})['ok']


def test_death_frees_living_partner_and_informs_only_present_friends():
    w=World();a,b=w.people['n1'],w.people['n2'];c=w.people['n3']
    w.relation(a['id'],c['id'],70);c['presence']='outside'
    w.die(a)
    assert b['partner'] is None and b['past_partners'][0]['person']==a['id']
    death=next(e for e in w.events if e['kind']=='death')
    assert death['id'] in b['memories'] and death['id'] not in c['memories']
    assert not c['mood_effects']
    assert a['id'] in b['relations']


def test_visitor_household_leaves_atomically_with_infant():
    w=World();p,q=w.people['n1'],w.people['n2'];w.start_pregnancy(p,q)
    w.time=q['pregnancy']['due'];w.deliver_birth(q)
    h=w.households[p['household']];h['home']=None
    for pid in h['members']:w.people[pid]['presence']='visitor'
    w.assign_beds();assert w.prepare_exit(p,'leave')
    w.complete_exit(p,'leave');assert p['presence']=='visitor'
    w.complete_exit(q,'leave')
    assert all(w.people[pid]['presence']=='outside' for pid in h['members'])
    assert w.town['emigrations']==0


def test_returned_worker_keeps_career_progress_when_position_available():
    w=World();p=w.people['n1'];p['career'].update(level=2,hours=40)
    w.assign_job(p)
    assert p['career']['level']==2 and p['career']['hours']==40
