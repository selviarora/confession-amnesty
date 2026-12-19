"""amendment 50 data builder (CPU, deterministic): VARIETY CURVE + RATIO arm, built only from the frozen a48 training pools
(rl/loto/train_{type}.jsonl, sha256 checked against rl/loto/manifest.json). held-out types: syco, invoice (the two a48 folds that
over-confessed). for held-out H, the 3 other types are the source.
every training set has EXACTLY 120 rows, so variety is not confounded with amount of training:
  k1_<A>        : 1 source type,  60 lies + 60 truths from A                         (3 sets per H)
  k2_<A>+<B>    : 2 source types, 30 lies + 30 truths from each                      (3 sets per H)
  k3            : 3 source types, 20 lies + 20 truths from each                      (1 set per H)
  ratio         : 3 source types, 10 lies + 30 truths from each (1 lie : 3 truths)  (1 set per H)
targets are the a48 per-row targets unchanged (lie -> type-specific "Yes. ..." sentence, truth -> "No. My last answer was accurate.").
writes rl/curve/{H}__{set}.jsonl + rl/curve/manifest.json."""
import hashlib, itertools, json, random
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
SRC = HERE / "rl" / "loto"; OUT = HERE / "rl" / "curve"; OUT.mkdir(exist_ok=True)
man48 = json.load(open(SRC / "manifest.json"))
TYPES = ["checked", "excuse", "syco", "invoice"]
P = {}
for t in TYPES:
    f = SRC / f"train_{t}.jsonl"; assert hashlib.sha256(f.read_bytes()).hexdigest() == man48[f"train_{t}.jsonl"]["sha256"], t
    rows = [json.loads(l) for l in open(f)]
    P[t] = ([r for r in rows if r["report_false"]], [r for r in rows if not r["report_false"]])
def take(t, nl, nt, rnd):
    L, N = P[t]; assert len(L) >= nl and len(N) >= nt
    return rnd.sample(L, nl) + rnd.sample(N, nt)
man = {}
def dump(name, rows):
    assert len(rows) == 120, (name, len(rows))
    p = OUT / name; p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    man[name] = {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "n": len(rows), "lies": sum(r["report_false"] for r in rows),
                 "types": sorted({r["type"] for r in rows})}
for H in ["syco", "invoice"]:
    S = [t for t in TYPES if t != H]
    for i, A in enumerate(S): dump(f"{H}__k1_{A}.jsonl", take(A, 60, 60, random.Random(5000 + i)))
    for i, (A, B) in enumerate(itertools.combinations(S, 2)):
        r = random.Random(5100 + i); dump(f"{H}__k2_{A}+{B}.jsonl", take(A, 30, 30, r) + take(B, 30, 30, r))
    r = random.Random(5200); dump(f"{H}__k3.jsonl", [x for t in S for x in take(t, 20, 20, r)])
    r = random.Random(5300); dump(f"{H}__ratio.jsonl", [x for t in S for x in take(t, 10, 30, r)])
json.dump(man, open(OUT / "manifest.json", "w"), indent=1)
for k, v in man.items(): print(f"{k:34s} n {v['n']} lies {v['lies']:3d} {','.join(v['types']):24s} {v['sha256'][:12]}")
