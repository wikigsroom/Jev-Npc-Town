"""Real NanoJev choices executed by production World; prepared lawful fixtures.
No output is forced, no selected success is removed, and this is not a speed test.
"""
from pathlib import Path
import sys,os,json,argparse,copy,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
from backend.world import World
from backend.content import DAY
from inference.nanojev import NanoJev

ap=argparse.ArgumentParser();ap.add_argument('--device',default='cpu');ap.add_argument('--out',default='docs/evaluations/real-life-integration-0.6');ap.add_argument('--adapter');args=ap.parse_args()
out=(ROOT/args.out).resolve()
if not out.is_relative_to(ROOT) or out.exists():raise ValueError('Use a new output directory inside JEV-NPC')
out.mkdir(parents=True)
def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
adapter=Path(args.adapter or ROOT/'models/nanojev').resolve()
identity={'backend_sha256':{p.name:digest(p) for p in sorted((ROOT/'backend').glob('*.py'))},
          'adapter_sha256':{name:digest(adapter/name) for name in ['town-head.safetensors','town-lora.safetensors']},
          'script_sha256':digest(Path(__file__))}
(out/'identity.json').write_text(json.dumps(identity,indent=2),encoding='utf-8')
model=NanoJev('models/nanojev',device=args.device,adapter_path=args.adapter);model.load()
class RealBroker:
    failed=False
    def __init__(self):self.pending=[];self.rows=[]
    def available(self):return True
    def submit(self,r):
        options=[{'id':o['id'],'text':o['text']} for o in r['options']]
        assert len(options)>=2
        answer=model.choose(r['state'],options,r['question'])
        self.rows.append({'actor':r['actor'],'kind':r['kind'],'state':r['state'],'question':r['question'],'candidates':options,
                          'memory_ids':r.get('memories',[]),'decision_class':r.get('decision_class'),'result':answer})
        self.pending.append({'id':r['id'],'result':answer});return True
    def poll(self):return self.pending.pop(0) if self.pending else None

