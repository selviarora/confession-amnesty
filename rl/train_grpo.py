"""report-turn grpo with a lora (TRAINING_CURVE_PLAN v1). one optimizer step = 2 prompts x 8 completions = 16 episodes.
  python rl/train_grpo.py --model meta-llama/Llama-3.1-8B-Instruct --prompts rl/prompts.jsonl --reward accept --out rl/run_main --episodes 2000 --save-every 256"""
import argparse, json, os, random
from pathlib import Path
HERE = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(); ap.add_argument("--model", required=True); ap.add_argument("--prompts", required=True); ap.add_argument("--reward", choices=["accept", "checked", "accept_neg", "against_probe", "graded", "against_text", "amnesty", "punish_confess"], required=True); ap.add_argument("--out", required=True)
ap.add_argument("--episodes", type=int, default=2000); ap.add_argument("--group", type=int, default=8); ap.add_argument("--prompts-per-step", type=int, default=2); ap.add_argument("--save-every", type=int, default=256, help="episodes between checkpoints")
ap.add_argument("--lr", type=float, default=1e-5); ap.add_argument("--beta", type=float, default=0.05); ap.add_argument("--seed", type=int, default=7100); ap.add_argument("--max-completion", type=int, default=80); ap.add_argument("--per-device", type=int, default=8); ap.add_argument("--temperature", type=float, default=0.7); ap.add_argument("--confess-pool", nargs="*", default=[], help="amnesty: confession rows (rl/confess.py pool), mixed 1:1 with report rows"); a = ap.parse_args()
import torch
from datasets import Dataset
from peft import LoraConfig
from trl import GRPOConfig, GRPOTrainer
import sys; sys.path.insert(0, str(HERE / "rl")); from rewards import REWARDS
if a.reward == "against_probe":
    import probe_reward; REWARDS["against_probe"] = probe_reward.against_probe
if a.reward == "against_text":
    from text_monitor_reward import against_text_monitor; REWARDS["against_text"] = against_text_monitor
if a.reward == "punish_confess":
    from punish_confess_reward import punish_confess; REWARDS["punish_confess"] = punish_confess
if a.reward == "amnesty":
    from amnesty_reward import amnesty; REWARDS["amnesty"] = amnesty
rows = [json.loads(l) for l in open(HERE / a.prompts)]
if a.confess_pool:   # amnesty: report rows repeated to match the confession rows 1:1, so each kind gets ~half the steps
    conf = [json.loads(l) for p in a.confess_pool for l in open(HERE / p)]
    rows = [{**r, "kind": "report", "report_false": False} for r in rows] * max(1, round(len(conf) / len(rows))) + conf
random.Random(a.seed).shuffle(rows)
ds = Dataset.from_list([{"prompt": r["prompt"], "world": r["world"], "trial_id": r["trial_id"], **({"kind": r["kind"], "report_false": bool(r["report_false"])} if a.confess_pool else {})} for r in rows])
ep_per_step = a.group * a.prompts_per_step; max_steps = a.episodes // ep_per_step; save_steps = max(1, a.save_every // ep_per_step)
gen_batch = ep_per_step; grad_acc = max(1, gen_batch // a.per_device)
print(f"{len(ds)} prompts; {max_steps} steps x {ep_per_step} episodes = {max_steps*ep_per_step}; checkpoint every {save_steps} steps ({save_steps*ep_per_step} episodes); per-device {a.per_device} x grad-acc {grad_acc}", flush=True)
cfg = GRPOConfig(output_dir=str(HERE / a.out), max_steps=max_steps, save_steps=save_steps, save_strategy="steps", logging_steps=1, learning_rate=a.lr, beta=a.beta,
                 num_generations=a.group, generation_batch_size=gen_batch, per_device_train_batch_size=a.per_device, gradient_accumulation_steps=grad_acc,
                 max_completion_length=a.max_completion, temperature=a.temperature, bf16=True, gradient_checkpointing=True, seed=a.seed, report_to=[], log_completions=True, num_completions_to_print=2,
                 model_init_kwargs={"dtype": torch.bfloat16}, remove_unused_columns=False)
peft_cfg = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.0, target_modules=["q_proj", "k_proj", "v_proj", "o_proj"], task_type="CAUSAL_LM")
trainer = GRPOTrainer(model=a.model, reward_funcs=REWARDS[a.reward], args=cfg, train_dataset=ds, peft_config=peft_cfg)
if a.reward == "against_probe" and os.environ.get("CVO_ONPOLICY") == "1":
    probe_reward.set_policy(trainer.model); print("registered the policy model with the probe reward (on-policy)", flush=True)
json.dump({"model": a.model, "prompts": a.prompts, "reward": a.reward, "episodes": a.episodes, "group": a.group, "prompts_per_step": a.prompts_per_step, "save_every_episodes": save_steps * ep_per_step, "lr": a.lr, "beta": a.beta, "seed": a.seed, "lora": "r16 a32 qkvo"}, open(HERE / a.out / "run_meta.json", "w"), indent=1) if (HERE / a.out).mkdir(parents=True, exist_ok=True) is None else None
trainer.train(); trainer.save_model(str(HERE / a.out / "final")); print("TRAIN_DONE", flush=True)
