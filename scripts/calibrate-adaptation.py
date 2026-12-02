"""Development-only step-size calibration; one local NanoJev stays in memory.

No held-out scenarios or their labels are imported. Every semantic category
must retain the shipping development acceptance count before a change can be
selected. The chosen weights still require separate regression/integration.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from evaluation.dev_cases import CASES

parser=argparse.ArgumentParser()
parser.add_argument('--candidate',required=True)
parser.add_argument('--out',required=True)
args=parser.parse_args()
candidate=(ROOT/args.candidate).resolve();out=(ROOT/args.out).resolve()
if not candidate.is_relative_to(ROOT) or not out.is_relative_to(ROOT) or out.exists():
    raise ValueError('Use project-local candidate and a fresh output directory')
out.mkdir(parents=True)


def digest(path):
    with path.open('rb') as file:return hashlib.file_digest(file,'sha256').hexdigest()


def write(name,value):
    draft=out/(name+'.tmp');draft.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');draft.replace(out/name)


steps=[0.,.125,.25,.5,.75,1.]
protocol={'classification':'Development-only calibration after retained v6 regression; not unseen acceptance',
          'steps':steps,'selection':'Require every development category and both direction counts to be no lower than shipping; maximize geometric mean of category accuracy and trait/memory direction counts; prefer smaller step on ties',
          'script_sha256':digest(Path(__file__)),'development_sha256':digest(ROOT/'evaluation/dev_cases.py'),
          'source_weights':{str(folder.relative_to(ROOT)):{name:digest(folder/name) for name in ['town-head.safetensors','town-lora.safetensors']}
                            for folder in [ROOT/'models/nanojev',candidate]},
          'runtime':'Single FP32 NanoJev; only the new Q/V low-rank update and changed decision head are scaled'}
write('protocol.json',protocol);write('development-cases.json',CASES)
import torch
from safetensors.torch import load_file,save_file
from inference.nanojev import NanoJev
torch.cuda.set_per_process_memory_fraction(.55)
old=load_file(str(ROOT/'models/nanojev/town-lora.safetensors'))
new=load_file(str(candidate/'town-lora.safetensors'))
head_before=load_file(str(ROOT/'models/nanojev/town-head.safetensors'))
head_after=load_file(str(candidate/'town-head.safetensors'))
if set(head_before)!=set(head_after):raise ValueError('Head architecture changed')
model=NanoJev(ROOT/'models/nanojev',device='cuda');model.load()
base_weights={};deltas={};old_ranks={}
for key,a in new.items():
    if not key.endswith('.lora_A'):continue
    base=key[:-7];bkey=base+'.lora_B';rank=old[key].shape[0] if key in old else 0
    if rank and (not torch.equal(a[:rank],old[key]) or not torch.equal(new[bkey][:,:rank],old[bkey])):
        raise ValueError('Candidate did not preserve the shipping LoRA prefix')
    if a.shape[0]-rank!=8:raise ValueError('Expected the declared new rank-eight update')
    weight=model.network.get_submodule(base).weight
    base_weights[base]=weight.detach().clone()
    deltas[base]=new[bkey][:,rank:].cuda()@a[rank:].cuda()
    old_ranks[base]=rank


def apply_step(alpha):
    with torch.no_grad():
        for base,weight in base_weights.items():
            model.network.get_submodule(base).weight.copy_(weight+alpha*deltas[base])
        for key,before in head_before.items():
            module,name=key.rsplit('.',1)
            getattr(model.network.get_submodule(module),name).copy_(torch.lerp(before,head_after[key],alpha).cuda())


def evaluate(alpha):
    apply_step(alpha);rows=[]
    for case in CASES:
        result=model.choose(case['state'],case['candidates'],case['question'])
        rows.append({'id':case['id'],'category':case['category'],'accepted':result['id'] in case['acceptable'],
                     'choice':result['id'],'probabilities':dict(zip(result['candidate_ids'],result['probabilities']))})
    categories={category:{'accepted':sum(r['accepted'] for r in rows if r['category']==category),
                          'count':sum(r['category']==category for r in rows)} for category in sorted({c['category'] for c in CASES})}
    paired=[]
    for pair in sorted({c['pair'] for c in CASES if 'pair' in c}):
        two=[c for c in CASES if c.get('pair')==pair]
        values={c['variant']:next(r for r in rows if r['id']==c['id'])['probabilities'][c['target']] for c in two}
        paired.append({'id':pair,'delta':values['high']-values['low'],**values})
    directions={kind:sum(p['delta']>=.05 for p in paired if kind in p['id']) for kind in ['trait','memory']}
    components=[c['accepted']/c['count'] for c in categories.values()]+[directions[k]/5 for k in ['trait','memory']]
    result={'alpha':alpha,'accepted':sum(r['accepted'] for r in rows),'categories':categories,'directions':directions,
            'score':sum(math.log(max(.01,x)) for x in components)/len(components)}
    write(f'development-{alpha:g}.json',{'summary':result,'rows':rows,'pairs':paired})
    return result


results=[];selected=None;baseline=None
for alpha in steps:
    result=evaluate(alpha)
    if baseline is None:baseline=result
    result['preserves_baseline']=all(c['accepted']>=baseline['categories'][name]['accepted'] for name,c in result['categories'].items()) and all(result['directions'][k]>=baseline['directions'][k] for k in ['trait','memory'])
    if result['preserves_baseline'] and (selected is None or result['score']>selected['score']):selected=result
    results.append(result);print(json.dumps(result),flush=True)
    write('progress.json',{'results':results,'selected_alpha':selected['alpha']})
summary={'protocol':protocol,'results':results,'selected_alpha':selected['alpha'],'selected':selected,
         'requires_independent_quality_and_runtime_validation':True,'exported':False}
if selected['alpha']>0:
    alpha=selected['alpha'];destination=out/'selected';destination.mkdir()
    updates={key:tensor.clone() for key,tensor in new.items()}
    for base,rank in old_ranks.items():updates[base+'.lora_B'][:,rank:]*=alpha
    save_file(updates,str(destination/'town-lora.safetensors'))
    save_file({key:torch.lerp(before,head_after[key],alpha).contiguous() for key,before in head_before.items()},str(destination/'town-head.safetensors'))
    summary['exported']=True
    summary['weights_sha256']={name:digest(destination/name) for name in ['town-head.safetensors','town-lora.safetensors']}
write('summary.json',summary)
print(json.dumps({'phase':'finished','selected_alpha':selected['alpha'],'exported':summary['exported']}),flush=True)
