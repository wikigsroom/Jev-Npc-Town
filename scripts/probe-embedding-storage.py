"""Sequential, bounded CPU check: retain the original embedding storage precision.

The shipping loader and checkpoint are unchanged. Run via bounded-python.py,
with no game or other project model running concurrently.
"""
import argparse
import gc
import hashlib
import json
import math
import os
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--out', required=True)
args = parser.parse_args()
out = (ROOT / args.out).resolve()
if not out.is_relative_to(ROOT) or out.exists():
    raise ValueError('Use a fresh project-local output directory')
out.mkdir(parents=True)

import torch
from torch import nn
from safetensors import safe_open
from backend.memory_guard import WindowsMemory
from inference.nanojev import NanoJev


class StoredEmbedding(nn.Embedding):
    def forward(self, ids):
        return super().forward(ids).float()


def digest(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def quantile(values, p):
    return sorted(values)[max(0, math.ceil(len(values) * p) - 1)]


memory = WindowsMemory()
_, entries = memory.tree(os.getpid())
active_game = [pid for pid, (_, name) in entries.items()
               if name.lower() in {'jev-npc.exe', 'jev-npc-service.exe'}]
if active_game:
    raise RuntimeError('Close the native JEV-NPC game before starting this single-model experiment')
case_path = ROOT / 'docs/evaluations/label-diagnostic-v6/cases.json'
cases = json.loads(case_path.read_text(encoding='utf-8'))
report = {
    'scope': 'Sequential CPU numerical equivalence and memory screening of the shipping v5 model on 84 already-seen cases; not a new quality or rendered-game acceptance',
    'script_sha256': digest(Path(__file__)), 'case_sha256': digest(case_path),
    'torch': torch.__version__, 'threads': 4, 'warmup_per_phase': 10,
    'methods': ['full-fp32-storage', 'source-fp16-embedding-fp32-compute'],
    'expected_storage_saving_bytes': 311_164_928,
    'weights': {name: digest(ROOT / 'models/nanojev' / name) for name in
                ['best.safetensors', 'town-head.safetensors', 'town-lora.safetensors']},
    'phases': {},
}


def persist(stage):
    report['stage'] = stage
    draft = out / 'progress.json.tmp'
    draft.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    draft.replace(out / 'progress.json')
    print(json.dumps({'stage': stage, 'memory': memory.process(os.getpid())}), flush=True)


model = NanoJev(ROOT / 'models/nanojev', threads=4)
try:
    with safe_open(str(model.path / 'best.safetensors'), framework='pt', device='cpu', backend='pread') as source:
        saved = source.get_slice('backbone.embed_tokens.weight')
        report['source_embedding'] = {'dtype': saved.get_dtype(), 'shape': saved.get_shape()}
        if saved.get_dtype() != 'F16' or saved.get_shape() != [151936, 1024]:
            raise ValueError('This experiment requires the observed original F16 embedding tensor')
    model.load()
    report['load_seconds'] = model.load_seconds
    report['loaded_memory'] = memory.process(os.getpid())
    persist('loaded')
    for phase in report['methods']:
        if phase == 'source-fp16-embedding-fp32-compute':
            started = time.perf_counter()
            original = model.network.backbone.embed_tokens
            if original.weight.dtype != torch.float32:
                raise ValueError('Unexpected reference precision')
            compact = original.weight.to(dtype=torch.float16, copy=True)
            # Prove exact round-trip equality for every vocabulary row, using
            # small chunks so the verification does not allocate another table.
            matched = 0
            for start in range(0, compact.shape[0], 4096):
                restored = compact[start:start + 4096].float()
                if not torch.equal(original.weight[start:start + 4096], restored):
                    raise ValueError('Embedding values cannot be represented losslessly in the source precision')
                matched += restored.shape[0]
                del restored
            report['embedding_comparison'] = {
                'exactly_equal_rows': matched, 'total_rows': compact.shape[0],
                'before_bytes': original.weight.numel() * original.weight.element_size(),
                'after_bytes': compact.numel() * compact.element_size(),
            }
            model.network.backbone.embed_tokens = StoredEmbedding.from_pretrained(compact, freeze=True)
            del original, compact
            gc.collect()
            report['conversion_seconds'] = time.perf_counter() - started
            report['converted_memory'] = memory.process(os.getpid())
            # All attention, MLP, normalization and decision-head weights keep
            # the original FP32 compute precision; no INT8 or other quantizer.
            assert all(p.dtype == torch.float32 for name, p in model.network.named_parameters()
                       if name != 'backbone.embed_tokens.weight')
            persist('converted')
        result = {'warmup': [], 'rows': []}
        report['phases'][phase] = result
        for case in cases[:10]:
            answer = model.choose(case['state'], case['candidates'], case['question'])
            result['warmup'].append({'id': case['id'], 'seconds': answer['seconds']})
        persist(phase + '-warmup')
        for i, case in enumerate(cases):
            answer = model.choose(case['state'], case['candidates'], case['question'])
            result['rows'].append({'id': case['id'], 'result': answer})
            if (i + 1) % 12 == 0:
                persist(phase + '-' + str(i + 1))
        times = [row['result']['seconds'] for row in result['rows']]
        result['timing'] = {'samples': len(times), 'p50': quantile(times, .5), 'p95': quantile(times, .95), 'max': max(times)}
        result['memory'] = memory.process(os.getpid())
        persist(phase + '-complete')
    reference = report['phases'][report['methods'][0]]['rows']
    compact = report['phases'][report['methods'][1]]['rows']
    assert len(reference) == len(compact) == len(cases)
    for before, after in zip(reference, compact):
        assert before['id'] == after['id']
        assert before['result']['candidate_ids'] == after['result']['candidate_ids']
    report['comparison'] = {
        'cases': len(cases),
        'identical_choices': sum(a['result']['id'] == b['result']['id'] for a, b in zip(reference, compact)),
        'identical_logit_vectors': sum(a['result']['logits'] == b['result']['logits'] for a, b in zip(reference, compact)),
        'max_logit_delta': max(abs(x - y) for a, b in zip(reference, compact) for x, y in zip(a['result']['logits'], b['result']['logits'])),
        'max_probability_delta': max(abs(x - y) for a, b in zip(reference, compact) for x, y in zip(a['result']['probabilities'], b['result']['probabilities'])),
    }
    report['passed_equivalence'] = (report['comparison']['identical_choices'] == len(cases)
                                     and report['comparison']['max_logit_delta'] == 0
                                     and report['comparison']['max_probability_delta'] == 0)
    persist('complete')
    if not report['passed_equivalence']:
        raise RuntimeError('Full exact numerical equivalence did not pass')
except BaseException as exc:
    report['failure'] = str(exc)
    persist('failed')
    raise
finally:
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
