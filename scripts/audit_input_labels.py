"""Development-only ablation of incidental candidate labels, with fixed semantics."""
from pathlib import Path
import sys,json,types
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from inference.nanojev import NanoJev
from evaluation.dev_cases import CASES

rows=[]
for version in ['v3','v4']:
 folder=ROOT/f'docs/evaluations/lora-adaptation-{version}'
 m=NanoJev(ROOT/'models/nanojev',device='cuda',adapter_path=folder);m.load()
 original=m.tokenize
 for mode in ['external','neutral-label','text-only']:
  def tokenize(self,state,question,candidates):
   prefix,suffix=original(state,question,candidates)
   if mode!='external':
    suffix=[self.tokenizer.encode('Candidate:\n'+('Option: ' if mode=='neutral-label' else '')+c['text']+'\nDecision:',add_special_tokens=False).ids+[self.eos_id] for c in candidates]
   return prefix,suffix
  m.tokenize=types.MethodType(tokenize,m);out=[]
  for c in CASES:
   r=m.choose(c['state'],c['candidates'],c['question']);out.append({'case':c['id'],'category':c['category'],'accepted':r['id'] in c['acceptable'],'probabilities':dict(zip(r['candidate_ids'],r['probabilities']))})
  paired=[]
  for pair in sorted({c['pair'] for c in CASES if 'pair' in c}):
   vals={c['variant']:next(r for r in out if r['case']==c['id'])['probabilities'][c['target']] for c in CASES if c.get('pair')==pair}
   paired.append({'id':pair,'delta':vals['high']-vals['low']})
  result={'version':version,'mode':mode,'accepted':sum(r['accepted'] for r in out),'categories':{cat:sum(r['accepted'] for r in out if r['category']==cat) for cat in {c['category'] for c in CASES}},'directions':sum(p['delta']>=.05 for p in paired),'pairs':paired,'rows':out}
  rows.append(result);print(json.dumps({k:v for k,v in result.items() if k not in ('rows','pairs')}),flush=True)
 del m
(ROOT/'docs/evaluations/candidate-label-ablation.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
