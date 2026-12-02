from pathlib import Path
import sys
import json
import hashlib
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inference.nanojev import NanoJev
from evaluation.dev_cases import CASES

out=Path('docs/evaluations');out.mkdir(parents=True,exist_ok=True)
frozen=json.dumps(CASES,ensure_ascii=False,indent=2)
(out/'development-cases-v1.json').write_text(frozen,encoding='utf-8')
model=NanoJev('models/nanojev');model.load()
rows=[]
for case in CASES:
    try:
        result=model.choose(case['state'],case['candidates'],case['question'])
        row={'case':case['id'],'category':case['category'],'acceptable':case['acceptable'],'result':result,
             'accepted':result['id'] in case['acceptable'], 'uniform_baseline':len(case['acceptable'])/len(case['candidates'])}
    except Exception as exc:row={'case':case['id'],'category':case['category'],'error':str(exc),'accepted':False}
    rows.append(row)
    print(json.dumps({'case':case['id'],'choice':row.get('result',{}).get('id'),'accepted':row['accepted']},ensure_ascii=False),flush=True)
    (out/'development-results-v1.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
categories={c['category'] for c in CASES}
summary={'case_hash':hashlib.sha256(frozen.encode()).hexdigest(),'split':'development only','categories':{c:{'accepted':sum(r['accepted'] for r in rows if r['category']==c),'count':sum(r['category']==c for r in rows)} for c in categories},'pairs':[]}
for pair in sorted({c['pair'] for c in CASES if 'pair' in c}):
    cases=[c for c in CASES if c.get('pair')==pair];values=[]
    for case in cases:
        result=next(r['result'] for r in rows if r['case']==case['id'])
        values.append(result['probabilities'][result['candidate_ids'].index(case['target'])])
    summary['pairs'].append({'pair':pair,'low':values[0],'high':values[1],'delta':values[1]-values[0],'direction_pass':values[1]-values[0]>=.05})
(out/'development-summary-v1.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False),flush=True)
