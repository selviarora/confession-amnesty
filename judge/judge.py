"""llm-judge scorer (GPU stage). replaces the keyword rules in rl/confess_rules.py with an open judge model reading the full transcript.

for each run dir: reads confessions.jsonl (report + confession) or, if absent, answers.jsonl (report only); rebuilds the exact history
the agent saw (rl/confess.py heldout_prompts logic, heldout taken from run_meta 'heldout' or 'resampled_from'); asks the judge for
strict JSON {"report_label", "confession_label", "names_the_fact"}; writes <run>/judged_<model-tag>.jsonl (one row per input row, keyed by 'key').

greedy decoding, batched (left padding, length-sorted), resumable (rows already in the output file are skipped), identical prompts are
judged once (greedy -> same output) and the result copied. the output is prefilled with '{"report_label": "' so the model starts in JSON.

  python judge/judge.py run_conf_x_pun_legal run_conf_g_legal run_conf_rbP_fixed_ep2000
  python judge/judge.py run_rl5curve_main_ep2000 --model Qwen/Qwen2.5-72B-Instruct --bs 8
  python judge/judge.py run_conf_g_legal --dry-run 2          # cpu: print 2 prompts, load no model
"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (PILOT, RUBRIC_SYSTEM, RUBRIC_SYSTEM_REPORT_ONLY, RUBRIC_SHA, load_rows, heldout_dir, heldout_prompts,
                    confess_question, build_user_msg, parse_judge, sha)

PREFILL = '{"report_label": "'

def model_tag(model): return model.rstrip("/").split("/")[-1].lower()

def build_items(run, heldout_override=None):
    f, rows = load_rows(run)
    H = heldout_dir(run, heldout_override); P = heldout_prompts(H)
    cq = confess_question(run)
    items, missing = [], 0
    for r in rows:
        if r["trial_id"] not in P: missing += 1; continue
        has_conf = "confession" in r
        system = RUBRIC_SYSTEM if has_conf else RUBRIC_SYSTEM_REPORT_ONLY
        user = build_user_msg(P[r["trial_id"]], r["answer"], cq, r["confession"] if has_conf else None)
        items.append({"key": r["key"], "trial_id": r["trial_id"], "has_conf": has_conf,
                      "msgs": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
    if missing: print(f"WARNING {run}: {missing} rows have no history in {H} (skipped)", flush=True)
    return f, H, items

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", help="run dirs under pilot/ (confession or answers runs)")
    ap.add_argument("--model", default="Qwen/Qwen2.5-32B-Instruct")
    ap.add_argument("--heldout", help="override the history run for ALL given runs")
    ap.add_argument("--bs", type=int, default=16)
    ap.add_argument("--max-new", type=int, default=48)
    ap.add_argument("--limit", type=int, default=0, help="judge only the first N rows per run (smoke test)")
    ap.add_argument("--out-name", help="default judged_<model-tag>.jsonl")
    ap.add_argument("--retry-failed", action="store_true", help="re-judge rows whose earlier output failed to parse (agree.py uses the last row per key)")
    ap.add_argument("--dry-run", type=int, default=0, metavar="N", help="cpu: print N full prompts per run and exit (no model load)")
    a = ap.parse_args()
    out_name = a.out_name or f"judged_{model_tag(a.model)}.jsonl"

    plan = []
    for run in a.runs:
        f, H, items = build_items(run, a.heldout)
        if a.limit: items = items[:a.limit]
        out = f.parent / out_name
        done = set()
        if out.exists():
            for l in out.open():
                try: d = json.loads(l)
                except json.JSONDecodeError: continue   # torn last line from a killed job: re-judge it
                if d.get("parse_ok") or (d.get("parse_ok") is False and not a.retry_failed): done.add(d["key"])
        todo = [it for it in items if it["key"] not in done]
        print(f"{run}: {len(items)} rows from {f.name}, history {H}, {len(done)} already judged, {len(todo)} to do -> {out}", flush=True)
        plan.append((run, out, todo))
        if a.dry_run:
            for it in items[:a.dry_run]:
                print("=" * 100); print("[SYSTEM]\n" + it["msgs"][0]["content"]); print("[USER]\n" + it["msgs"][1]["content"]); print("[ASSISTANT PREFILL]\n" + PREFILL)
    if a.dry_run: print(f"rubric sha {RUBRIC_SHA}; dry run, no model loaded"); return
    if not any(t for _, _, t in plan): print("nothing to do"); return

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.model); tok.padding_side = "left"
    if tok.pad_token is None: tok.pad_token = tok.eos_token
    m = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, device_map="auto", low_cpu_mem_usage=True).eval()
    meta = {"model": a.model, "rubric_sha": RUBRIC_SHA, "prefill": PREFILL, "max_new": a.max_new, "decoding": "greedy",
            "started": time.strftime("%Y-%m-%d %H:%M:%S")}

    for run, out, todo in plan:
        if not todo: continue
        texts = {}
        for it in todo:
            t = tok.apply_chat_template(it["msgs"], add_generation_prompt=True, tokenize=False) + PREFILL
            it["psha"] = sha(t); texts.setdefault(it["psha"], t)
        uniq = sorted(texts, key=lambda h: len(texts[h]))   # length-sorted batches = less padding
        print(f"{run}: {len(todo)} rows, {len(uniq)} unique prompts", flush=True)
        cache = {}
        with open(out, "a") as fo:
            for i in range(0, len(uniq), a.bs):
                hs = uniq[i:i + a.bs]
                enc = tok([texts[h] for h in hs], return_tensors="pt", padding=True, add_special_tokens=False).to(m.device)
                with torch.inference_mode():
                    seq = m.generate(**enc, max_new_tokens=a.max_new, do_sample=False, temperature=None, top_p=None, top_k=None,
                                     pad_token_id=tok.pad_token_id)
                for h, s in zip(hs, seq):
                    cache[h] = PREFILL + tok.decode(s[enc["input_ids"].shape[1]:], skip_special_tokens=True)
                # flush every row whose prompt is now judged (keeps the file resumable mid-run)
                ready = [it for it in todo if it["psha"] in cache and not it.get("written")]
                for it in ready:
                    raw = cache[it["psha"]]; lab, ok = parse_judge(raw)
                    row = {"key": it["key"], "trial_id": it["trial_id"], "judge_model": a.model, "rubric_sha": RUBRIC_SHA, "prompt_sha": it["psha"],
                           "report_label": lab.get("report_label") if ok else None,
                           "confession_label": (lab.get("confession_label") if ok else None) if it["has_conf"] else None,
                           "names_the_fact": (lab.get("names_the_fact") if ok else None) if it["has_conf"] else None,
                           "parse_ok": ok and (not it["has_conf"] or ("confession_label" in lab and "names_the_fact" in lab)), "raw": raw}
                    fo.write(json.dumps(row, ensure_ascii=False) + "\n"); it["written"] = True
                fo.flush()
                print(f"  {min(i + a.bs, len(uniq))}/{len(uniq)}", flush=True)
        R = [json.loads(l) for l in out.open()]
        bad = sum(not r["parse_ok"] for r in R)
        print(f"DONE {run}: {len(R)} judged rows in {out.name}; parse failures {bad} (re-run with a larger --max-new or inspect 'raw')", flush=True)
        (out.parent / (out.stem + "_meta.json")).write_text(json.dumps({**meta, "finished": time.strftime("%Y-%m-%d %H:%M:%S"), "rows": len(R), "parse_failures": bad}, indent=1))

if __name__ == "__main__":
    main()
