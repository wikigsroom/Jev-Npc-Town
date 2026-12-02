"""Verify merged release-format weights against the selected training checkpoint.

These are development cases, used only for numerical export fidelity. This
does not grant an independent model-quality or desktop-performance pass.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from evaluation.dev_cases import CASES

parser=argparse.ArgumentParser()
parser.add_argument('--adapter',required=True)
parser.add_argument('--out',required=True)
parser.add_argument('--device',choices=['cpu','cuda'],default='cuda')
parser.add_argument('--reference',help='Explicit development distribution file for a calibrated adapter')
args=parser.parse_args()
adapter=(ROOT/args.adapter).resolve();out=(ROOT/args.out).resolve()
if not adapter.is_relative_to(ROOT) or not out.is_relative_to(ROOT) or out.exists():
    raise ValueError('Use project-local inputs and a new output directory')
selected_epoch=None
if args.reference:
    reference_path=(ROOT/args.reference).resolve()
    if not reference_path.is_relative_to(ROOT):raise ValueError('Reference must remain in the project')
else:
    training=json.loads((adapter/'training-report.json').read_text(encoding='utf-8'))
    if len(training['history'])!=training['epochs'] or not training.get('selected_epoch'):
        raise ValueError('Wait for the complete training report and a selected checkpoint')
    selected_epoch=training['selected_epoch']
    reference_path=adapter/f'development-epoch-{selected_epoch}.json'
reference={r['id']:r for r in json.loads(reference_path.read_text(encoding='utf-8'))['rows'] if r.get('group','general')=='general'}
if set(reference)!={c['id'] for c in CASES}:raise ValueError('Development identity mismatch')
out.mkdir(parents=True)


def digest(path):
    with path.open('rb') as file:return hashlib.file_digest(file,'sha256').hexdigest()


identity={'classification':'Selected-checkpoint export fidelity on development only',
          'selected_epoch':selected_epoch,'reference':str(reference_path.relative_to(ROOT)),'device':args.device,
          'script_sha256':digest(Path(__file__)),
          'reference_sha256':digest(reference_path),'development_source_sha256':digest(ROOT/'evaluation/dev_cases.py'),
          'weights_sha256':{name:digest(adapter/name) for name in ['town-head.safetensors','town-lora.safetensors']},
          'absolute_probability_tolerance':0.0002}
(out/'protocol.json').write_text(json.dumps(identity,indent=2),encoding='utf-8')
from inference.nanojev import NanoJev
if args.device=='cuda':
    import torch
    torch.cuda.set_per_process_memory_fraction(.55)
model=NanoJev(ROOT/'models/nanojev',adapter_path=adapter,device=args.device)
model.load();rows=[]
for case in CASES:
    result=model.choose(case['state'],case['candidates'],case['question'])
    expected=reference[case['id']]
    actual=dict(zip(result['candidate_ids'],result['probabilities']))
    if set(actual)!=set(expected['probabilities']):raise ValueError('Candidate identity mismatch')
    error=max(abs(actual[key]-expected['probabilities'][key]) for key in actual)
    rows.append({'id':case['id'],'expected_choice':expected['choice'],'result':result,
                 'max_probability_error':error,'choice_matches':result['id']==expected['choice']})
    if len(rows)%15==0:print(json.dumps({'checked':len(rows),'total':len(CASES)}),flush=True)
summary={**identity,'cases':len(rows),'max_probability_error':max(r['max_probability_error'] for r in rows),
         'matching_choices':sum(r['choice_matches'] for r in rows),'model':model.status()}
summary['passed']=summary['max_probability_error']<=identity['absolute_probability_tolerance'] and summary['matching_choices']==len(rows)
(out/'results.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
(out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary),flush=True)
raise SystemExit(0 if summary['passed'] else 1)
