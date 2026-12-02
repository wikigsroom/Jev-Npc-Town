"""Local NanoJev adaptation with controlled paired-state supervision."""
from pathlib import Path
import sys,os,json,random,time,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
import torch
from torch import nn
from torch.nn import functional as F
from safetensors.torch import save_file,load_file
from inference.nanojev import NanoJev
from evaluation.training_cases import training_cases
from evaluation.paired_training import paired_training
from evaluation.dev_cases import CASES

OUT=ROOT/'docs/evaluations/lora-adaptation-v4';OUT.mkdir(parents=True,exist_ok=True)
torch.manual_seed(4482);rng=random.Random(4482)
m=NanoJev('models/nanojev',device='cuda');m.load();net=m.network
previous=load_file('models/nanojev/town-lora.safetensors')
for p in net.parameters():p.requires_grad_(False)
class LowRank(nn.Module):
    def __init__(self,linear):
        super().__init__();self.base=linear
        self.lora_A=nn.Parameter(torch.randn(16,linear.in_features,device='cuda')*.015)
        self.lora_B=nn.Parameter(torch.zeros(linear.out_features,16,device='cuda'))
    def forward(self,x):return self.base(x)+(x@self.lora_A.T)@self.lora_B.T
for layer in net.backbone.layers[-12:]:
    for name in ['q_proj','v_proj']:setattr(layer.self_attn,name,LowRank(getattr(layer.self_attn,name)))
for name,p in net.named_parameters():
    if not name.startswith('backbone.'):p.requires_grad_(True)
params=[p for p in net.parameters() if p.requires_grad]
optim=torch.optim.AdamW(params,lr=.00012,weight_decay=.01)
pairs=paired_training();ordinary=training_cases()+json.loads((ROOT/'evaluation/socialiqa-training.json').read_text(encoding='utf-8'))[:600]
items=[('pair',c) for c in pairs]*3+[('ordinary',c) for c in ordinary]
record={'base':'original NanoJev plus v3 epoch 1','previous_adapter_sha256':hashlib.sha256((ROOT/'models/nanojev/town-lora.safetensors').read_bytes()).hexdigest(),
        'new_rank':16,'combined_export_rank':24,'alpha':16,'pair_count':len(pairs),'ordinary_count':len(ordinary),
        'test_inputs_used':False,'history':[],'selection':'development daily/social accuracy and paired state sensitivity, then loss'}
(OUT/'paired-training.json').write_text(json.dumps(pairs,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'ordinary-training.json').write_text(json.dumps(ordinary,ensure_ascii=False,indent=2),encoding='utf-8')
def logits(state,c):
    h,_,_=m.features.__wrapped__(m,state,c['candidates'],c['question']);return net.head(h)
def validate():
    rows=[];loss=0
    with torch.no_grad():
        for c in CASES:
            z=logits(c['state'],c);probs=z.softmax(-1);mask=torch.tensor([v['id'] in c['acceptable'] for v in c['candidates']],device='cuda')
            loss+=(torch.logsumexp(z,-1)-torch.logsumexp(z.masked_fill(~mask,-1e9),-1)).item()
            selected=c['candidates'][z.argmax().item()]['id']
            rows.append({'id':c['id'],'category':c['category'],'accepted':selected in c['acceptable'],'choice':selected,'probabilities':dict(zip([v['id'] for v in c['candidates']],probs.cpu().tolist()))})
    pairs=[]
    for pair in sorted({c['pair'] for c in CASES if 'pair' in c}):
        cs=[c for c in CASES if c.get('pair')==pair]
        ps={c['variant']:next(r for r in rows if r['id']==c['id'])['probabilities'][c['target']] for c in cs}
        pairs.append({'id':pair,'delta':ps['high']-ps['low']})
    categories={cat:sum(r['accepted'] for r in rows if r['category']==cat) for cat in {c['category'] for c in CASES}}
    direction=sum(p['delta']>=.05 for p in pairs)
    score=sum(r['accepted'] for r in rows)+direction*3
    return {'loss':loss/len(CASES),'score':score,'paired_directions':direction,'categories':categories},rows,pairs
best=-1e9;start=time.perf_counter();step=0
for epoch in range(6):
    rng.shuffle(items);losses=[];optim.zero_grad()
    for i,(kind,c) in enumerate(items):
        if kind=='pair':
            a=logits(c['low'],c);b=logits(c['high'],c)
            ix=next(j for j,v in enumerate(c['candidates']) if v['id']==c['target'])
            pa,pb=a.softmax(-1),b.softmax(-1)
            high=-F.log_softmax(b,-1)[ix]
            if c['other'] is not None:
                iy=next(j for j,v in enumerate(c['candidates']) if v['id']==c['other'])
                low=-F.log_softmax(a,-1)[iy]
            else:
                # An unknown history supports uncertainty rather than a fabricated endorsement.
                low=-(F.log_softmax(a,-1).mean())*.35
            loss=(high+low)*.5+2.0*torch.relu(.15-(pb[ix]-pa[ix]))
        else:
            z=logits(c['state'],c);mask=torch.tensor([v['id'] in c['acceptable'] for v in c['candidates']],device='cuda')
            loss=torch.logsumexp(z,-1)-torch.logsumexp(z.masked_fill(~mask,-1e9),-1)
        (loss/8).backward();losses.append(loss.item());step+=1
        if step%8==0 or i==len(items)-1:
            torch.nn.utils.clip_grad_norm_(params,1);optim.step();optim.zero_grad()
        if i%300==0:print(json.dumps({'epoch':epoch+1,'done':i,'loss':sum(losses[-300:])/len(losses[-300:]),'seconds':round(time.perf_counter()-start,1)}),flush=True)
    result,rows,pair_results=validate();result.update(epoch=epoch+1,train_loss=sum(losses)/len(losses))
    record['history'].append(result);print(json.dumps(result),flush=True)
    (OUT/f'dev-epoch-{epoch+1}.json').write_text(json.dumps({'summary':result,'rows':rows,'pairs':pair_results},indent=2),encoding='utf-8')
    quality=result['score']-result['loss']*.1
    if quality>best:
        best=quality;record['selected_epoch']=epoch+1
        updates={}
        for k,v in net.state_dict().items():
            if 'lora_' in k:
                # A concatenated low-rank factor represents previous + new updates exactly.
                updates[k]=torch.cat([previous[k],v.detach().cpu()],dim=0 if k.endswith('lora_A') else 1).contiguous()
        save_file(updates,str(OUT/'town-lora.safetensors'))
        save_file({k:v.detach().cpu().contiguous() for k,v in net.state_dict().items() if not k.startswith('backbone.')},str(OUT/'town-head.safetensors'))
    (OUT/'training-report.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
