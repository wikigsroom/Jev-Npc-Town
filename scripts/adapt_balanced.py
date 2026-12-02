"""Joint rehearsal for NanoJev v6; development selects weights, never test labels.

All artifacts stay in a new evaluation directory. Run through bounded-python.py.
The shipping checkpoint is read-only until separate evaluation justifies release.
"""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import random
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.checkpoint import checkpoint
from safetensors.torch import load_file, save_file
from inference.nanojev import NanoJev
from evaluation.dev_cases import CASES
from evaluation.paired_training import paired_training
from evaluation.runtime_training import runtime_cases
from evaluation.training_cases import training_cases

parser = argparse.ArgumentParser()
parser.add_argument('--out', default='docs/evaluations/lora-adaptation-v6')
parser.add_argument('--epochs', type=int, default=4)
parser.add_argument('--probe-only', action='store_true')
args = parser.parse_args()
OUT = (ROOT / args.out).resolve()
if not OUT.is_relative_to(ROOT) or (OUT / 'training-report.json').exists():
    raise ValueError('Use a new project-local output directory; existing runs are immutable')
OUT.mkdir(parents=True, exist_ok=True)
if not torch.cuda.is_available():
    raise RuntimeError('This experiment requires the project-local native CUDA runtime')
torch.cuda.set_per_process_memory_fraction(.55)
torch.manual_seed(620923)
rng = random.Random(620923)
model = NanoJev(ROOT / 'models/nanojev', device='cuda')
model.load()
network = model.network
previous = load_file(str(ROOT / 'models/nanojev/town-lora.safetensors'))
runtime_dev = runtime_cases(start_seed=81000, variants=4)


