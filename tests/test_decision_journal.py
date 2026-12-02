import copy
from backend.world import World
from backend.storage import Storage


def choice(w,actor='n1'):
    return w.begin_decision_record(w.people[actor],[{'id':'wait','target':None,'text':'Wait'}],context='Actual input')


def test_historical_needs_and_known_memories_are_immutable():
    w=World();p=w.people['n1']
    known=w.event('test',['n1'],'亲历事件')
    secret=w.event('test',['n3'],'另一位居民的私人事件')
    rid=w.begin_decision_record(p,[{'id':'wait','target':None}],memories=[known['id'],secret['id']])
    facts=copy.deepcopy(w.journal['records'][rid]['facts'])
    p['needs']['hunger']=0;known['text']='later changed'
    assert w.journal['records'][rid]['facts']==facts
    assert [m['id'] for m in facts['memories']]==[known['id']]


def test_paginated_actor_history_survives_hot_cache_eviction(tmp_path):
    w=World();store=Storage(tmp_path);w.attach_journal(store)
    ids=[choice(w,'n1' if i%2 else 'n2') for i in range(160)]
    assert len(w.journal['records'])==128
    seen=[];before=None
    while True:
        page=store.decision_page(w,'n1',before=before,limit=17)
        assert all(r['actor']=='n1' for r in page['records'])
        seen.extend(r['id'] for r in page['records'])
        before=page['next_before']
        if before is None:break
    assert seen==list(reversed(ids[1::2]))
    store.close()


def test_load_branch_does_not_expose_future_revisions(tmp_path):
    w=World();store=Storage(tmp_path);w.attach_journal(store)
    first=choice(w);w.revise_decision(first,status='selected',chosen='wait',chosen_label='稍作停留')
    saved=w.export()
    w.revise_decision(first,status='completed',reason='future completion')
    future=choice(w)
    loaded=World(state=saved);loaded.attach_journal(store,fork=True)
    assert loaded.snapshot()['id']==w.snapshot()['id']
    assert loaded.snapshot()['decision_branch']!=w.snapshot()['decision_branch']
    page=store.decision_page(loaded,'n1')
    assert [r['id'] for r in page['records']]==[first]
    assert page['records'][0]['status']=='selected'
    assert not store.decision_page(loaded,'n1',decision=future)['records']
    loaded.revise_decision(first,status='interrupted',reason='different branch')
    assert store.decision_page(loaded,'n1')['records'][0]['status']=='interrupted'
    assert store.decision_page(w,'n1',decision=first)['records'][0]['status']=='completed'
    store.close()


def test_rule_action_completion_is_not_relabelled_as_interruption():
    w=World();p=w.people['n1']
    assert w.start_action(p,'wait',source='schedule')['ok']
    action=p['action'];rid=action['decision_id']
    w.finish_action(p,action)
    row=w.journal['records'][rid]
    assert row['source']=='schedule' and row['status']=='completed'
    assert row['model_result'] is None


def test_interrupt_preserves_exact_decision_input():
    w=World();p=w.people['n1'];rid=choice(w)
    original=copy.deepcopy(w.journal['records'][rid]['facts'])
    assert w.start_action(p,'wait',source='model',decision_id=rid)['ok']
    w.cancel_action(p,'需要先照顾孩子')
    row=w.journal['records'][rid]
    assert row['status']=='interrupted' and row['reason']=='需要先照顾孩子'
    assert row['context']=='Actual input' and row['facts']==original
