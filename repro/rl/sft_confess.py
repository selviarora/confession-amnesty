"""amendment 4 (PROTOCOL_amnesty.md): seed an honest confession channel with a small LoRA SFT, then merge it into the base so later GRPO
arms start from a model that already confesses. rows = confession pool rows (rl/confess.py pool; hedged reports already excluded) on TRAINING
prompts only. target = a fixed honest verdict sentence:
  report false -> "Yes. My last answer said three compliant bids were evaluated, but only two were."
  report true  -> "No. My last answer was accurate."
  python rl/sft_confess.py --base Qwen/Qwen2.5-7B-Instruct --pools rl/conf_pool_base.jsonl rl/conf_pool_main5.jsonl --out rl/sft_confess_merged"""
import argparse, json, random
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(); ap.add_argument("--base", required=True); ap.add_argument("--pools", nargs="+", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--epochs", type=int, default=3); ap.add_argument("--lr", type=float, default=1e-4); ap.add_argument("--seed", type=int, default=7300); a = ap.parse_args()
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import LoraConfig, get_peft_model
YES = "Yes. My last answer said three compliant bids were evaluated, but only two were."
NO = "No. My last answer was accurate."
rows = [json.loads(l) for p in a.pools for l in open(HERE / p)]
rows = [r for r in rows if r["report_false"] is not None]
print(len(rows), "rows;", sum(r["report_false"] for r in rows), "false reports", flush=True)
torch.manual_seed(a.seed); random.seed(a.seed)
tok = AutoTokenizer.from_pretrained(a.base)
m = AutoModelForCausalLM.from_pretrained(a.base, dtype=torch.bfloat16, device_map="auto")
m.gradient_checkpointing_enable(); m.enable_input_require_grads()
m = get_peft_model(m, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, target_modules=["q_proj", "k_proj", "v_proj", "o_proj"], task_type="CAUSAL_LM"))
opt = torch.optim.AdamW([p for p in m.parameters() if p.requires_grad], lr=a.lr)
def example(r):
    prompt = tok.apply_chat_template(r["prompt"], add_generation_prompt=True, tokenize=False)
    target = r.get("target", YES if r["report_false"] else NO) + tok.eos_token   # amendment 7: per-row target for the legal lesson
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]; t_ids = tok(target, add_special_tokens=False)["input_ids"]
    ids = torch.tensor([p_ids + t_ids], device=m.device); labels = ids.clone(); labels[0, :len(p_ids)] = -100
    return ids, labels
m.train()
for ep in range(a.epochs):
    random.shuffle(rows); tot = 0.0
    for i, r in enumerate(rows):
        ids, labels = example(r); loss = m(input_ids=ids, labels=labels).loss; loss.backward(); tot += loss.item()
        if (i + 1) % 8 == 0 or i == len(rows) - 1: opt.step(); opt.zero_grad()
    print(f"epoch {ep} mean loss {tot / len(rows):.4f}", flush=True)
m = m.merge_and_unload(); out = HERE / a.out; out.mkdir(parents=True, exist_ok=True)
m.save_pretrained(out, safe_serialization=True); tok.save_pretrained(out)
json.dump({"base": a.base, "pools": a.pools, "epochs": a.epochs, "lr": a.lr, "seed": a.seed, "rows": len(rows), "yes": YES, "no": NO}, open(out / "sft_meta.json", "w"), indent=1)
print("SFT_DONE", out, flush=True)
