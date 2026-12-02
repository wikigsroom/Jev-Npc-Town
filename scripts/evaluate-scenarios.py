"""Evaluate immutable local cases; permutations are robustness checks, not new cases."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
parser=argparse.ArgumentParser()
parser.add_argument('--cases',required=True)
parser.add_argument('--out',required=True)
parser.add_argument('--adapter',default='models/nanojev')
parser.add_argument('--device',choices=['cpu','cuda'],default='cpu')
parser.add_argument('--classification',default='Additional authored scenarios; story independence has not been certified')
args=parser.parse_args()
case_path=(ROOT/args.cases).resolve()
out=(ROOT/args.out).resolve()
adapter=(ROOT/args.adapter).resolve()
if not all(p.is_relative_to(ROOT) for p in [case_path,out,adapter]) or (out/'results.json').exists():
    raise ValueError('Use project-local inputs and a fresh result directory')
data=case_path.read_bytes()
cases=json.loads(data)
case_hash=hashlib.sha256(data).hexdigest()
manifest_path=case_path.with_name('manifest.json')
if manifest_path.exists() and json.loads(manifest_path.read_text())['sha256']!=case_hash:
    raise ValueError('Frozen case identity mismatch')
weights={name:hashlib.sha256((adapter/name).read_bytes()).hexdigest()
         for name in ['town-head.safetensors','town-lora.safetensors']}
out.mkdir(parents=True,exist_ok=True)


def write(name,value):
    temporary=out/(name+'.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    temporary.replace(out/name)


def rule_baseline(case):
    # Fixed lexical urgency heuristic, independent of case labels and ML output.
    text=case['state'].lower()
    for clues,verbs in [(('hungry','skipped breakfast'),('eat','food','meal','snack')),
                        (('exhausted','tired','fatigue'),('rest','sleep','recover')),
                        (('urgently need the toilet','need the toilet'),('toilet','restroom')),
                        (('dirty','dusty'),('wash','shower'))]:
        if any(clue in text for clue in clues):
            choice=next((o for o in case['candidates'] if any(verb in o['text'].lower() for verb in verbs)),None)
            if choice:return choice['id']
    return case['candidates'][0]['id']


write('protocol.json',{'case_path':str(case_path.relative_to(ROOT)),'case_sha256':case_hash,
                      'adapter':str(adapter.relative_to(ROOT)),'weights_sha256':weights,
                      'classification':args.classification,'device':args.device,
                      'original_cases':len(cases),'orders':['original','reverse','fixed-shuffle'],
                      'rule_baseline':'fixed lexical urgency, otherwise original first option',
                      'scope':'Quality only; GPU timings do not prove desktop CPU performance'})
from inference.nanojev import NanoJev
if args.device=='cuda':
    import torch
    torch.cuda.set_per_process_memory_fraction(.55)
model=NanoJev(ROOT/'models/nanojev',adapter_path=adapter,device=args.device)
model.load()
rows=[]
started=time.monotonic()
for index,case in enumerate(cases):
    outcomes=[]
    shuffled=[dict(o) for o in case['candidates']]
    random.Random('jev-case-order:'+case['id']).shuffle(shuffled)
    for order,options in [('original',case['candidates']),('reverse',list(reversed(case['candidates']))),('fixed-shuffle',shuffled)]:
        try:
            result=model.choose(case['state'],options,case['question'])
            outcomes.append({'order':order,**result})
        except Exception as exc:
            outcomes.append({'order':order,'error':str(exc)})
    baseline=rule_baseline(case)
    rows.append({'id':case['id'],'category':case['category'],'accepted':outcomes[0].get('id') in case['acceptable'],
                 'acceptable':case['acceptable'],'stable':all('error' not in r for r in outcomes)
                 and len({r.get('id') for r in outcomes})==1,'outcomes':outcomes,
                 'rule_choice':baseline,'rule_accepted':baseline in case['acceptable'],
                 'uniform_expected':len(case['acceptable'])/len(case['candidates'])})
    write('results.json',rows)
    if (index+1)%15==0:
        print(json.dumps({'evaluated':index+1,'total':len(cases),'seconds':round(time.monotonic()-started,1)}),flush=True)
categories={}
for category in sorted({c['category'] for c in cases}):
    subset=[r for r in rows if r['category']==category]
    categories[category]={'accepted':sum(r['accepted'] for r in subset),'count':len(subset),
                          'stable':sum(r['stable'] for r in subset),
                          'rule_baseline_accepted':sum(r['rule_accepted'] for r in subset),
                          'uniform_expected_accepted':sum(r['uniform_expected'] for r in subset)}
pairs=[]
for pair in sorted({c['pair'] for c in cases if 'pair' in c}):
    values={}
    for c in [c for c in cases if c.get('pair')==pair]:
        result=next(r for r in rows if r['id']==c['id'])['outcomes'][0]
        values[c['variant']]=None if 'error' in result else result['probabilities'][result['candidate_ids'].index(c['target'])]
    delta=values['high']-values['low'] if all(v is not None for v in values.values()) else None
    pairs.append({'id':pair,**values,'delta':delta,'passed':delta is not None and delta>=.05})
general=[r for r in rows if not r['category'].startswith('life_')]
life=[r for r in rows if r['category'].startswith('life_')]
expected={'daily':30,'social':30,'personality':30,'memory':30,
          'life_learning':15,'life_care':15,'life_family':15,'life_migration':15}
gates={'suite_shape':dict(Counter(c['category'] for c in cases))==expected,
       'output_contract':all('error' not in o for r in rows for o in r['outcomes']),
       'g0_total':sum(r['accepted'] for r in general)>=90,
       'daily':categories.get('daily',{}).get('accepted',0)>=26,
       'social':categories.get('social',{}).get('accepted',0)>=21,
       'personality':sum(p['passed'] for p in pairs if 'trait' in p['id'])>=10,
       'memory':sum(p['passed'] for p in pairs if 'memory' in p['id'])>=10,
       'g0_order':sum(r['stable'] for r in general)>=102,
       'life_total':sum(r['accepted'] for r in life)>=45,
       'life_categories':all(categories.get(c,{}).get('accepted',0)>=10 for c in expected if c.startswith('life_')),
       'life_order':sum(r['stable'] for r in life)>=51}
summary={'case_hash':case_hash,'classification':args.classification,'model':model.status(),
         'weights_sha256':weights,'categories':categories,'pairs':pairs,'gates':gates,
         'numeric_gates_passed':all(gates.values()),
         'independent_acceptance_claim':False,'seconds':time.monotonic()-started}
write('summary.json',summary)
print(json.dumps(summary),flush=True)
