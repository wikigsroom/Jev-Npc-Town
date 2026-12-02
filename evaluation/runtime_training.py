"""Explicit game-design supervision using production observations and candidates.

These synthetic fixtures teach the real model the game's action vocabulary.
They are training/development data, not evidence of human-like reasoning.
"""
import random
from backend.world import World
from backend.content import DAY,JOBS


def runtime_cases(start_seed=31000,variants=18):
    cases=[]
    kinds=['eat','sleep','toilet','shower','chat','relax','read','exercise','study','work','buy','cook','promote','family','care','settle','partner','cohabit']
    for i,desired in enumerate(kinds):
      for variant in range(variants):
        rng=random.Random(start_seed+i*100+variant);w=World(seed=start_seed+i*100+variant)
        p=w.people['n1'];q=w.people['n2'];w.time=(10 if desired in ('study','work','buy','promote') else 20)*60
        for who in w.active():
            w.cancel_action(who);who['needs']={k:float(rng.randint(72,98)) for k in who['needs']};who['next_family']=0
        p.update(x=0,z=12);q.update(x=.8,z=12)
        need={'eat':'hunger','sleep':'energy','toilet':'bladder','shower':'hygiene','chat':'social','relax':'fun'}.get(desired)
        if need:p['needs'][need]=rng.randint(10,23)
        if desired in ('read','exercise'):
            p=w.people['n7'];p['needs']['fun']=rng.randint(28,43);p['interest_focus']='knowledge' if desired=='read' else 'fitness'
            p['traits']['diligent']=85 if desired=='read' else 38
        if desired=='study':p=w.people['n4'];p['traits']['diligent']=rng.randint(74,96)
        if desired=='work':p=w.people['n3'];p['traits']['diligent']=rng.randint(70,95)
        if desired=='buy':w.households[p['household']]['food']=0;w.households[p['household']]['meals']=0;p['needs']['hunger']=35
        if desired=='cook':w.households[p['household']]['meals']=0;p['interest_focus']='cooking'
        if desired=='promote':
            p['career']['hours']=25;p['skills'][JOBS[p['career']['job']]['skill']]=200
        if desired=='family':
            p['traits']['kind']=rng.randint(78,96);p['traits']['frugal']=rng.randint(15,39)
            w.relation(p['id'],q['id'],30);p['selected_goal']='vocation'
        if desired=='care':
            assert w.start_pregnancy(p,q);w.time=q['pregnancy']['due'];w.deliver_birth(q)
            child=w.people[p['children'][0]];child['needs']['hunger']=rng.randint(5,18);child['needs']['hygiene']=rng.randint(10,22)
            p.update(x=child['x']+.8,z=child['z'])
        if desired=='settle':
            p=w.spawn_visitor();w.cancel_action(p);p.update(x=0,z=12,last_visit=w.time-180)
            p['needs']={k:float(rng.randint(72,98)) for k in p['needs']};p['traits']['brave']=85
        if desired in ('partner','cohabit'):
            p,q=w.people['n3'],w.people['n5'];p.update(x=0,z=12);q.update(x=.8,z=12);w.relation(p['id'],q['id'],65)
            if desired=='cohabit':p['partner']=q['id'];q['partner']=p['id'];assert w.housing_offer(p,q)
        state,_=w.observed_context(p);options=w.feasible_options(p)
        assert desired in [o['id'] for o in options],(desired,options)
        cases.append({'id':f'runtime-{start_seed}-{desired}-{variant}','category':desired,'state':state,
                      'candidates':[{'id':o['id'],'text':o['text']} for o in options],
                      'question':'Choose the next feasible action that fits this character and their current needs and commitments.',
                      'acceptable':[desired],'source':'Synthetic task supervision from explicitly prepared production-world fixture'})
    class Capture:
        def available(self):return True
        def submit(self,r):self.request=r;return True
    for action in ['chat','family','partner','cohabit']:
      for variant in range(variants):
        b=Capture();w=World(seed=start_seed+9000+variant,broker=b);w.time=20*60
        p,q=(w.people['n3'],w.people['n5']) if action in ('partner','cohabit') else (w.people['n1'],w.people['n2'])
        w.relation(p['id'],q['id'],65)
        if action=='cohabit':p['partner']=q['id'];q['partner']=p['id']
        decline=variant%2==1
        for who in [p,q]:
            w.cancel_action(who);who['needs']={k:90. for k in who['needs']}
        if decline:q['needs'].update(energy=12.,hunger=15.)
        p.update(x=0,z=12);q.update(x=.8,z=12)
        assert w.start_action(p,action,q['id'])['ok']
        w.begin_social(p,p['action']);r=b.request
        cases.append({'id':f'runtime-{start_seed}-consent-{action}-{variant}','category':'decline' if decline else 'accept',
                      'state':r['state'],'candidates':[{'id':o['id'],'text':o['text']} for o in r['options']],
                      'question':r['question'],'acceptable':['decline' if decline else 'accept'],
                      'source':'Production social response context; design preference for rested acceptance or tired deferral'})
    return cases
