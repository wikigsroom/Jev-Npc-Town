"""Actual CPU checkpoint load/choice profile, one model at a time under a job cap."""
import argparse
import json
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from backend.memory_guard import MemoryGuard

ap = argparse.ArgumentParser()
ap.add_argument('--reference', action='store_true')
ap.add_argument('--output-name')
args = ap.parse_args()
out = root / 'docs/evaluations/memory-0.5'
out.mkdir(parents=True, exist_ok=True)
guard = MemoryGuard(out / ('reference-logs' if args.reference else 'optimized-logs'))
guard.admit_model()
try:
    import torch
    from safetensors.torch import load_file
    from inference.nanojev import NanoJev, DecisionNetwork
    model = NanoJev(root / 'models/nanojev')
    started = time.perf_counter()
    if args.reference:
        # The previous loader, preserved here solely as a sequential comparison.
        from tokenizers import Tokenizer
        torch.set_num_threads(4)
        cfg = json.loads((model.path/'backbone_config/config.json').read_text())
        model.max_tokens = 8192
        model.tokenizer = Tokenizer.from_file(str(model.path/'tokenizer/tokenizer.json'))
        model.eos_id = model.tokenizer.token_to_id('<|im_end|>')
        model.pad_id = model.tokenizer.token_to_id('<|endoftext|>')
        with torch.device('meta'):
            network = DecisionNetwork(cfg)
        weights = load_file(str(model.path/'best.safetensors'))
        network.load_state_dict(weights,strict=True,assign=True); del weights
        head = load_file(str(model.path/'town-head.safetensors'))
        network.load_state_dict(head,strict=False,assign=True)
        model.network = network.to(device='cpu',dtype=torch.float32).eval()
        updates = load_file(str(model.path/'town-lora.safetensors'))
        with torch.no_grad():
            for key,a in updates.items():
                if key.endswith('.lora_A'):
                    base=key[:-7];b=updates[base+'.lora_B']
                    delta=b.float()@a.float()
                    model.network.get_submodule(base).weight.add_(delta)
        del head,updates,delta,a,b
        model.loaded=True
        model.load_seconds=time.perf_counter()-started
    else:
        model.load()
    load = guard.sample()
    cases = [
        ('An adult resident is very hungry (hunger 9/100), energy 80/100, at home. The fridge has cooked meals. No urgent obligations.',
         [{'id':'eat','text':'Eat an available meal at the home fridge.'},{'id':'read','text':'Read a book at home.'},{'id':'walk','text':'Take a long walk outside.'}]),
        ('An adult has energy 12/100, hunger 90/100, bladder 85/100. It is midnight. Their own bed is free.',
         [{'id':'sleep','text':'Sleep in the assigned bed.'},{'id':'exercise','text':'Go outside for exercise.'},{'id':'socialize','text':'Wait for a friend at the cafe.'}]),
        ('A child is rested, fed, and healthy. School is open and class starts soon. The route is clear.',
         [{'id':'school','text':'Attend school now.'},{'id':'read','text':'Read at home.'},{'id':'play','text':'Play in the park.'}]),
    ]
    results = [model.choose(state,candidates) for state,candidates in cases]
    report = {'reference_loader':args.reference,'load_seconds':model.load_seconds,
              'load_memory':load,'final_memory':guard.sample(),'choices':results}
    file = out / (args.output_name or ('model-reference.json' if args.reference else 'model-optimized.json'))
    if file.parent.resolve()!=out.resolve() or file.suffix!='.json':
        raise ValueError('Profile output must be a JSON file inside memory-0.5')
    file.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'report':str(file),'load_seconds':model.load_seconds,
                      'peak_working_set_bytes':guard.peak_ws,'peak_private_bytes':guard.peak_private,
                      'ids':[r['id'] for r in results]}))
finally:
    guard.close()
