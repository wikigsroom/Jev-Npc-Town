"""244-day deterministic RULE replay. This never loads or impersonates NanoJev."""
from pathlib import Path
import sys,os,json,time,random,argparse,hashlib,faulthandler
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
from backend.world import World
from backend.content import DAY,ACTIONS
from backend.navigation import distance

ap=argparse.ArgumentParser();ap.add_argument('--seeds',default='2301,7142,9027');ap.add_argument('--out',default='docs/evaluations/long-life-v4');args=ap.parse_args()
OUT=ROOT/args.out;OUT.mkdir(parents=True,exist_ok=True)
sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'backend').glob('*.py'))}
(OUT/'source-hashes.json').write_text(json.dumps(sources,indent=2),encoding='utf-8')
stacklog=(OUT/'slow-step-stacks.txt').open('w',encoding='utf-8')

class RecordedWorld(World):
    """An explicitly scripted policy exercises the production transition code."""
    def begin_social(self,p,a):
        q=self.people.get(a['target'])
        if not q or q['id']=='player' or not self.legal_action(p,a['kind'],q['id'])[0]:self.cancel_action(p);return
        if distance([p['x'],p['z']],[q['x'],q['z']])>2.5:self.cancel_action(p);return
        if q.get('social_lock'):self.cancel_action(p);return
        self.cancel_action(q);q['social_lock']=a['id'];a['phase']='active';a['duration']=max(4,a['duration']);a['consent_source']='recorded-test-choice'
        self.replay_choices.append({'time':self.time,'actor':q['id'],'kind':'consent','choice':'accept','initiator':p['id'],'action':a['kind']})
    def dispatch_decisions(self):
        for p in self.active():
            if p['id']=='player' or p['stage']=='infant' or p['action'] or p.get('exit_ready') or p.get('social_lock') or self.time<p['next_decision']:continue
            kind=None;target=None;h=self.households.get(p['household'],{});hour=self.time%DAY/60
            if h.get('exit_plan'):continue
            if p['presence']=='visitor' and self.migration_available(p):
                self.settle_visitor(p);continue
            if p['presence']=='visitor' and p.get('exit_at',self.time+1)<=self.time:continue
            for n,k in [('hunger','eat'),('bladder','toilet'),('energy','sleep'),('hygiene','shower')]:
                if p['needs'][n]<35 and self.legal_action(p,k,self.find_target(p,k))[0]:kind=k;break
            if not kind and h and h['food']<12 and p['stage'] in ('adult','elder'):kind='buy'
            if not kind and p['stage'] in ('adult','elder'):
                child=self.find_target(p,'care')
                if child and min(self.people[child]['needs'].values())<50:kind='care';target=child
            if not kind and p['stage'] in ('child','teen') and 9<=hour<15:kind='study'
            if not kind and self.promotion_ready(p):kind='promote'
            if not kind and int(self.time//DAY)%12==0 and self.can_move_out(p):
                self.prepare_exit(p,'move_out')
                self.replay_choices.append({'time':self.time,'actor':p['id'],'kind':'migration','choice':'move_out'})
                continue
            if not kind and p['partner']:
                q=self.people[p['partner']]
                if self.housing_offer(p,q):kind='cohabit';target=q['id']
                elif self.can_family(p,q)[0]:kind='family';target=q['id']
                elif q['alive'] and p['relations'].get(q['id'],0)<60 and self.legal_action(p,'chat',q['id'])[0]:kind='chat';target=q['id']
            if not kind and p['stage']=='adult' and not p['partner']:
                others=[q for q in self.residents() if q['id']!=p['id'] and q['stage']=='adult' and not q['partner'] and q['sex']!=p['sex'] and q['id'] not in self.relatives(p) and not(set(q['parents'])&set(p['parents'])) and self.legal_action(p,'chat',q['id'])[0]]
                if others:
                    q=max(others,key=lambda q:p['relations'].get(q['id'],0));kind='partner' if self.can_partner(p,q) else 'chat';target=q['id']
            if not kind and p['stage']=='adult' and self.legal_action(p,'work',self.find_target(p,'work'))[0]:kind='work'
            if not kind and p['stage']=='elder':kind='mentor'
            if not kind:kind='read' if p['needs']['fun']<80 else 'rest'
            if target is None:target=self.find_target(p,kind)
            result=self.start_action(p,kind,target,source='recorded-test-choice')
            if result['ok']:
                self.replay_choices.append({'time':self.time,'actor':p['id'],'kind':'action','choice':kind,'target':target})
            else:p['next_decision']=self.time+10

for seed in [int(v) for v in args.seeds.split(',')]:
    w=RecordedWorld(seed=seed);w.replay_choices=[];started=time.perf_counter();daily=[]
    for day in range(244):
        faulthandler.dump_traceback_later(60,file=stacklog)
        try:w.step(DAY,force=True)
        except Exception:
            (OUT/f'failed-world-{seed}.json').write_text(json.dumps(w.export(),ensure_ascii=False),encoding='utf-8')
            raise
        finally:faulthandler.cancel_dump_traceback_later()
        w.assert_invariants()
        expected=8+w.town['births']+w.town['immigrations']-w.town.get('resident_deaths',0)-w.town['emigrations']
        assert len(w.residents())==expected,(len(w.residents()),expected)
        row={'day':day+1,'residents':len(w.residents()),'visitors':sum(p['presence']=='visitor' for p in w.active()),
             'births':w.town['births'],'outside_births':w.town.get('outside_births',0),'deaths':w.town['deaths'],'immigrations':w.town['immigrations'],'emigrations':w.town['emigrations'],
             'historical_people':len(w.people),'ledger':len(w.ledger),'stages':{s:sum(p['stage']==s for p in w.residents()) for s in ['infant','toddler','child','teen','adult','elder']}}
        daily.append(row)
        if day%10==0:
            print(json.dumps({'seed':seed,'day':day+1,'seconds':round(time.perf_counter()-started,1),**row}),flush=True)
            (OUT/f'progress-{seed}.json').write_text(json.dumps(daily,indent=2),encoding='utf-8')
            (OUT/f'checkpoint-{seed}.json').write_text(json.dumps(w.export(),ensure_ascii=False),encoding='utf-8')
    second_gen=[p['id'] for p in w.people.values() if any(w.people[g]['parents'] and w.people[g]['birth_time']>=w.start_time for g in p['parents'])]
    report={'seed':seed,'days':244,'seconds':time.perf_counter()-started,'source':'Deterministic recorded test choices, NO MODEL',
            'daily':daily,'second_generation':second_gen,'max_career_level':max(p['career']['level'] for p in w.people.values()),
            'stages_reached':sorted({m['key'][6:] for p in w.people.values() for m in p['milestones'] if m['key'].startswith('stage:')}),
            'invariants_passed':True,'player_age':w.people['player']['age'],'model_requests':w.stats['eligible'],
            'outside_births':w.town.get('outside_births',0),
            'complete_life_gate':bool(second_gen) and w.town['emigrations']>0 and max(p['career']['level'] for p in w.people.values())>=3}
    (OUT/f'report-{seed}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (OUT/f'choices-{seed}.json').write_text(json.dumps(w.replay_choices,ensure_ascii=False),encoding='utf-8')
    (OUT/f'world-{seed}.json').write_text(json.dumps(w.export(),ensure_ascii=False),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='daily'}),flush=True)
