"""Adapt the SAME local NanoJev to actual runtime vocabulary; no cloud inference."""
from pathlib import Path
import sys,os,json,random,time,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
import torch
from torch import nn
from safetensors.torch import save_file,load_file
from inference.nanojev import NanoJev
from evaluation.runtime_training import runtime_cases
from evaluation.training_cases import training_cases
from evaluation.dev_cases import CASES

OUT=ROOT/'docs/evaluations/lora-adaptation-v5';OUT.mkdir(parents=True,exist_ok=True)
torch.manual_seed(55691);rng=random.Random(55691)
train=runtime_cases();dev=runtime_cases(start_seed=81000,variants=4)
ordinary=training_cases()+json.loads((ROOT/'evaluation/socialiqa-training.json').read_text(encoding='utf-8'))[:300]
items=train*2+ordinary
for name,data in [('runtime-training',train),('runtime-development',dev),('ordinary-training',ordinary)]:
    (OUT/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'training_items':len(items),'runtime_scenarios':len(train),'runtime_development':len(dev)}),flush=True)
m=NanoJev('models/nanojev',device='cuda');m.load();net=m.network
previous=load_file('models/nanojev/town-lora.safetensors')
for p in net.parameters():p.requires_grad_(False)
class LowRank(nn.Module):
    def __init__(self,linear):
        super().__init__();self.base=linear
        self.lora_A=nn.Parameter(torch.randn(8,linear.in_features,device='cuda')*.015)
        self.lora_B=nn.Parameter(torch.zeros(linear.out_features,8,device='cuda'))
    def forward(self,x):return self.base(x)+(x@self.lora_A.T)@self.lora_B.T
for layer in net.backbone.layers[-12:]:
    for name in ['q_proj','v_proj']:setattr(layer.self_attn,name,LowRank(getattr(layer.self_attn,name)))
for name,p in net.named_parameters():
    if not name.startswith('backbone.'):p.requires_grad_(True)
params=[p for p in net.parameters() if p.requires_grad];optim=torch.optim.AdamW(params,lr=.00012,weight_decay=.01)
record={'base':'original NanoJev + v4 epoch 6','previous_adapter_sha256':hashlib.sha256((ROOT/'models/nanojev/town-lora.safetensors').read_bytes()).hexdigest(),
        'new_rank':8,'combined_export_rank':32,'runtime_train':len(train),'ordinary_train':len(ordinary),'history':[],
        'selection':'Runtime development acceptable choices + generic development acceptable choices; loss breaks ties',
        'quality_limit':'Runtime fixtures share production templates; this is task adaptation, not new independent G0 evidence. No heldout_v1 or integration report was imported.'}
def logits(c):
    h,_,_=m.features.__wrapped__(m,c['state'],c['candidates'],c['question']);return net.head(h)
def loss_for(z,c):
    mask=torch.tensor([v['id'] in c['acceptable'] for v in c['candidates']],device='cuda')
    return torch.logsumexp(z,-1)-torch.logsumexp(z.masked_fill(~mask,-1e9),-1)
def validate():
    rows=[];loss=0
    with torch.no_grad():
      for group,cases in [('runtime',dev),('general',CASES)]:
        for c in cases:
            z=logits(c);loss+=loss_for(z,c).item();choice=c['candidates'][z.argmax().item()]['id']
            rows.append({'group':group,'id':c['id'],'category':c['category'],'choice':choice,'accepted':choice in c['acceptable']})
    return {'runtime':sum(r['accepted'] for r in rows if r['group']=='runtime'),'general':sum(r['accepted'] for r in rows if r['group']=='general'),'loss':loss/len(rows)},rows
best=-1e9;start=time.perf_counter()
for epoch in range(4):
    rng.shuffle(items);losses=[];optim.zero_grad()
    for i,c in enumerate(items):
        loss=loss_for(logits(c),c);(loss/8).backward();losses.append(loss.item())
        if (i+1)%8==0 or i==len(items)-1:torch.nn.utils.clip_grad_norm_(params,1);optim.step();optim.zero_grad()
        if i%300==0:print(json.dumps({'epoch':epoch+1,'done':i,'loss':sum(losses[-300:])/len(losses[-300:]),'seconds':round(time.perf_counter()-start,1)}),flush=True)
    result,rows=validate();result.update(epoch=epoch+1,train_loss=sum(losses)/len(losses));record['history'].append(result)
    print(json.dumps(result),flush=True);(OUT/f'dev-epoch-{epoch+1}.json').write_text(json.dumps({'summary':result,'rows':rows},indent=2),encoding='utf-8')
    score=result['runtime']+result['general']-result['loss']*.1
    if score>best:
        best=score;record['selected_epoch']=epoch+1;updates={}
        for k,v in net.state_dict().items():
            if 'lora_' in k:updates[k]=torch.cat([previous[k],v.detach().cpu()],dim=0 if k.endswith('lora_A') else 1).contiguous()
        save_file(updates,str(OUT/'town-lora.safetensors'))
        save_file({k:v.detach().cpu().contiguous() for k,v in net.state_dict().items() if not k.startswith('backbone.')},str(OUT/'town-head.safetensors'))
    (OUT/'training-report.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
