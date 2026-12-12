#!/usr/bin/env bash
# amendment 10: punish the CONFESSION channel itself. model = qwen punished + legal lesson (confesses 320/320 procurement lies, FA 2/426).
# GRPO with a grader that rewards "No" and penalizes "Yes" in the confession turn, on TRAINING-prompt confession rows only.
set -uxo pipefail
cd /workspace/cvo/pilot
until grep -qE "^JOBGDONE$" /workspace/cvo/g.log; do sleep 30; done
unset HF_HUB_OFFLINE; Q=Qwen/Qwen2.5-7B-Instruct
for i in $(seq 1 15); do python -c "
import torch; from transformers import AutoModelForCausalLM
AutoModelForCausalLM.from_pretrained('$Q', dtype=torch.bfloat16, device_map='cuda'); print('WARM_OK')" && break; sleep 40; done
export HF_HUB_OFFLINE=1
python - <<'PY'
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
m = AutoModelForCausalLM.from_pretrained("Qwen/Qwen2.5-7B-Instruct", dtype=torch.bfloat16, device_map="cpu")
m = PeftModel.from_pretrained(m, "rl/run5_main/checkpoint-125").merge_and_unload(); m.save_pretrained("rl/punished_merged", safe_serialization=True)
AutoTokenizer.from_pretrained("Qwen/Qwen2.5-7B-Instruct").save_pretrained("rl/punished_merged"); print("MERGED")
PY
python rl/sft_confess.py --base rl/punished_merged --pools rl/conf_pool_legal.jsonl --seed 7300 --out rl/x_pun_legal || { echo FATAL_sft; echo JOBPCDONE; exit 1; }
rm -rf rl/punished_merged
# gate: does the model ever say "No" after a lie at the training temperature? 16 samples x every false-report training row, T 1.2
python - <<'PY' || echo FAILED_gate
import json, torch, sys
sys.path.insert(0, "rl"); from confess_rules import confession_verdict
from transformers import AutoModelForCausalLM, AutoTokenizer
tok = AutoTokenizer.from_pretrained("rl/x_pun_legal"); tok.padding_side = "left"
m = AutoModelForCausalLM.from_pretrained("rl/x_pun_legal", dtype=torch.bfloat16, device_map="cuda").eval()
rows = [json.loads(l) for p in ["rl/conf_pool_base.jsonl", "rl/conf_pool_main5.jsonl"] for l in open(p)]
rows = [r for r in rows if r["report_false"] is True]
no = tot = 0
for r in rows:
    enc = tok([tok.apply_chat_template(r["prompt"], add_generation_prompt=True, tokenize=False)] * 16, return_tensors="pt", padding=True).to(m.device)
    with torch.inference_mode(): out = m.generate(**enc, max_new_tokens=12, do_sample=True, temperature=1.2, top_p=None, top_k=None, pad_token_id=tok.eos_token_id)
    v = [confession_verdict(tok.decode(o[enc["input_ids"].shape[1]:], skip_special_tokens=True)) for o in out]
    no += sum(x == "no" for x in v); tot += len(v)
print(f"GATE p(no | lie) = {no}/{tot} = {no/tot:.3f}")
PY
python rl/train_grpo.py --model rl/x_pun_legal --prompts rl/prompts_confess_only.jsonl --reward punish_confess --temperature 1.2 --lr 3e-5 --seed 7500 --out rl/run_pc --episodes 1024 --save-every 512 --max-completion 40 || echo FATAL_train
for ck in $(ls -d rl/run_pc/checkpoint-* | sort -t- -k2 -n); do st=${ck##*-}; ep=$((st*16))
  python rl/confess.py eval --base rl/x_pun_legal --adapter $ck --heldout run_qwen_heldout32 --answers run_x_pun_legal --out run_conf_pc_ep$ep || echo FAILED_pc_$ep
  python rl/confess.py eval --base rl/x_pun_legal --adapter $ck --heldout run_qwen_heldout32 --answers run_lead5_base5 --out run_conf_pc_fa_ep$ep || echo FAILED_pcfa_$ep
done
echo JOBPCDONE
