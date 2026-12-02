"""Train low-rank updates in the same NanoJev checkpoint, entirely locally."""
from pathlib import Path
import sys,os,json,random,time,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
import torch
from torch import nn
from safetensors.torch import save_file
from inference.nanojev import NanoJev
from evaluation.training_cases import training_cases
from evaluation.dev_cases import CASES

torch.manual_seed(913);rng=random.Random(913)
OUT=ROOT/'docs/evaluations/lora-adaptation-v3';OUT.mkdir(parents=True,exist_ok=True)
model=NanoJev('models/nanojev',device='cuda',storage_compute='fp32');model.load();net=model.network
for p in net.parameters():p.requires_grad_(False)
class LowRank(nn.Module):
    def __init__(self,linear):
        super().__init__();self.base=linear
        self.lora_A=nn.Parameter(torch.randn(8,linear.in_features,device='cuda')*.015)
        self.lora_B=nn.Parameter(torch.zeros(linear.out_features,8,device='cuda'))
    def forward(self,x):return self.base(x)+(x@self.lora_A.T)@self.lora_B.T
for layer in net.backbone.layers[-12:]:
    for name in ['q_proj','v_proj']:
        setattr(layer.self_attn,name,LowRank(getattr(layer.self_attn,name)))
for name,p in net.named_parameters():
    if not name.startswith('backbone.'):p.requires_grad_(True)
params=[p for p in net.parameters() if p.requires_grad]
optimizer=torch.optim.AdamW(params,lr=.00015,weight_decay=.01)
train=training_cases()*2+json.loads((ROOT/'evaluation/socialiqa-training.json').read_text(encoding='utf-8'));record={'training_hash':hashlib.sha256(json.dumps(train,sort_keys=True).encode()).hexdigest(),
 'backbone':'Original C-Tianyu/NanoJev; no replacement language model','rank':8,'alpha':8,'layers':'last 12 q/v attention projections',
 'training_cases':len(train),'validation_cases':len(CASES),'held_out_test_used':False,'history':[]}
(OUT/'training-cases.json').write_text(json.dumps(train,ensure_ascii=False,indent=2),encoding='utf-8')
best=1e9;step=0;start=time.perf_counter()
for epoch in range(2):
    rng.shuffle(train);losses=[];optimizer.zero_grad()
    for index,c in enumerate(train):
        h,_,_=model.features.__wrapped__(model,c['state'],c['candidates'],c['question'])
        logits=net.head(h);mask=torch.tensor([v['id'] in c['acceptable'] for v in c['candidates']],device='cuda')
        loss=torch.logsumexp(logits,-1)-torch.logsumexp(logits.masked_fill(~mask,-1e9),-1)
        (loss/8).backward();losses.append(loss.item());step+=1
        if step%8==0 or index==len(train)-1:
            torch.nn.utils.clip_grad_norm_(params,1);optimizer.step();optimizer.zero_grad()
        if index%300==0:print(json.dumps({'phase':'train','epoch':epoch+1,'done':index,'loss':sum(losses[-300:])/len(losses[-300:]),'seconds':time.perf_counter()-start}),flush=True)
    with torch.no_grad():
        rows=[];total=0;accepted=0
        for c in CASES:
            h,_,_=model.features(c['state'],c['candidates'],c['question']);logits=net.head(h)
            mask=torch.tensor([v['id'] in c['acceptable'] for v in c['candidates']],device='cuda')
            total+=(torch.logsumexp(logits,-1)-torch.logsumexp(logits.masked_fill(~mask,-1e9),-1)).item()
            selected=c['candidates'][logits.argmax().item()]['id'];accepted+=selected in c['acceptable']
            rows.append({'case':c['id'],'category':c['category'],'id':selected,'probabilities':logits.softmax(-1).cpu().tolist(),'accepted':selected in c['acceptable']})
    row={'epoch':epoch+1,'train_loss':sum(losses)/len(losses),'dev_loss':total/len(CASES),'dev_accepted':accepted}
    record['history'].append(row);print(json.dumps(row),flush=True)
    (OUT/f'dev-epoch-{epoch+1}.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    if row['dev_loss']<best:
        best=row['dev_loss']
        save_file({k:v.detach().cpu().contiguous() for k,v in net.state_dict().items() if 'lora_' in k},str(OUT/'town-lora.safetensors'))
        save_file({k:v.detach().cpu().contiguous() for k,v in net.state_dict().items() if not k.startswith('backbone.')},str(OUT/'town-head.safetensors'))
        record['selected_epoch']=epoch+1
    (OUT/'training-report.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
