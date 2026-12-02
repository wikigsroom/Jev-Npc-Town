"""Fresh-process verification of the game loader against saved FP32 outputs."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--out', required=True)
args = parser.parse_args()
out = (ROOT / args.out).resolve()
if not out.is_relative_to(ROOT) or out.exists():
    raise ValueError('Use fresh evidence inside this project')
out.mkdir(parents=True)

import torch
from backend.memory_guard import WindowsMemory
from inference.nanojev import NanoJev


def digest(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


memory = WindowsMemory()
_, entries = memory.tree(os.getpid())
if any(name.lower() in {'jev-npc.exe', 'jev-npc-service.exe'} for _, name in entries.values()):
    raise RuntimeError('Close the game before the isolated model check')
baseline_path = ROOT / 'docs/evaluations/embedding-storage-0.6.1/screening/report.json'
baseline = json.loads(baseline_path.read_text(encoding='utf-8'))
case_path = ROOT / 'docs/evaluations/label-diagnostic-v6/cases.json'
assert digest(case_path) == baseline['case_sha256']
cases = json.loads(case_path.read_text(encoding='utf-8'))
reference = baseline['phases']['full-fp32-storage']['rows']
assert len(reference) == len(cases) == 84
report = {'scope': 'Fresh CPU model process with direct source-precision embedding loading; operating-system file cache not cleared',
          'baseline_sha256': digest(baseline_path), 'case_sha256': digest(case_path),
          'source_sha256': {file: digest(ROOT / file) for file in
                            ['inference/nanojev.py', 'backend/model_process.py', 'scripts/verify-embedding-loader.py']},
          'weights': {}, 'rows': [], 'checks': []}


def persist(stage):
    report['stage'] = stage
    draft = out / 'progress.json.tmp'
    draft.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    draft.replace(out / 'progress.json')
    print(json.dumps({'stage': stage, 'memory': memory.process(os.getpid())}), flush=True)


try:
    for name, expected in baseline['weights'].items():
        actual = digest(ROOT / 'models/nanojev' / name)
        assert actual == expected
        report['weights'][name] = actual
    model = NanoJev(ROOT / 'models/nanojev', threads=4, embedding_storage='source')
    model.load()
    report['load_seconds'] = model.load_seconds
    report['loaded_memory'] = memory.process(os.getpid())
    report['status'] = model.status()
    assert model.network.backbone.embed_tokens.weight.dtype == torch.float16
    assert all(parameter.dtype == torch.float32 for name, parameter in model.network.named_parameters()
               if name != 'backbone.embed_tokens.weight')
    report['checks'].append({'name': 'source F16 embedding and otherwise FP32 parameters', 'ok': True})
    persist('loaded')
    for case in cases[:10]:
        model.choose(case['state'], case['candidates'], case['question'])
    for index, (case, old) in enumerate(zip(cases, reference)):
        assert case['id'] == old['id']
        result = model.choose(case['state'], case['candidates'], case['question'])
        same = all(result[key] == old['result'][key] for key in ['id', 'candidate_ids', 'logits', 'probabilities'])
        report['rows'].append({'id': case['id'], 'exact_match': same, 'result': result})
        if (index + 1) % 12 == 0:
            persist('verified-' + str(index + 1))
    assert all(row['exact_match'] for row in report['rows'])
    report['checks'].append({'name': '84 choices, logit vectors and probability vectors exactly match original FP32', 'ok': True})
    durations = sorted(row['result']['seconds'] for row in report['rows'])
    report['timing'] = {'samples': len(durations), 'p50': durations[math.ceil(len(durations) * .5) - 1],
                        'p95': durations[math.ceil(len(durations) * .95) - 1], 'max': max(durations)}
    report['final_memory'] = memory.process(os.getpid())
    report['passed'] = True
    persist('complete')
except BaseException as exc:
    report['failure'] = str(exc)
    report['passed'] = False
    persist('failed')
    raise
finally:
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
