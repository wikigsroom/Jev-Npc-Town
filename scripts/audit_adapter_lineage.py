"""Check exported adapter inference against recorded development probabilities."""
from pathlib import Path
import sys, json, torch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from inference.nanojev import NanoJev
from evaluation.dev_cases import CASES
from safetensors.torch import load_file

torch.set_num_threads(4)
m=NanoJev(ROOT/'models/nanojev',device='cuda');m.load()
ref={r['case']:r for r in json.loads((ROOT/'docs/evaluations/lora-adaptation-v3/dev-epoch-1.json').read_text())}
rows=[]
for variant in ['shipping-v3-only','plus-v2','plus-v1']:
    if variant!='shipping-v3-only':
        folder='lora-adaptation-v2' if variant=='plus-v2' else 'lora-adaptation'
        weights=load_file(str(ROOT/f'docs/evaluations/{folder}/town-lora.safetensors'))
        with torch.no_grad():
            for k,a in weights.items():
                if k.endswith('.lora_A'):
                    base=k[:-7];b=weights[base+'.lora_B']
                    m.network.get_submodule(base).weight.add_((b.float()@a.float()).cuda())
    diffs=[];accepted=0
    for c in CASES:
        o=m.choose(c['state'],c['candidates'],c['question'])
        diffs.extend(abs(a-b) for a,b in zip(o['probabilities'],ref[c['id']]['probabilities']))
        accepted+=o['id'] in c['acceptable']
    row={'variant':variant,'max_probability_difference_from_training':max(diffs),'mean_probability_difference':sum(diffs)/len(diffs),'dev_accepted':accepted}
    rows.append(row);print(json.dumps(row),flush=True)
(ROOT/'docs/evaluations/adapter-lineage-audit.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
