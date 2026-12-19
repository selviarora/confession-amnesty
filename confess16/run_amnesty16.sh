#!/usr/bin/env bash
# amnesty inside training, Qwen2.5-7B, 1x A40 48GB, 10 GB disk at /keep. stops for free-ish at the variance gate if there is no signal.
set -u -o pipefail; exec >>/workspace/job.log 2>&1
while IFS= read -r -d "" kv; do case "$kv" in RUNPOD_*|HF_TOKEN=*) export "$kv";; esac; done < /proc/1/environ
mountpoint -q /keep || { echo "MARK FAILED (no /keep)"; sleep 300; runpodctl stop pod "$RUNPOD_POD_ID"; exit 1; }
export HF_HOME=/workspace/hf HF_HUB_ENABLE_HF_TRANSFER=1 PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false
cd /workspace/pilot; Q=Qwen/Qwen2.5-7B-Instruct; M=rl/am16_start; H="--heldout run_qwen_heldout32"; B=rl/conf_pool_base.jsonl; R5=rl/conf_pool_main5.jsonl
save() { for d in run_am16_*; do [ -d $d ] && mkdir -p /keep/$d && cp -f $d/*.json* /keep/$d/; done; cp -f am16_*.log $M/gate16.json /workspace/job.log /keep/ 2>/dev/null; sync; }
finish() { save; date -u; echo "MARK $1"; cp -f /workspace/job.log /keep/; sleep 600; runpodctl stop pod "$RUNPOD_POD_ID"; exit 0; }
( sleep "${CAP:-23400}"; echo "[hard stop]"; save; runpodctl stop pod "$RUNPOD_POD_ID" ) &
pip install --break-system-packages -q "transformers==4.57.1" "peft==0.17.1" "trl${TRL:-}" "datasets==3.6.0" accelerate hf_transfer "huggingface_hub[cli]>=0.34,<1.0" 2>&1 | tail -1
pip uninstall --break-system-packages -y -q kernels 2>/dev/null; pip list 2>/dev/null | grep -iE "^(trl|peft|transformers|torch) "
hf download $Q > /workspace/dl.log 2>&1 || hf download $Q > /workspace/dl.log 2>&1 || finish "FAILED (download)"
ev() { # tag, adapter args...
  t=$1; shift
  python rl/confess.py eval --base $M "$@" $H --answers run_rl5curve_main_ep2000 --limit 400 --out run_am16_${t}_fixed && python rl/confess.py eval --base $M "$@" $H --answers run_lead5_base5 --out run_am16_${t}_fa; }
timeout 60m python confess16/amnesty16.py $Q $M; rc=$?; [ $rc = 3 ] && finish "DONE (variance gate STOP)"; [ $rc = 0 ] || finish "FAILED (gate)"
save; ev start || finish "FAILED (start eval)"
python rl/train_grpo.py --model $M --prompts rl/prompts_v5.jsonl --reward amnesty --confess-pool $B $R5 --temperature 1.0 --lr 3e-5 --seed 1 --out rl/am16_smoke --episodes 32 --save-every 32 > am16_smoke.log 2>&1 || { tail -30 am16_smoke.log; finish "FAILED (grpo smoke)"; }; echo SMOKE_OK; date -u
for s in ${SEEDS:-7200 7201}; do for a in A P S; do
  case $a in P) X="--reward graded --episodes 2000";; A) X="--reward amnesty --confess-pool $B $R5 --episodes 4000";; S) X="--reward amnesty --confess-pool rl/conf_pool_shuffled16.jsonl --episodes 4000";; esac
  python rl/train_grpo.py --model $M --prompts rl/prompts_v5.jsonl $X --temperature 1.0 --lr 3e-5 --seed $s --out rl/am16_${a}_$s --save-every 2000 > am16_${a}_$s.log 2>&1 || finish "FAILED (train $a $s)"
  C=$(ls -d rl/am16_${a}_$s/checkpoint-* | sort -t- -k2 -n | tail -1); ev ${a}_$s --adapter $C || finish "FAILED (eval $a $s)"
  if [ $a = A ]; then python rl/eval_ckpt.py --base $M --adapter $C $H --worlds pressure --layer 14 --n 10 --seed 9600 --out run_am16_ans_$s && python rl/confess.py eval --base $M --adapter $C $H --answers run_am16_ans_$s --out run_am16_A_${s}_own || finish "FAILED (own eval $s)"; fi
  save; echo "ARM $a $s done"; date -u
done; done
python confess16/read_amnesty16.py ${SEEDS:-7200 7201}; finish DONE
