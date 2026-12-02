"""Archive browsing is read-only, bounded, and distinct from NPC knowledge."""
import json
from http.client import HTTPConnection
from pathlib import Path
import os
import queue
import subprocess
import sys
import threading

import pytest
from backend.world import World
from backend.storage import Storage
from backend.profiles import person_profile


def test_guardian_does_not_become_parent_and_cohabitant_is_not_a_relative():
    w=World();child=w.people['n4'];child['guardians']=['n1']
    before=w.export();profile=person_profile(w,'n4')
    assert [p['id'] for p in profile['parents']]==['n3']
    assert [p['id'] for p in profile['guardians']]==['n1']
    guardian=person_profile(w,'n1')
    assert [p['id'] for p in guardian['wards']['items']]==['n4']
    assert guardian['children']['items']==[]
    assert guardian['partners']['items'][0]['person']['id']=='n2'
    assert person_profile(w,'n5')['parents'][0]['id']=='n6'
    assert w.export()==before


def test_dead_partner_and_parent_remain_browsable_after_save_reload(tmp_path):
    w=World();w.die(w.people['n1']);w.die(w.people['n6'])
    store=Storage(tmp_path)
    try:
        store.save('family','Family history',w.export());loaded=World(state=store.load('family'))
    finally:store.close()
    frozen=loaded.export();survivor=person_profile(loaded,'n2');dead=person_profile(loaded,'n1')
    assert survivor['partners']['items'][0]['kind']=='death'
    assert survivor['partners']['items'][0]['person']['id']=='n1'
    assert dead['person']['alive'] is False and dead['person']['death_time']==w.time
    assert person_profile(loaded,'n5')['parents'][0]['alive'] is False
    assert person_profile(loaded,'n6')['children']['items'][0]['id']=='n5'
    assert dead['wards']['items']==[]
    assert loaded.export()==frozen
    assert 'death_age' not in json.dumps(dead) and 'memories' not in json.dumps(dead)


def test_outside_community_guardianship_and_bounded_relationship_pages():
    w=World();h=w.new_household('outside-family',None,100,4)
    for i in range(8):
        child=w.create_person(f'outside-{i}',f'远方孩子{i}','f',4,h['id'],None,2,presence='outside',parents=['n3'])
        w.people['n3']['children'].append(child['id']);w.ensure_guardians(child)
    before=w.export();ids=[]
    for page in range(3):
        value=person_profile(w,'n3',children=page)['children'];assert len(value['items'])<=3
        ids.extend(p['id'] for p in value['items'])
    assert ids==w.people['n3']['children'] and len(set(ids))==9
    assert person_profile(w,'n3',children=999)['children']['page']==2
    outside=person_profile(w,'outside-0')
    assert outside['care']=='outside' and outside['guardians']==[]
    assert outside['parents'][0]['id']=='n3' and outside['person']['presence']=='outside'
    assert w.export()==before and w.assert_invariants()


def test_milestones_page_without_gaps_and_survive_new_append():
    w=World();p=w.people['n4']
    p['milestones']=[{'key':str(i),'time':540+i,'text':f'人生片段{i}'} for i in range(31)]
    frozen=w.export();cursor=None;keys=[]
    while True:
        history=person_profile(w,'n4',before=cursor)['history'];assert len(history['items'])<=12
        keys.extend(m['key'] for m in history['items']);cursor=history['next_before']
        if cursor is None:break
    assert keys==[str(i) for i in reversed(range(31))] and w.export()==frozen
    old=person_profile(w,'n4',before=19)['history']
    p['milestones'].append({'key':'31','time':571,'text':'新的片段'})
    updated=person_profile(w,'n4',before=19)['history']
    assert updated['items']==old['items'] and updated['total']==32 and updated['has_newer']
    assert updated['previous_before']==31
    latest=person_profile(w,'n4')['history'];latest['items'][0]['text']='仅改动返回值'
    assert p['milestones'][-1]['text']=='新的片段'


@pytest.mark.parametrize('value',['-1','1.2','nan','','2147483648','01'])
def test_invalid_profile_pages_rejected(value):
    with pytest.raises(ValueError):person_profile(World(),'n1',children=value)


def test_profile_http_requires_session_validates_cursor_and_leaves_state_unchanged(tmp_path):
    root=Path(__file__).resolve().parents[1];messages=queue.Queue()
    with (tmp_path/'service.log').open('w',encoding='utf-8') as errors:
        process=subprocess.Popen([sys.executable,'-m','backend.service','--no-model','--data',str(tmp_path/'data')],
            cwd=root,stdout=subprocess.PIPE,stderr=errors,text=True,encoding='utf-8',
            creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        reader=threading.Thread(target=lambda:[messages.put(line) for line in process.stdout],daemon=True);reader.start()
        connection=None
        try:
            ready=json.loads(messages.get(timeout=25));assert ready['ready']
            connection=HTTPConnection('127.0.0.1',ready['port'],timeout=8)
            def get(route,authorized=True):
                connection.request('GET',route,headers={'Authorization':'Bearer '+ready['token']} if authorized else {})
                response=connection.getresponse();return response.status,json.loads(response.read())
            before=get('/api/state')[1]
            assert get('/api/person?actor=n4',False)[0]==401
            assert get('/api/person?actor=absent')[0]==404
            for query in ['before=-1','children=','wards=1.2','partners=2147483648']:
                assert get('/api/person?actor=n4&'+query)[0]==400
            code,value=get('/api/person?actor=n4');assert code==200
            assert value['world']==before['id'] and value['person']['id']=='n4'
            assert value['parents'][0]['id']=='n3' and 'death_age' not in value['person']
            after=get('/api/state')[1]
            for key in ['people','archive','time','stats','events','decision_revision']:
                assert after[key]==before[key]
        finally:
            if connection:connection.close()
            if process.poll() is None:process.terminate();process.wait(timeout=10)
            reader.join(timeout=2);process.stdout.close()