def write_json(name, data):
    temporary = OUT / (name + '.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(OUT / name)


def logits(state, case):
    hidden, _, _ = model.features.__wrapped__(model, state, case['candidates'], case['question'])
    return network.head(hidden)


def acceptable_loss(z, case):
    mask = torch.tensor([c['id'] in case['acceptable'] for c in case['candidates']], device='cuda')
    # Supervise the acceptable SET without arbitrarily choosing among valid answers.
    likelihood = torch.logsumexp(z, -1) - torch.logsumexp(z.masked_fill(~mask, -1e9), -1)
    return .92 * likelihood - .08 * F.log_softmax(z, -1).mean()


def validate():
    network.eval()
    rows = []
    loss = 0.
    with torch.no_grad():
        for group, cases in [('general', CASES), ('runtime', runtime_dev)]:
            for case in cases:
                z = logits(case['state'], case)
                probabilities = z.softmax(-1).cpu().tolist()
                chosen = case['candidates'][z.argmax().item()]['id']
                loss += acceptable_loss(z, case).item()
                rows.append({'group': group, 'id': case['id'], 'category': case['category'],
                             'accepted': chosen in case['acceptable'], 'choice': chosen,
                             'probabilities': dict(zip([c['id'] for c in case['candidates']], probabilities))})
    pairs = []
    for pair in sorted({c['pair'] for c in CASES if 'pair' in c}):
        cases = [c for c in CASES if c.get('pair') == pair]
        probabilities = {c['variant']: next(r for r in rows if r['id'] == c['id'])['probabilities'][c['target']]
                         for c in cases}
        pairs.append({'id': pair, **probabilities, 'delta': probabilities['high'] - probabilities['low']})
    categories = {category: {'accepted': sum(r['accepted'] for r in rows if r['group'] == 'general' and r['category'] == category),
                             'count': sum(r['group'] == 'general' and r['category'] == category for r in rows)}
                  for category in sorted({c['category'] for c in CASES})}
    directions = {category: sum(p['delta'] >= .05 for p in pairs if category in p['id'])
                  for category in ['trait', 'memory']}
    runtime = sum(r['accepted'] for r in rows if r['group'] == 'runtime')
    # Equal importance for semantic groups; runtime's many fixtures cannot hide
    # missing personality/memory sensitivity. Loss breaks close ties.
    components = [v['accepted'] / v['count'] for v in categories.values()]
    components += [directions['trait'] / 5, directions['memory'] / 5, runtime / len(runtime_dev)]
    quality = sum(math.log(max(.01, c)) for c in components) / len(components) - .02 * loss / len(rows)
    summary = {'general': sum(v['accepted'] for v in categories.values()), 'runtime': runtime,
               'directions': directions, 'categories': categories, 'loss': loss / len(rows), 'quality': quality}
    return summary, rows, pairs


baseline, baseline_rows, baseline_pairs = validate()
write_json('baseline-development.json', {'summary': baseline, 'rows': baseline_rows, 'pairs': baseline_pairs})
print(json.dumps({'phase': 'baseline', **baseline}), flush=True)
if args.probe_only:
    raise SystemExit(0)

for parameter in network.parameters():
    parameter.requires_grad_(False)


class LowRank(nn.Module):
    def __init__(self, linear):
        super().__init__()
        self.base = linear
        self.lora_A = nn.Parameter(torch.randn(8, linear.in_features, device='cuda') * .01)
        self.lora_B = nn.Parameter(torch.zeros(linear.out_features, 8, device='cuda'))

    def forward(self, x):
        adapted = F.dropout(x, p=.05, training=self.training)
        return self.base(x) + (adapted @ self.lora_A.T) @ self.lora_B.T


# Earlier layers may learn state distinctions; original backbone and head shape
# remain unchanged. Export supports prior adapters only on their original layers.
for layer in network.backbone.layers:
    for name in ['q_proj', 'v_proj']:
        setattr(layer.self_attn, name, LowRank(getattr(layer.self_attn, name)))
    original_forward = layer.forward

    def checkpointed(*inputs, original=original_forward):
        if torch.is_grad_enabled():
            return checkpoint(original, *inputs, use_reentrant=False)
        return original(*inputs)

    # Recompute training activations rather than retaining both entire paired
    # graphs. This changes only this experiment's instances, never game code.
    layer.forward = checkpointed
for name, parameter in network.named_parameters():
    if not name.startswith('backbone.'):
        parameter.requires_grad_(True)
parameters = [p for p in network.parameters() if p.requires_grad]
optimizer = torch.optim.AdamW(parameters, lr=.00007, weight_decay=.015)
pairs = paired_training()
runtime = runtime_cases(variants=9)
ordinary = training_cases() + json.loads((ROOT / 'evaluation/socialiqa-training.json').read_text(encoding='utf-8'))[:200]
items = [('pair', c) for c in pairs] * 3 + [('runtime', c) for c in runtime] * 2 + [('ordinary', c) for c in ordinary]
for name, cases in [('paired-training.json', pairs), ('runtime-training.json', runtime), ('ordinary-training.json', ordinary)]:
    write_json(name, cases)
manifest = {name: hashlib.sha256((OUT / name).read_bytes()).hexdigest()
            for name in ['paired-training.json', 'runtime-training.json', 'ordinary-training.json']}
record = {'base': 'Original NanoJev + shipping v5 (read-only)', 'seed': 620923,
          'base_lora_sha256': hashlib.sha256((ROOT / 'models/nanojev/town-lora.safetensors').read_bytes()).hexdigest(),
          'base_head_sha256': hashlib.sha256((ROOT / 'models/nanojev/town-head.safetensors').read_bytes()).hexdigest(),
          'new_rank': 8, 'layers': len(network.backbone.layers), 'trainable_parameters': sum(p.numel() for p in parameters),
          'data_sha256': manifest, 'training_units': len(items), 'paired_units': len(pairs) * 3,
          'development_scope': 'Previously used development only; runtime examples share production templates',
          'selection': 'Geometric mean of eight general groups, trait/memory directions and runtime acceptance; loss penalty .02',
          'heldout_imported': False, 'baseline': baseline, 'history': [], 'epochs': args.epochs,
          'torch': torch.__version__, 'cuda': torch.version.cuda, 'gpu_budget_fraction': .55}
best = baseline['quality']
started = time.monotonic()
write_json('training-report.json', record)


def relabel(case):
    item = copy.deepcopy(case)
    labels = rng.sample(['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'J', 'K', 'L', 'M'], len(item['candidates']))
    mapping = {c['id']: label for c, label in zip(item['candidates'], labels)}
    for c in item['candidates']:
        c['id'] = mapping[c['id']]
    rng.shuffle(item['candidates'])
    if 'acceptable' in item:
        item['acceptable'] = [mapping[c] for c in item['acceptable']]
    else:
        item['target'] = mapping[item['target']]
        item['other'] = mapping[item['other']] if item['other'] is not None else None
    return item


for epoch in range(args.epochs):
    rng.shuffle(items)
    network.train()
    optimizer.zero_grad(set_to_none=True)
    losses = []
    for index, (kind, original) in enumerate(items):
        case = relabel(original)
        if kind == 'pair':
            low, high = logits(case['low'], case), logits(case['high'], case)
            target_index = next(i for i, c in enumerate(case['candidates']) if c['id'] == case['target'])
            high_loss = .92 * -F.log_softmax(high, -1)[target_index] - .08 * F.log_softmax(high, -1).mean()
            if case['other'] is None:
                low_loss = -F.log_softmax(low, -1).mean()
            else:
                other_index = next(i for i, c in enumerate(case['candidates']) if c['id'] == case['other'])
                low_loss = .92 * -F.log_softmax(low, -1)[other_index] - .08 * F.log_softmax(low, -1).mean()
            mask = torch.arange(len(low), device='cuda') != target_index
            low_odds = low[target_index] - torch.logsumexp(low[mask], -1)
            high_odds = high[target_index] - torch.logsumexp(high[mask], -1)
            # Log-odds retain a useful gradient when old softmax scores saturate.
            loss = (high_loss + low_loss) * .5 + .2 * F.softplus(1. - (high_odds - low_odds))
        else:
            loss = acceptable_loss(logits(case['state'], case), case)
        if not torch.isfinite(loss):
            raise RuntimeError('Non-finite loss; preserve shipping weights and abort this experiment')
        (loss / 8).backward()
        losses.append(loss.item())
        if (index + 1) % 8 == 0 or index == len(items) - 1:
            torch.nn.utils.clip_grad_norm_(parameters, 1.)
            optimizer.step()
            optimizer.zero_grad(set_to_none=True)
        if index % 100 == 0:
            progress = {'phase': 'training', 'epoch': epoch + 1, 'done': index, 'total': len(items),
                        'recent_loss': sum(losses[-100:]) / len(losses[-100:]),
                        'seconds': round(time.monotonic() - started, 1),
                        'gpu_peak_bytes': torch.cuda.max_memory_allocated()}
            write_json('progress.json', progress)
            print(json.dumps(progress), flush=True)
    result, rows, pair_rows = validate()
    result.update(epoch=epoch + 1, training_loss=sum(losses) / len(losses))
    record['history'].append(result)
    write_json(f'development-epoch-{epoch + 1}.json', {'summary': result, 'rows': rows, 'pairs': pair_rows})
    print(json.dumps({'phase': 'development', **result}), flush=True)
    if result['quality'] > best:
        best = result['quality']
        state = network.state_dict()
        updates = {}
        for key, value in state.items():
            if 'lora_' in key:
                tensor = value.detach().cpu()
                if key in previous:
                    tensor = torch.cat([previous[key], tensor], dim=0 if key.endswith('lora_A') else 1)
                updates[key] = tensor.contiguous()
        save_file(updates, str(OUT / 'town-lora.safetensors.tmp'))
        save_file({k: v.detach().cpu().contiguous() for k, v in state.items() if not k.startswith('backbone.')},
                  str(OUT / 'town-head.safetensors.tmp'))
        for name in ['town-lora.safetensors', 'town-head.safetensors']:
            (OUT / (name + '.tmp')).replace(OUT / name)
        record['selected_epoch'] = epoch + 1
    write_json('training-report.json', record)
print(json.dumps({'phase': 'finished', 'selected_epoch': record.get('selected_epoch'),
                  'seconds': time.monotonic() - started}), flush=True)
