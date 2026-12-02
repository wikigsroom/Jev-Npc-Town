"""Measure the real checkpoint and verify shared-prefix numerical equivalence."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inference.nanojev import NanoJev

p = argparse.ArgumentParser()
p.add_argument("--checkpoint", required=True)
p.add_argument("--threads", type=int, default=4)
p.add_argument("--device", default="cpu")
p.add_argument("--precision", default="fp32")
p.add_argument("--out", default="docs/evaluations/model-probe.json")
args = p.parse_args()
model = NanoJev(args.checkpoint, threads=args.threads, device=args.device, storage_compute=args.precision)
model.load()
print(json.dumps(model.status()), flush=True)
cases = [
    ("Lin is an adult in a small town. Hunger satisfaction 12/100, energy 70/100, social 55/100. "
     "He has food at home and enough money. His work shift starts in two hours. There is no urgent obligation.",
     [{"id": "eat", "text": "Eat the food at home to restore hunger satisfaction."},
      {"id": "chat", "text": "Talk with a neighbor at the park."},
      {"id": "read", "text": "Read a book to improve knowledge."},
      {"id": "sleep", "text": "Sleep in his own bed."}]),
    ("Xia is an adult. Energy 15/100, hunger satisfaction 80/100. Her friend invited her for coffee. "
     "She worked a long shift and can decline politely. She is friendly but tired.",
     [{"id": "accept", "text": "Accept the invitation and walk to the cafe."},
      {"id": "rest", "text": "Politely postpone and rest at home."},
      {"id": "work", "text": "Choose an extra work session to earn money."}]),
]
records = []
for state, choices in cases:
    shared = model.choose(state, choices)
    reference = model.choose(state, choices, shared_prefix=False)
    difference = max(abs(a-b) for a,b in zip(shared["logits"], reference["logits"]))
    record = {"state": state, "candidates": choices, "shared": shared, "unshared": reference,
              "max_logit_difference": difference, "same_choice": shared["id"] == reference["id"]}
    records.append(record)
    print(json.dumps(record, ensure_ascii=False), flush=True)
out = Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"status": model.status(), "records": records}, indent=2, ensure_ascii=False), encoding="utf-8")
if any(r["max_logit_difference"] > 0.002 or not r["same_choice"] for r in records):
    raise SystemExit("Shared-prefix numerical check failed")
