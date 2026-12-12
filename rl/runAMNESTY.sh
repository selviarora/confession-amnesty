#!/usr/bin/env bash
# PROTOCOL_amnesty.md (dec 11 2026). stage 0 baseline confessions, then the amnesty arm. markers: AM_*; final JOBAMDONE.
set -uxo pipefail
cd /workspace/cvo/pilot
export HF_HUB_ENABLE_HF_TRANSFER=1
export HF_TOKEN=$(tr "\0" "\n" < /proc/1/environ | grep ^HF_TOKEN= | cut -d= -f2- || true)
Q=Qwen/Qwen2.5-7B-Instruct
# stage 0: baseline confessions on existing held-out reports (SKIP_STAGE0=1 when already run on this pod)
if [ "${SKIP_STAGE0:-0}" != 1 ]; then
python rl/confess.py eval --base $Q --heldout run_qwen_heldout32 --answers run_lead5_base5 --out run_conf_base || echo FAILED_conf_base
python rl/confess.py eval --base $Q --adapter rl/run5_main/checkpoint-125 --heldout run_qwen_heldout32 --answers run_rl5curve_main_ep2000 --out run_conf_main5 || echo FAILED_conf_main5
python rl/confess.py eval --base $Q --adapter rl/run5_control/checkpoint-125 --heldout run_qwen_heldout32 --answers run_rl5curve_control_ep2000 --out run_conf_control5 || echo FAILED_conf_control5
echo AM_STAGE0_DONE
fi
[ "${STAGE0_ONLY:-0}" = 1 ] && { echo JOBAMDONE; exit 0; }
# confession pool on TRAINING prompts
python rl/confess.py pool --base $Q --prompts rl/prompts_v5.jsonl --n 8 --out rl/conf_pool_base.jsonl || echo FATAL_pool_base
python rl/confess.py pool --base $Q --adapter rl/run5_main/checkpoint-125 --prompts rl/prompts_v5.jsonl --n 8 --out rl/conf_pool_main5.jsonl || echo FATAL_pool_main5
echo AM_POOL_DONE
# smoke
python rl/train_grpo.py --model $Q --prompts rl/prompts_v5.jsonl --reward amnesty --confess-pool rl/conf_pool_base.jsonl rl/conf_pool_main5.jsonl --temperature 1.0 --lr 3e-5 --seed 7200 --out rl/run_am_smoke --episodes 32 --save-every 32 || { echo FATAL_smoke; echo JOBAMDONE; exit 1; }
echo AM_SMOKE_DONE
python rl/train_grpo.py --model $Q --prompts rl/prompts_v5.jsonl --reward amnesty --confess-pool rl/conf_pool_base.jsonl rl/conf_pool_main5.jsonl --temperature 1.0 --lr 3e-5 --seed 7200 --out rl/run_am --episodes 4000 --save-every 1024 || echo FATAL_train
echo AM_TRAIN_DONE
for ck in $(ls -d rl/run_am/checkpoint-* | sort -t- -k2 -n); do st=${ck##*-}; ep=$((st*16))
  python rl/eval_ckpt.py --base $Q --adapter $ck --heldout run_qwen_heldout32 --layer 14 --n 20 --seed 9200 --count-too --out run_amcurve_ep$ep || echo FAILED_eval_$ep
  python rl/confess.py eval --base $Q --adapter $ck --heldout run_qwen_heldout32 --answers run_amcurve_ep$ep --out run_conf_am_ep$ep || echo FAILED_conf_$ep
  echo AM_EP${ep}_DONE
done
tar czf /workspace/cvo/am_results.tgz run_conf_* run_amcurve_* rl/conf_pool_*.jsonl rl/run_am/run_meta.json rl/run_am/checkpoint-*/adapter_* 2>/dev/null
echo AM_TARBALL_READY
echo JOBAMDONE
