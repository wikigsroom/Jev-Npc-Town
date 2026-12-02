from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from inference.nanojev import NanoJev
m=NanoJev(ROOT/'models/nanojev',device='cuda',adapter_path=ROOT/'docs/evaluations/lora-adaptation-v5');m.load()
cases=json.loads((ROOT/'docs/evaluations/real-life-integration-v3/results.json').read_text(encoding='utf-8'));rows=[]
for c in cases:
 if not c['scenario'].startswith('family'):continue
 q=c['requests'][0];family=next(o for o in q['candidates'] if o['id']=='family')
 options=[family,{'id':'wait','text':'Postpone the family discussion and continue ordinary daily life. Reconsider on a later day.'}]
 question='Should you discuss having a child with your current partner today, or postpone that long-term decision? Either choice is allowed.'
 result=m.choose(q['state'],options,question)
 row={'seed':c['seed'],'scenario':c['scenario'],'state':q['state'],'candidates':options,'question':question,'result':result};rows.append(row)
 print(json.dumps({'seed':c['seed'],'scenario':c['scenario'],'choice':result['id'],'probabilities':result['probabilities']}),flush=True)
(ROOT/'docs/evaluations/family-branch-probe.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