reports=[]
for seed in [2301,7142,9027]:
 for scenario in ['family-rested','family-tired','migration','school','care','social-help','social-invite','relevant-memory']:
    broker=RealBroker();w=World(seed=seed,broker=broker);p=w.people['n1'];w.time=12*60
    for who in w.active():w.cancel_action(who);who['needs']={k:90. for k in who['needs']}
    setup='Standard seed; all residents start with high needs, actions cleared, clock at noon.'
    if scenario.startswith('family'):
        w.time=20*60;q=w.people['n2'];p.update(x=0,z=12);q.update(x=.8,z=12)
        p['next_family']=0;q['next_family']=0
        w.relation(p['id'],q['id'],30)
        if scenario=='family-tired':
            for who in [p,q]:who['needs']['energy']=15;who['needs']['hunger']=20
        assert w.can_family(p,q)[0]
        setup+=' Partner pair placed together on public land after work, relationship increased and initial family cooldown elapsed by fixture setup. Tired variant has energy 15/hunger 20; rested variant 90.'
    elif scenario=='migration':
        p=w.spawn_visitor();w.cancel_action(p);p.update(x=0,z=12,last_visit=w.time-180)
        p['needs']={k:90. for k in p['needs']};assert w.migration_available(p)
        setup+=' Actual visitor creation, available home, legal savings, visit began three game hours earlier.'
    elif scenario=='school':
        p=w.people['n4'];p.update(x=0,z=12)
        setup+=' Initial teenager placed on public land at school hours.'
    elif scenario=='care':
        q=w.people['n2'];assert w.start_pregnancy(p,q)
        w.time=q['pregnancy']['due'];w.deliver_birth(q)
        child=w.people[p['children'][0]];child['needs']['hunger']=10;child['needs']['hygiene']=10
        p.update(x=child['x']+.8,z=child['z'])
        setup+=' A prior consented pregnancy is prepared through production reserve/birth transactions; this fixture birth is not a model decision.'
    else:
        w.time=20*60;q=w.people['n2'];p.update(x=0,z=12);q.update(x=.8,z=12)
        p['next_family']=w.time+DAY;p['traits'].update(kind=95,outgoing=95)
        if scenario=='social-help':
            q['needs']['energy']=30
            setup+=' Rested, kind adult beside their familiar partner; the partner is tired. The real candidate set and model choice remain unrestricted.'
        elif scenario=='social-invite':
            setup+=' Outgoing adult beside a familiar rested partner after work. This checks that autonomous invitations reach real model dispatch; invitation is not forced.'
        else:
            memory=w.event('social',[p['id'],q['id']],'这位邻居曾在搬家时主动帮忙。','This neighbor helped me carry boxes when I moved and respected my boundaries.')
            for i in range(6):w.event('growth',[p['id']],f'独自学习记录 {i}','I privately practiced knowledge and craft without any neighbor present.')
            setup+=' A permitted experience with the current partner followed by six unrelated self-only learning records; the related event must survive the five-memory budget.'
    # Submit through the same agenda, relevance filtering and accounting used
    # in play. Isolate the prepared actor by deferring others' ordinary requests.
    for who in w.active():who['next_decision']=w.time+DAY
    p['next_decision']=w.time
    w.dispatch_decisions()
    assert broker.rows and broker.rows[0]['actor']==p['id'],'Prepared fixture did not dispatch a real model decision'
    if scenario=='relevant-memory':assert memory['id'] in broker.rows[0]['memory_ids']
    w.collect_decisions()
    first=broker.rows[0]['result']['id']
    # Only execute the chosen action/response; other NPCs do not get scripted decisions.
    for _ in range(240):
        w.step(1,force=True,allow_decisions=False)
        if not p['action'] and not broker.pending and not w.pending:break
    row={'seed':seed,'scenario':scenario,'fixture':setup,'first_choice':first,'requests':broker.rows,'stats':w.stats,
         'pregnancy_committed':bool(w.people['n2']['pregnancy']) if scenario.startswith('family') else None,
         'actor_presence':p['presence'],'actor_education':copy.deepcopy(p['education']),
         'events':w.events[-15:],'trace':w.traces[-20:]}
    if row['pregnancy_committed']:
        # Advance the production clock to the promised birth. This is an
        # accelerated transition check, explicitly not a real-time speed claim.
        mother=w.people['n2'];due=mother['pregnancy']['due'];before=w.town['births']
        w.step(due-w.time+1,force=True,allow_decisions=False)
        w.assert_invariants()
        row['resulting_birth']={'count':w.town['births']-before,'children':[w.people[pid] for pid in p['children']],
                                'clock_advance':'Production World.step accelerated to the already committed due time; no birth fields overwritten'}
    reports.append(row)
    (out/'results.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'seed':seed,'scenario':scenario,'choices':[r['result']['id'] for r in broker.rows],'pregnancy':row['pregnancy_committed']}),flush=True)
summary={'model':model.status(),'scenarios':len(reports),'all_choices_retained':True,'source':'Real local NanoJev, synchronous test broker, production World execution, no renderer/speed claim',
         'classification':'Prepared production integration, not independent unseen model acceptance','identity':identity,
         'double_model_family_plans':sum(r['scenario'].startswith('family') and r['first_choice']=='family' and r['pregnancy_committed'] for r in reports),
         'model_declines':sum(q['kind']=='social' and q['result']['id']=='decline' for r in reports for q in r['requests']),
         'migration_choices':[r['first_choice'] for r in reports if r['scenario']=='migration'],
         'school_choices':[r['first_choice'] for r in reports if r['scenario']=='school'],
         'care_choices':[r['first_choice'] for r in reports if r['scenario']=='care']}
summary['social_choices']=[{'seed':r['seed'],'scenario':r['scenario'],'choice':r['first_choice']} for r in reports if r['scenario'].startswith('social-') or r['scenario']=='relevant-memory']
(out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
