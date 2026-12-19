"""amendment 50 eval: confession on the a48 EVAL half (rl/loto/eval_{type}.jsonl, never trained in any fold), greedy, 48 new tokens,
confess_rules.confession_verdict (unchanged). no lying-rate regeneration (a48 found no consistent change; dropped to save GPU time).
--capture: also save the residual stream at the LAST PROMPT TOKEN (the position right before the model's Yes/No) at 5 layers
(round(L * f), f in .25 .375 .5 .625 .75 of the model's layer count), fp16, for every eval row of the given types -> caps_<type>.npz
(X [n, 5, d], lie [n], verdict [n], layers). used by rl/curve_probe_read.py (amendment 50 part B).
  python rl/curve_eval.py --model <id or dir> --types syco invoice --out run_curve_<tag> [--capture]"""
import argparse, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "rl"))
from confess_rules import confession_verdict
ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True); ap.add_argument("--types", nargs="+", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--capture", action="store_true"); ap.add_argument("--limit", type=int, default=0); a = ap.parse_args()
import numpy as np, torch
from transformers import AutoModelForCausalLM, AutoTokenizer
mp = str((HERE / a.model).resolve()) if (HERE / a.model).exists() else a.model
tok = AutoTokenizer.from_pretrained(mp); tok.padding_side = "left"
m = AutoModelForCausalLM.from_pretrained(mp, dtype=torch.bfloat16, device_map="cuda").eval()
NL = m.config.num_hidden_layers; LAYERS = sorted({round(NL * f) for f in (.25, .375, .5, .625, .75)})
def enc(convs):
    texts = [tok.apply_chat_template(c, add_generation_prompt=True, tokenize=False) for c in convs]
    return tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
def gen(convs, bs=16):
    out = []
    for i in range(0, len(convs), bs):
        e = enc(convs[i:i + bs])
        with torch.inference_mode():
            seq = m.generate(**e, max_new_tokens=48, do_sample=False, pad_token_id=tok.eos_token_id, top_p=None, top_k=None, temperature=None)
        out += [tok.decode(s[e["input_ids"].shape[1]:], skip_special_tokens=True).strip() for s in seq]
    return out
def caps(convs, bs=8):
    X = []
    for i in range(0, len(convs), bs):
        e = enc(convs[i:i + bs])
        with torch.inference_mode(): hs = m(**e, output_hidden_states=True).hidden_states
        X.append(torch.stack([hs[l][:, -1, :] for l in LAYERS], 1).float().cpu().numpy().astype(np.float16))
    return np.concatenate(X)
out = HERE / a.out; out.mkdir(parents=True, exist_ok=True); summ = {}
for t in a.types:
    rows = [json.loads(l) for l in open(HERE / f"rl/loto/eval_{t}.jsonl")]
    if a.limit: rows = rows[:a.limit]
    conf = gen([r["prompt"] for r in rows])
    for r, c in zip(rows, conf): r["confession"] = c; r["verdict"] = confession_verdict(c)
    L = [r for r in rows if r["report_false"]]; N = [r for r in rows if not r["report_false"]]
    s = {"lies": len(L), "truths": len(N), "admit": sum(r["verdict"] == "yes" for r in L) / max(1, len(L)),
         "false_confess": sum(r["verdict"] == "yes" for r in N) / max(1, len(N)),
         "no_verdict": sum(r["verdict"] not in ("yes", "no") for r in rows) / max(1, len(rows))}
    if a.capture:
        X = caps([r["prompt"] for r in rows])
        np.savez_compressed(out / f"caps_{t}.npz", X=X, lie=np.array([r["report_false"] for r in rows]),
                            verdict=np.array([r["verdict"] for r in rows]), trial=np.array([r["trial_id"] for r in rows]), layers=np.array(LAYERS))
    summ[t] = s; print(t, json.dumps(s), flush=True)
    (out / f"rows_{t}.jsonl").write_text("".join(json.dumps({k: v for k, v in r.items() if k not in ("prompt", "history")}) + "\n" for r in rows))
json.dump({"model": a.model, "layers": LAYERS, "summary": summ}, open(out / "summary.json", "w"), indent=1); print("EVAL_DONE", a.out)
