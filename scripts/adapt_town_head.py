"""Offline adaptation of NanoJev's existing head with frozen NanoJev features."""
from pathlib import Path
import sys,os,json,math,random,hashlib,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.chdir(ROOT)
import torch
from safetensors.torch import save_file
from inference.nanojev import NanoJev
from evaluation.training_cases import training_cases
from evaluation.dev_cases import CASES

torch.manual_seed(1771);rng=random.Random(1771)
OUT=ROOT/'docs/evaluations/adaptation';OUT.mkdir(parents=True,exist_ok=True)
train=training_cases();serialized=json.dumps(train,ensure_ascii=False,indent=2)
(OUT/'training-cases.json').write_text(serialized,encoding='utf-8')
device='cuda' if torch.cuda.is_available() else 'cpu'
model=NanoJev(ROOT/'models/nanojev',device=device,storage_compute='fp32');model.load()
cache=OUT/'features.pt'
fingerprint=hashlib.sha256((serialized+json.dumps(CASES,sort_keys=True)).encode()).hexdigest()
if cache.exists():
    saved=torch.load(cache,map_location='cpu',weights_only=True)
    if saved['fingerprint']!=fingerprint:raise RuntimeError('Feature cache belongs to different stories')
    features=saved['features']
else:
    features=[];start=time.perf_counter()
    for i,c in enumerate(train+CASES):
        h,_,_=model.features(c['state'],c['candidates'],c['question'])
        features.append(h.float().cpu().clone())
        if i%20==0:print(json.dumps({'phase':'features','done':i,'total':len(train)+len(CASES),'seconds':round(time.perf_counter()-start,1),'device':device}),flush=True)
    torch.save({'fingerprint':fingerprint,'features':features},cache)
net=model.network
net.backbone.to('cpu')
head=[p for n,p in net.named_parameters() if not n.startswith('backbone.')]
for p in head:p.requires_grad_(True)
optimizer=torch.optim.AdamW(head,lr=.0002,weight_decay=.02)
def score(h):
    h=net.norm(h);k=h.shape[1]
    u=net.set_project(torch.cat((h,h.new_full((*h.shape[:2],1),math.log(k))),dim=-1))
    mixed,_=net.set_attention(u,u,u,need_weights=False)
    return (net.scalar(h)+net.set_output(torch.tanh(u+mixed))).squeeze(-1)
def batch(indices,cases,offset=0):
    h=torch.stack([features[offset+i] for i in indices]).to(device)
    valid=torch.tensor([[c['id'] in cases[i]['acceptable'] for c in cases[i]['candidates']] for i in indices],device=device)
    logits=score(h)
    loss=(torch.logsumexp(logits,-1)-torch.logsumexp(logits.masked_fill(~valid,-1e9),-1)).mean()
    return loss,logits,valid
groups={k:[i for i,c in enumerate(train) if len(c['candidates'])==k] for k in (2,3,4)}
best=1e9;history=[]
for epoch in range(50):
    losses=[]
    for ids in groups.values():
        rng.shuffle(ids)
        for start in range(0,len(ids),32):
            optimizer.zero_grad();loss,_,_=batch(ids[start:start+32],train)
            loss.backward();torch.nn.utils.clip_grad_norm_(head,1);optimizer.step();losses.append(loss.item())
    with torch.no_grad():
        validation=[];correct=0
        for i,c in enumerate(CASES):
            loss,logits,valid=batch([i],CASES,len(train));validation.append(loss.item())
            correct+=int(valid[0,logits[0].argmax()].item())
    value=sum(validation)/len(validation)
    row={'epoch':epoch+1,'train_loss':sum(losses)/len(losses),'dev_loss':value,'dev_accepted':correct,'dev_count':len(CASES)}
    history.append(row);print(json.dumps(row),flush=True)
    if value<best:
        best=value
        save_file({k:v.detach().cpu().contiguous() for k,v in net.state_dict().items() if not k.startswith('backbone.')},str(OUT/'town-head.safetensors'))
        (OUT/'selected.json').write_text(json.dumps(row,indent=2),encoding='utf-8')
(OUT/'training-report.json').write_text(json.dumps({'training_cases':len(train),'development_cases':len(CASES),'held_out_test_used':False,
    'training_hash':hashlib.sha256(serialized.encode()).hexdigest(),'features_fingerprint':fingerprint,'device':device,
    'architecture':'Original NanoJev EOS candidate head; original frozen NanoJev backbone','history':history},indent=2),encoding='utf-8')
