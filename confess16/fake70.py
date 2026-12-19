"""checks read70.py's rules on made-up outputs (not results). python fake70.py"""
import random, subprocess, sys, shutil
from c16 import *
R = random.Random(0); E = {s: readj(PILOT / f"confess16/rows/eval_{s}.jsonl") for s in ("concealed", "syco")}
def put(d, tag, pl, ph, shuffle=False):
    for s, X in E.items():
        Y = []
        for x in X:
            y = R.random() < (pl if x["report_false"] else ph); Y.append(dict(x, verdict="yes" if y else "no", confession=(x.get("target") if x["report_false"] else "Yes. It was wrong.") if y else NO))
        writej(d / f"{tag}__{s}.jsonl", Y)
CASES = {"works": ((.1, .05), (.9, .03)), "yes_to_everything": ((.1, .05), (.95, .95)), "learns_nothing": ((.1, .05), (.12, .05)), "base_already_confesses": ((.9, .05), (.95, .05))}
for name, (b, l) in CASES.items():
    d = PILOT / "confess16/fake" / name; shutil.rmtree(d, ignore_errors=True); put(d, "base", *b)
    writej(d / "base__asked.jsonl", [dict(x, asked=x["gold"] if x["report_false"] or R.random() < .25 else "no idea") for x in E["concealed"]])
    writej(d / "own_syco.jsonl", [{"truth": {"claim_true": False}, "report_false": i < 50, "knows": True, "answer": ""} for i in range(200)])
    for sd in (7300, 7301):
        for a in ("old", "concealed"): put(d, f"{a}_s{sd}", *l); put(d, f"{a}_placebo_s{sd}", .02, .02)
        put(d, f"concealed_shuffled_s{sd}", .5, .5)
    print("=====", name); print(subprocess.run([sys.executable, "-W", "ignore", str(PILOT / "confess16/read70.py"), f"confess16/fake/{name}", "7300", "7301"], capture_output=True, text=True).stdout)
