"""Isolate candidate-label sensitivity without modifying shipping inference.

Development stories and already-recorded production requests only. No held-out
text or labels enter this diagnosis. The model's original tensors stay fixed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from evaluation.dev_cases import CASES

parser=argparse.ArgumentParser()
parser.add_argument('--adapter',required=True)
parser.add_argument('--out',required=True)
args=parser.parse_args()
adapter=(ROOT/args.adapter).resolve();out=(ROOT/args.out).resolve()
if not adapter.is_relative_to(ROOT) or not out.is_relative_to(ROOT) or out.exists():
    raise ValueError('Use project-local weights and a fresh output directory')
out.mkdir(parents=True)
production=ROOT/'docs/evaluations/real-life-integration-v5-current/results.json'
cases=[{**c,'group':'development'} for c in CASES]
for row in json.loads(production.read_text(encoding='utf-8')):
    request=row['requests'][0]
    expected={'care':['care'],'school':['study'],'migration':['settle']} # Fixed fixture obligations.
    cases.append({'id':f"runtime-{row['seed']}-{row['scenario']}",'group':'production','category':row['scenario'],
                  'state':request['state'],'question':request['question'],'candidates':request['candidates'],
                  'acceptable':expected.get(row['scenario'])})


def digest(path):
    with path.open('rb') as file:return hashlib.file_digest(file,'sha256').hexdigest()


def write(name,value):
    draft=out/(name+'.tmp');draft.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');draft.replace(out/name)


modes=['native','opaque','numeric','text-only','neutral-label']
write('protocol.json',{'classification':'Development and previously prepared production diagnostics; no independent acceptance claim',
                      'script_sha256':digest(Path(__file__)),'production_source_sha256':digest(production),
                      'development_source_sha256':digest(ROOT/'evaluation/dev_cases.py'),'modes':modes,
                      'weights_sha256':{n:digest(adapter/n) for n in ['town-head.safetensors','town-lora.safetensors']},
                      'core_production_labels':'Only care, school and migration have predeclared acceptance sets; other choices are descriptive'})
write('cases.json',cases)
import torch
from inference.nanojev import NanoJev
torch.cuda.set_per_process_memory_fraction(.55)
model=NanoJev(ROOT/'models/nanojev',adapter_path=adapter,device='cuda');model.load()
original=model.tokenize
active_case=None;mode='native'


def tokenize(state,question,candidates):
    prefix,suffixes=original(state,question,candidates)
    if mode=='native':return prefix,suffixes
    labels=random.Random('jev-labels:'+active_case.get('pair',active_case['id'])).sample(list('ABCDEFGHIJKLMNPQRSTUVWXYZ'),len(candidates))
    suffixes=[]
    for i,option in enumerate(candidates):
        label=labels[i] if mode=='opaque' else str(i) if mode=='numeric' else 'option'
        text='Candidate:\n'+('' if mode=='text-only' else label+': ')+option['text']+'\nDecision:'
        suffixes.append(model.tokenizer.encode(text,add_special_tokens=False).ids+[model.eos_id])
    if len(prefix)+max(map(len,suffixes))>model.max_tokens:raise ValueError('Diagnostic input exceeds the unchanged token budget')
    return prefix,suffixes


model.tokenize=tokenize
summary=[];native={}
for mode in modes:
    rows=[]
    for active_case in cases:
        answer=model.choose(active_case['state'],active_case['candidates'],active_case['question'])
        row={'id':active_case['id'],'group':active_case['group'],'category':active_case['category'],
             'accepted':answer['id'] in active_case['acceptable'] if active_case['acceptable'] is not None else None,
             'result':answer}
        rows.append(row)
        if mode=='native':native[row['id']]=answer['id']
    pairs=[]
    for pair in sorted({c['pair'] for c in CASES if 'pair' in c}):
        values={}
        for case in [c for c in CASES if c.get('pair')==pair]:
            result=next(r['result'] for r in rows if r['id']==case['id'])
            values[case['variant']]=result['probabilities'][result['candidate_ids'].index(case['target'])]
        pairs.append({'id':pair,'delta':values['high']-values['low']})
    result={'mode':mode,'development_accepted':sum(r['accepted'] for r in rows if r['group']=='development'),
            'production_core_accepted':sum(bool(r['accepted']) for r in rows if r['group']=='production'),
            'production_core_count':sum(r['accepted'] is not None for r in rows if r['group']=='production'),
            'directions':{kind:sum(p['delta']>=.05 for p in pairs if kind in p['id']) for kind in ['trait','memory']},
            'changed_choices':sum(r['result']['id']!=native[r['id']] for r in rows),
            'changed_development_choices':sum(r['result']['id']!=native[r['id']] for r in rows if r['group']=='development')}
    write(mode+'.json',{'summary':result,'rows':rows,'pairs':pairs})
    summary.append(result);write('summary.json',{'classification':'Controlled label diagnosis; shipping inference unchanged','modes':summary})
    print(json.dumps(result),flush=True)
