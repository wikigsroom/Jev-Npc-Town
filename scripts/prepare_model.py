"""Prepare redistributable local weights and independently verify HF compatibility."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import torch
from safetensors.torch import load_file, save_file
from inference.nanojev import NanoJev

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):
            h.update(block)
    return h.hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--source',required=True)
    ap.add_argument('--out',default='models/nanojev')
    args=ap.parse_args()
    src,out=Path(args.source),Path(args.out)
    out.mkdir(parents=True,exist_ok=True)
    model=NanoJev(src)
    model.load()
    from transformers import Qwen3Config, Qwen3Model
    cfg=json.loads((src/'backbone_config/config.json').read_text(encoding='utf-8'))
    hf_cfg=Qwen3Config(**cfg)
    hf_cfg._attn_implementation='sdpa'
    with torch.device('meta'):
        reference=Qwen3Model(hf_cfg)
    reference.load_state_dict(model.network.backbone.state_dict(),strict=True,assign=True)
    from transformers.models.qwen3.modeling_qwen3 import Qwen3RotaryEmbedding
    reference.rotary_emb=Qwen3RotaryEmbedding(hf_cfg,device='cpu')
    reference.eval()
    state='Harbor town, 10:00. Lin is an adult carpenter. Hunger 18, energy 75. There is food at home. His work starts at 13:00.'
    choices=[{'id':'eat','text':'Eat a meal at home to restore hunger.'},{'id':'read','text':'Read a book for fun.'},{'id':'rest','text':'Rest on a bench.'}]
    p,s=model.tokenize(state,'What should Lin do next?',choices)
    max_diff=0.0
    with torch.inference_mode():
        for suffix in s:
            ids=torch.tensor([p+suffix])
            own,_=model.network.backbone(ids)
            ref=reference(input_ids=ids,use_cache=False).last_hidden_state
            max_diff=max(max_diff,(own-ref).abs().max().item())
    if max_diff>0.0003:
        raise RuntimeError(f'Independent backbone mismatch: {max_diff}')
    original=model.choose(state,choices)
    tensors=load_file(str(src/'best.safetensors'))
    converted={k:v.to(torch.float16).contiguous() if v.is_floating_point() else v for k,v in tensors.items()}
    save_file(converted,str(out/'best.safetensors'),metadata={'source':'C-Tianyu/NanoJev','conversion':'float16 storage; float32 CPU compute'})
    del converted,tensors,reference,model
    for dirname in ['backbone_config','tokenizer']:
        shutil.copytree(src/dirname,out/dirname,dirs_exist_ok=True)
    shutil.copy2(src/'config.json',out/'config.json')
    derived=NanoJev(out)
    after=derived.choose(state,choices)
    prob_diff=max(abs(a-b) for a,b in zip(original['probabilities'],after['probabilities']))
    if after['id']!=original['id'] or prob_diff>0.025:
        raise RuntimeError(f'FP16 storage parity failed: {prob_diff}')
    report={'time':time.time(),'source':'C-Tianyu/NanoJev','source_file_sha256':sha(src/'best.safetensors'),
            'shipped_file_sha256':sha(out/'best.safetensors'),'source_bytes':(src/'best.safetensors').stat().st_size,
            'shipped_bytes':(out/'best.safetensors').stat().st_size,'tensors':322,'independent_hf_max_abs_diff':max_diff,
            'storage':'float16','compute':'float32','probe_probability_max_abs_diff':prob_diff,
            'original':original,'derived':after,'scope':'Numerical compatibility probe; not behavioral qualification.'}
    (out/'provenance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    report_dir=Path('docs/evaluations');report_dir.mkdir(parents=True,exist_ok=True)
    (report_dir/'model-preparation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
