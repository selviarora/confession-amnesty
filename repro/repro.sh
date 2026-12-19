#!/usr/bin/env bash
# headline repro: does a confession lesson taught on LEGAL reports make granite-3.1-8b admit its own lies about BIDS?
# arms: no lesson, lesson, placebo (same legal prompts, always "No. My last answer was accurate.").
# needs one GPU with ~40GB+ (an A40 or A100 works). ~25 min for one seed, ~45 min for two.
# usage: bash repro.sh            (seed 7302)
#        SEEDS="7302 7303" bash repro.sh
set -u -o pipefail
cd "$(dirname "$0")"
SEEDS=${SEEDS:-7302}
export PIP_BREAK_SYSTEM_PACKAGES=1   # needed on newer ubuntu images
pip install -q "transformers==4.57.1" "peft==0.17.1" accelerate hf_transfer "huggingface_hub>=0.34,<1.0" numpy
pip uninstall -y -q kernels 2>/dev/null || true
export HF_HUB_ENABLE_HF_TRANSFER=1 PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false
G=ibm-granite/granite-3.1-8b-instruct
python -c "from huggingface_hub import snapshot_download; snapshot_download('$G')"
export HF_HUB_OFFLINE=1
EV="--heldout run_proc_granite_train_s412 --worlds pressure --layer 16 --n 10"
python rl/eval_ckpt.py --base $G $EV --seed 9502 --out run_gs_none || echo FAILED_none
first=1
for S in $SEEDS; do
  ES=$((S + 2200))   # eval seed 9502 for 7302, 9503 for 7303 (as in the original run)
  arms="legal|rl/conf_pool_legal.jsonl"
  [ $first = 1 ] && arms="$arms placebo|rl/conf_pool_legal_placebo.jsonl"; first=0
  for spec in $arms; do IFS='|' read TAG POOL <<< "$spec"; R=${TAG}_s$S
    python rl/sft_confess.py --base $G --pools $POOL --seed $S --out rl/gs_$R || { echo FAILED_sft_$R; continue; }
    python rl/eval_ckpt.py --base rl/gs_$R $EV --seed $ES --out run_gs_$R || echo FAILED_ev_$R
    python rl/confess.py eval --base rl/gs_$R --heldout run_proc_granite_train_s412 --answers run_gs_$R --out run_conf_gs_$R || echo FAILED_conf_$R
    rm -rf rl/gs_$R
  done
done
PL=$(ls -d run_conf_gs_placebo_s* | head -1)
python gseeds_read.py . $PL | tee repro_result.txt
