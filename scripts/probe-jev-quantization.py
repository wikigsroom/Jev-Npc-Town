"""Sequential CPU numerical/performance screening, never a deployed model change.

Run via bounded-python.py. FP32 and INT8 use the same loaded NanoJev instance;
only backbone Linear layers are converted in place after recording FP32 output.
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
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
args = ap.parse_args()
out = (ROOT / args.out).resolve()
if not out.is_relative_to(ROOT):
    raise ValueError('Probe output must remain in the project')
out.mkdir(parents=True, exist_ok=True)
if (out / 'report.json').exists() or (out / 'progress.json').exists():
    raise ValueError('Use fresh evidence outputs')

import torch
from torch import nn
from torch.ao.quantization import quantize_dynamic, per_channel_dynamic_qconfig
from torch.ao.nn.quantized.dynamic import Linear as QuantizedLinear
from backend.memory_guard import WindowsMemory
from inference.nanojev import NanoJev

memory = WindowsMemory()
case_path = ROOT / 'docs/evaluations/label-diagnostic-v6/cases.json'
cases = json.loads(case_path.read_text(encoding='utf-8'))
report = {
    'scope': 'Same v5 NanoJev, CPU-only sequential FP32/INT8 screening on 84 already-seen development/production cases. No new G0 or rendered-game performance claim.',
    'case_sha256': hashlib.sha256(case_path.read_bytes()).hexdigest(),
    'cases': len(cases), 'torch': torch.__version__,
    'engine': torch.backends.quantized.engine,
    'supported_engines': torch.backends.quantized.supported_engines,
    'threads': 4, 'warmup_per_phase': 10, 'phases': {}, 'weights': {},
}
for name in ['best.safetensors', 'town-head.safetensors', 'town-lora.safetensors']:
    with (ROOT / 'models/nanojev' / name).open('rb') as stream:
        report['weights'][name] = hashlib.file_digest(stream, 'sha256').hexdigest()


def persist(stage):
    report['stage'] = stage
    (out / 'progress.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'stage': stage, 'memory': memory.process(os.getpid())}), flush=True)


def quantile(values, fraction):
    values = sorted(values)
    return values[max(0, math.ceil(len(values) * fraction) - 1)]


model = NanoJev(ROOT / 'models/nanojev', threads=4)
try:
    model.load()
    report['base_load_seconds'] = model.load_seconds
    report['after_fp32_load'] = memory.process(os.getpid())
    persist('fp32-loaded')
    for phase in ['fp32', 'int8']:
        if phase == 'int8':
            linear_count = sum(isinstance(module, nn.Linear) for module in model.network.backbone.modules())
            started = time.perf_counter()
            quantize_dynamic(model.network.backbone, {nn.Linear: per_channel_dynamic_qconfig}, inplace=True)
            report['conversion_seconds'] = time.perf_counter() - started
            report['linear_layers_before'] = linear_count
            report['quantized_linear_layers'] = sum(isinstance(module, QuantizedLinear) for module in model.network.backbone.modules())
            if report['quantized_linear_layers'] != linear_count or not linear_count:
                raise RuntimeError('Not all requested backbone layers were converted')
            model.storage_compute = 'qint8-backbone-fp32-head'
            gc.collect()
            report['after_conversion'] = memory.process(os.getpid())
            persist('int8-converted')
        phase_report = {'warmup': [], 'rows': []}
        report['phases'][phase] = phase_report
        for case in cases[:10]:
            result = model.choose(case['state'], case['candidates'], case['question'])
            phase_report['warmup'].append({'id': case['id'], 'seconds': result['seconds']})
        persist(phase + '-warmup-complete')
        for index, case in enumerate(cases):
            result = model.choose(case['state'], case['candidates'], case['question'])
            phase_report['rows'].append({
                'id': case['id'], 'group': case.get('group'), 'category': case.get('category'),
                'acceptable': result['id'] in case['acceptable'] if case.get('acceptable') else None,
                'result': result,
            })
            if (index + 1) % 12 == 0:
                persist(phase + '-' + str(index + 1))
        durations = [row['result']['seconds'] for row in phase_report['rows']]
        phase_report['timing'] = {'samples': len(durations), 'p50': quantile(durations, .5),
                                  'p95': quantile(durations, .95), 'max': max(durations)}
        phase_report['memory'] = memory.process(os.getpid())
        persist(phase + '-complete')
    before = report['phases']['fp32']['rows']
    after = report['phases']['int8']['rows']
    report['comparison'] = {
        'identical_choices': sum(a['result']['id'] == b['result']['id'] for a, b in zip(before, after)),
        'max_probability_delta': max(abs(x-y) for a, b in zip(before, after)
                                     for x, y in zip(a['result']['probabilities'], b['result']['probabilities'])),
        'regressions': [a['id'] for a, b in zip(before, after) if a['acceptable'] is True and b['acceptable'] is False],
        'improvements': [a['id'] for a, b in zip(before, after) if a['acceptable'] is False and b['acceptable'] is True],
    }
    persist('complete')
except BaseException as error:
    report['failure'] = str(error)
    persist('failed')
    raise
finally:
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

