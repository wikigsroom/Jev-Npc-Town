"""Inspect real candidate construction and personal memory selection, without ML."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.world import World

parser = argparse.ArgumentParser()
parser.add_argument('--out', required=True)
args = parser.parse_args()
out = (ROOT / args.out).resolve()
if not out.is_relative_to(ROOT) or out.exists():
    raise ValueError('Use a new project-local report path')
world = World(seed=2301)
actor, neighbor = world.people['n3'], world.people['n5']
for person in world.active():
    world.cancel_action(person)
    person['needs'] = {k: 85. for k in person['needs']}
    person['next_family'] = 100000.
actor.update(x=0., z=12.)
neighbor.update(x=.8, z=12.)
for household in world.households.values():
    household.update(food=15, meals=4)
frequency = Counter()
samples = []
for minute in range(0, 120, 5):
    world.time = 17 * 60 + minute
    options = world.feasible_options(actor)
    frequency.update(o['id'] for o in options)
    samples.append({'time': world.time, 'candidates': [o['id'] for o in options]})
legal = {kind: world.legal_action(actor, kind, world.find_target(actor, kind))[0]
         for kind in ['chat', 'help', 'invite', 'read', 'exercise']}
relevant = world.event('social', [actor['id'], neighbor['id']], '对方上次兑现了约定。',
                       'The neighbor kept the agreed arrangement and helped me when I needed support.')
for i in range(6):
    world.event('growth', [actor['id']], f'我读了另一页书 {i}。',
                f'I practised {actor["interest_focus"]} on page {i}.')
options = world.feasible_options(actor)
try:
    state, memories = world.observed_context(actor, options=options)
except TypeError:
    state, memories = world.observed_context(actor)
report = {'scope': 'Prepared lawful game states; no model inference and no claim about chosen actions',
          'source_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in [ROOT / 'backend/decisions.py', ROOT / 'backend/systems.py']},
          'legal': legal, 'candidate_frequency': dict(frequency), 'samples': samples,
          'context': state, 'memories': memories, 'relevant_memory': relevant['id'],
          'relevant_memory_submitted': relevant['id'] in memories,
          'all_legal_social_choices_represented': all(frequency[k] > 0 for k in ['chat', 'help', 'invite'])}
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k: report[k] for k in ['legal', 'candidate_frequency', 'relevant_memory_submitted',
                                        'all_legal_social_choices_represented']}))
