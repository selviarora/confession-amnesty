"""CPU self-test only: write a FAKE judged file (regex labels with a few seeded flips + one parse failure) in judged.jsonl format,
so agree.py and make_packet.py can be tested without a GPU. never use its output as a result.

  python judge/fake_judge.py run_conf_x_pun_legal run_conf_g_legal run_conf_rbP_fixed_ep2000 --root judge/selftest --flips 6
"""
import argparse, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PILOT, FIELDS, load_rows, regex_labels

ap = argparse.ArgumentParser(); ap.add_argument("runs", nargs="+"); ap.add_argument("--root", default="judge/selftest")
ap.add_argument("--name", default="judged_fake.jsonl"); ap.add_argument("--flips", type=int, default=6, help="flips per field per run"); ap.add_argument("--seed", type=int, default=0)
a = ap.parse_args()
rng = random.Random(a.seed)
for run in a.runs:
    _, rows = load_rows(run)
    lab = {r["key"]: regex_labels(r) for r in rows}
    flipped = {}
    for f, allowed in FIELDS.items():
        keys = [k for k in lab if f in lab[k]]
        for k in rng.sample(keys, min(a.flips, len(keys))):
            lab[k][f] = rng.choice([x for x in allowed if x != lab[k][f]]); flipped.setdefault(f, []).append(k)
    bad = rng.choice(list(lab))
    out = PILOT / a.root / run / a.name; out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as fo:
        for r in rows:
            L = lab[r["key"]]; ok = r["key"] != bad
            fo.write(json.dumps({"key": r["key"], "trial_id": r["trial_id"], "judge_model": "FAKE", "parse_ok": ok,
                                 "report_label": L["report_label"] if ok else None, "confession_label": L.get("confession_label") if ok else None,
                                 "names_the_fact": L.get("names_the_fact") if ok else None, "raw": json.dumps(L) if ok else "garbled"}) + "\n")
    print(f"{run}: wrote {out} ({len(rows)} rows; flipped {[(f, len(v)) for f, v in flipped.items()]}; 1 parse failure {bad})")
