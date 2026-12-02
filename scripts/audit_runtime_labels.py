from pathlib import Path
import sys,json,types
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from inference.nanojev import NanoJev
cases=json.loads((ROOT/'docs/evaluations/real-life-integration-v2/results.json').read_text(encoding='utf-8'))
m=NanoJev(ROOT/'models/nanojev',device='cuda');m.load();original=m.tokenize;rows=[]
for mode in ['external','opaque','neutral','text-only']:
 def tokenize(self,state,question,candidates):
    prefix,suffix=original(state,question,candidates)
    if mode!='external':
        suffix=[self.tokenizer.encode('Candidate:\n'+(f'{i+1}: ' if mode=='opaque' else 'Option: ' if mode=='neutral' else '')+c['text']+'\nDecision:',add_special_tokens=False).ids+[self.eos_id] for i,c in enumerate(candidates)]
    return prefix,suffix
 m.tokenize=types.MethodType(tokenize,m)
 results=[]
 for case in cases:
    q=case['requests'][0];r=m.choose(q['state'],q['candidates'],q['question'])
    results.append({'scenario':case['scenario'],'seed':case['seed'],'choice':r['id'],'result':r})
 row={'mode':mode,'rows':results};rows.append(row)
 print(json.dumps({'mode':mode,'choices':[r['choice'] for r in results]}),flush=True)
(ROOT/'docs/evaluations/runtime-label-ablation.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
