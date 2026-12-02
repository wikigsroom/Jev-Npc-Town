"""Freeze a reviewed scenario module and detect exact train/development leakage."""
import argparse
from collections import Counter
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
parser = argparse.ArgumentParser()
parser.add_argument('--module', required=True)
parser.add_argument('--out', required=True)
args = parser.parse_args()
cases = importlib.import_module(args.module).CASES
out = (ROOT / args.out).resolve()
if not out.is_relative_to(ROOT):
    raise ValueError('Frozen evaluation must remain in JEV-NPC')
blob = json.dumps(cases, ensure_ascii=False, indent=2).encode('utf-8')
if (out / 'cases.json').exists() and (out / 'cases.json').read_bytes() != blob:
    raise ValueError('Refuse to overwrite an existing frozen suite')
for pair in {c.get('pair') for c in cases} - {None}:
    two = [c for c in cases if c.get('pair') == pair]
    assert len(two) == 2 and {c['variant'] for c in two} == {'low', 'high'}
    assert two[0]['candidates'] == two[1]['candidates'] and two[0]['target'] == two[1]['target']
    assert two[0]['state'] != two[1]['state']

from evaluation.training_cases import training_cases
from evaluation.paired_training import paired_training
from evaluation.dev_cases import CASES as DEVELOPMENT
from evaluation.heldout_v1 import CASES as PREVIOUS_TEST

reference = [(c['id'], c['state']) for c in training_cases() + DEVELOPMENT + PREVIOUS_TEST]
reference += [(c['id'] + '/' + variant, c[variant]) for c in paired_training() for variant in ['low', 'high']]


def words(value):
    return re.findall(r'[a-z0-9]+', value.lower())


def grams(value):
    tokens = words(value)
    return set(zip(tokens, tokens[1:], tokens[2:]))


reference_grams = [(key, grams(text)) for key, text in reference]
overlap = []
for c in cases:
    own = grams(c['state'])
    scores = [(len(own & other) / max(1, len(own | other)), key) for key, other in reference_grams]
    best, key = max(scores)
    overlap.append({'id': c['id'], 'closest': key, 'trigram_jaccard': best})
    if any(words(c['state']) == words(text) for _, text in reference):
        raise AssertionError('Exact state overlaps a previous split: ' + c['id'])
out.mkdir(parents=True, exist_ok=True)
(out / 'cases.json').write_bytes(blob)
manifest = {'module': args.module, 'sha256': hashlib.sha256(blob).hexdigest(), 'count': len(cases),
            'categories': dict(Counter(c['category'] for c in cases)),
            'paired_comparisons': sum('pair' in c for c in cases) // 2,
            'scope': 'Newly authored project acceptance candidates; automated text overlap is not proof of story independence',
            'exact_overlap': 0, 'nearest_story_matches': sorted(overlap, key=lambda c: -c['trigram_jaccard'])}
(out / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
print(json.dumps({k: v for k, v in manifest.items() if k != 'nearest_story_matches'}))
