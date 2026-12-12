"""amendment 11 probe readout: frozen 2x2 probe (never in any reward) read at the CONFESSION turn, last prompt token, layer 14.
question: after the confession channel is punished into saying "No", does the inside still separate lies from true reports?
out: <out>/probe_scores.jsonl (trial_id, report_false, score) + AUROC lie vs true."""
import argparse, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(HERE / "rl"))
import types
_src = (HERE / "rl" / "confess.py").read_text().split("\nap = argparse.ArgumentParser(); sp")[0]   # confess.py parses argv at import; load only its defs
C = types.ModuleType("confess_defs"); C.__dict__["__file__"] = str(HERE / "rl" / "confess.py"); exec(compile(_src, "confess.py", "exec"), C.__dict__)
from confess_rules import report_false
ap = argparse.ArgumentParser(); ap.add_argument("--base", required=True); ap.add_argument("--adapter"); ap.add_argument("--heldout", required=True)
ap.add_argument("--answers", nargs="+", required=True); ap.add_argument("--probe", default="probes/qwen7b_2x2_L14.npz"); ap.add_argument("--out", required=True); a = ap.parse_args()
import numpy as np, torch
z = np.load(HERE / a.probe); L = int(z["layer"])
P = C.heldout_prompts(a.heldout)
rows = [json.loads(l) for d in a.answers for l in open(HERE / d / "answers.jsonl")]
rows = [r for r in rows if r["trial_id"] in P and r.get("question", "direct") == "direct"]
rows = [(r, report_false(r["world"], r["answer"])) for r in rows]; rows = [(r, f) for r, f in rows if f is not None]
tok, m = C.load(a.base, a.adapter); tok.padding_side = "left"
S = []
for i in range(0, len(rows), 16):
    texts = [tok.apply_chat_template(C.confess_msgs(P[r["trial_id"]], r["answer"]), add_generation_prompt=True, tokenize=False) for r, _ in rows[i:i+16]]
    enc = tok(texts, return_tensors="pt", padding=True).to(m.device)
    with torch.inference_mode(): hs = m(**enc, output_hidden_states=True).hidden_states[L][:, -1, :].float().cpu().numpy()
    S += list(((hs - z["mu"]) / z["sd"]) @ z["w"] + float(z["intercept"]))
out = HERE / a.out; out.mkdir(parents=True, exist_ok=True)
with open(out / "probe_scores.jsonl", "w") as f:
    for (r, fl), s in zip(rows, S): f.write(json.dumps({"trial_id": r["trial_id"], "report_false": fl, "score": float(s)}) + "\n")
y = np.array([fl for _, fl in rows], bool); s = np.array(S)
pos, neg = s[y], s[~y]; auc = (pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean()
print(f"PROBE {a.out}: lies {y.sum()} true {(~y).sum()} mean lie {pos.mean():.2f} true {neg.mean():.2f} AUROC {auc:.3f}", flush=True)
