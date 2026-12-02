from backend.world import World


class Queue:
    failed=False
    def __init__(self):self.ready=False;self.requests=[]
    def available(self):return self.ready
    def submit(self,r):self.requests.append(r);return self.ready


def setup():
    q=Queue();w=World(broker=q)
    for p in w.active():p['next_decision']=w.time+100
    w.people['n1']['next_decision']=0
    return w,q,w.people['n1']


def test_busy_queue_counts_one_pending_opportunity_until_dispatch():
    w,q,p=setup()
    for _ in range(8):w.dispatch_decisions();w.time+=2
    assert w.stats['eligible']==1 and p['model_opportunity']
    q.ready=True;w.dispatch_decisions()
    assert w.stats['eligible']==1 and len(q.requests)==1
    assert not p['model_opportunity']


def test_cancelled_deferred_opportunity_stays_in_denominator():
    w,q,p=setup();w.dispatch_decisions()
    assert w.start_action(p,'wait')['ok']
    assert w.stats['eligible']==1 and w.stats['model']==0
    assert w.stats['opportunities_cancelled']==1


def test_unavailable_social_response_keeps_opportunity_without_consent():
    w,q,p=setup()
    assert not w.submit_decision(p,'social','state',[{'id':'accept','text':'Accept'},{'id':'decline','text':'Decline'}],'Accept?',initiator='n2',action_id='invitation')
    assert w.stats['eligible']==1 and w.stats['fallback']==1 and not w.pending


def test_daily_requests_leave_a_worker_slot_for_social_response():
    w,q,p=setup();q.ready=True
    w.people['n2']['next_decision']=0;w.people['n3']['next_decision']=0
    w.dispatch_decisions()
    assert len(w.pending)==2 and len(q.requests)==2
    assert w.people['n3']['model_opportunity'] and w.stats['eligible']==3
    assert w.submit_decision(w.people['n4'],'social','state',
        [{'id':'accept','text':'Accept'},{'id':'decline','text':'Decline'}],
        'Accept?',initiator='n5',action_id='invitation')
    assert len(w.pending)==3 and q.requests[-1]['kind']=='social'
    assert w.stats['eligible']==4 and w.stats['fallback']==0


def test_restored_world_cannot_adopt_a_previous_worlds_late_result():
    class Replies(Queue):
        def __init__(self):super().__init__();self.ready=True;self.replies=[]
        def poll(self):return self.replies.pop(0) if self.replies else None
    q=Replies();old=World(broker=q);saved=old.export()
    options=[{'id':'wait','text':'Wait','target':None},{'id':'rest','text':'Rest','target':None}]
    old.submit_decision(old.people['n1'],'daily','Earlier context',options,'Choose')
    old_id=next(iter(old.pending))
    restored=World(broker=q,state=saved);restored.paused=False
    restored.submit_decision(restored.people['n1'],'daily','New context',options,'Choose')
    new_id=next(iter(restored.pending))
    assert old.seq==restored.seq and old_id!=new_id
    q.replies.append({'id':old_id,'result':{'id':'wait','seconds':.01}})
    restored.collect_decisions()
    assert restored.stats['model']==0 and new_id in restored.pending
    q.replies.append({'id':new_id,'result':{'id':'wait','seconds':.01}})
    restored.collect_decisions()
    assert restored.stats['model']==1 and not restored.pending


def test_family_agenda_has_real_postponement_and_a_bounded_cooldown():
    from backend.content import DAY
    class Answer(Queue):
        def poll(self):
            if self.requests:
                return {'id':self.requests.pop(0)['id'],'result':{'id':'wait','seconds':.01}}
            return None
    q=Answer();q.ready=True;w=World(broker=q,life_scale=8);p=w.people['n1']
    for who in w.active():who['next_decision']=w.time+100
    p['next_decision']=0;p['next_family']=0
    w.dispatch_decisions();request=q.requests[0]
    assert request['decision_class']=='family-intent' and {o['id'] for o in request['options']}=={'family','wait'}
    w.collect_decisions()
    assert not w.people['n2']['pregnancy'] and p['next_family']==w.time+DAY/8
    assert w.decision_agenda(p,w.feasible_options(p))[2]=='daily'
