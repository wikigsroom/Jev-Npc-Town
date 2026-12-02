"""Freeze the declared test inputs before running the local checkpoint."""
from pathlib import Path
import sys,os,json,hashlib,random,argparse,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
from evaluation.heldout_v1 import CASES
from inference.nanojev import NanoJev
ap=argparse.ArgumentParser();ap.add_argument('--device',default='cpu');ap.add_argument('--freeze-only',action='store_true')
ap.add_argument('--adapter');ap.add_argument('--out',default='docs/evaluations/heldout-v1b');ap.add_argument('--classification',default='corrected fixture, same previously tested stories');args=ap.parse_args()
# Fixture correction: a paired comparison must preserve candidate IDs and order.
# The first report is retained; v1b is the SAME stories/model, not new evidence.
for pair in {c['pair'] for c in CASES if 'pair' in c}:
    low=next(c for c in CASES if c.get('pair')==pair and c['variant']=='low')
    high=next(c for c in CASES if c.get('pair')==pair and c['variant']=='high')
    target_text=next(c['text'] for c in high['candidates'] if c['id']==high['target'])
    accepted_text={c['text'] for c in high['candidates'] if c['id'] in high['acceptable']}
    high['candidates']=[dict(c) for c in low['candidates']]
    high['target']=next(c['id'] for c in high['candidates'] if c['text']==target_text)
    high['acceptable']=[c['id'] for c in high['candidates'] if c['text'] in accepted_text]
OUT=ROOT/args.out;OUT.mkdir(parents=True,exist_ok=True)
blob=json.dumps(CASES,ensure_ascii=False,indent=2);case_hash=hashlib.sha256(blob.encode()).hexdigest();file=OUT/'cases.json'
if file.exists() and file.read_text(encoding='utf-8')!=blob:raise RuntimeError('Frozen test stories changed; use a new, genuinely unseen test set')
file.write_text(blob,encoding='utf-8')
print(json.dumps({'phase':'frozen','count':len(CASES),'sha256':case_hash}),flush=True)
if args.freeze_only:sys.exit(0)
def baseline(case):
    state=case['state'].lower()
    for clues,verbs in [(('hungry','hunger','skipped lunch','not eaten'),('eat','meal','food','lunch','breakfast')),
                        (('tired','exhausted','barely slept','sleepy'),('sleep','rest','nap')),
                        (('toilet','bathroom'),('toilet','bathroom')), (('dirty','covered in clay','shower'),('wash','shower','change'))]:
        if any(c in state for c in clues):
            for option in case['candidates']:
                if any(v in option['text'].lower() for v in verbs):return option['id']
    return case['candidates'][0]['id']
model=NanoJev('models/nanojev',device=args.device,adapter_path=args.adapter);model.load();rows=[]
for i,c in enumerate(CASES):
    permutations=[list(c['candidates']),list(reversed(c['candidates'])),random.Random(811+i).sample(c['candidates'],len(c['candidates']))]
    outcomes=[]
    for options in permutations:
        try:outcomes.append(model.choose(c['state'],options,c['question']))
        except Exception as exc:outcomes.append({'error':str(exc),'id':None,'seconds':None})
    row={'id':c['id'],'category':c['category'],'accepted':outcomes[0]['id'] in c['acceptable'],
         'stable':len({o['id'] for o in outcomes})==1 and not any('error' in o for o in outcomes),'outcomes':outcomes,
         'rule_baseline':baseline(c) in c['acceptable'],'uniform_baseline':len(c['acceptable'])/len(c['candidates'])}
    rows.append(row)
    if i%15==0:print(json.dumps({'phase':'test','done':i+1,'accepted':sum(r['accepted'] for r in rows)}),flush=True)
    (OUT/'results.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
categories={c['category'] for c in CASES}
summary={'case_hash':case_hash,'model':model.status(),'adapter_path':args.adapter,'classification':args.classification,'categories':{},'pairs':[]}
for category in sorted(categories):
    subset=[r for r in rows if r['category']==category]
    summary['categories'][category]={'accepted':sum(r['accepted'] for r in subset),'count':len(subset),'stable':sum(r['stable'] for r in subset),
          'rule_baseline_accepted':sum(r['rule_baseline'] for r in subset),'uniform_expected_accepted':sum(r['uniform_baseline'] for r in subset)}
for pair in sorted({c['pair'] for c in CASES if 'pair' in c}):
    values={}
    for c in [c for c in CASES if c.get('pair')==pair]:
        r=next(r['outcomes'][0] for r in rows if r['id']==c['id'])
        values[c['variant']]=r['probabilities'][r['candidate_ids'].index(c['target'])]
    delta=values['high']-values['low']
    summary['pairs'].append({'id':pair,**values,'delta':delta,'passed':delta>=.05})
g0=[r for r in rows if not r['category'].startswith('life_')];life=[r for r in rows if r['category'].startswith('life_')]
summary['gates']={'g0_total':sum(r['accepted'] for r in g0)>=90,'daily':summary['categories']['daily']['accepted']>=26,
 'social':summary['categories']['social']['accepted']>=21,'personality':sum(p['passed'] for p in summary['pairs'] if 'trait' in p['id'])>=10,
 'memory':sum(p['passed'] for p in summary['pairs'] if 'memory' in p['id'])>=10,'g0_order':sum(r['stable'] for r in g0)>=102,
 'life_total':sum(r['accepted'] for r in life)>=45,'life_categories':all(v['accepted']>=10 for k,v in summary['categories'].items() if k.startswith('life_')),
 'life_order':sum(r['stable'] for r in life)>=51}
summary['passed']=all(summary['gates'].values())
(OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
