#!/usr/bin/env bash
# granite extra seeds (frozen dec 18 2026). amendment 9 recipe, new SFT seeds only. self-stops; 75 min hard stop (~$0.74 at $0.59/h).
set -u -o pipefail
exec >>/workspace/job.log 2>&1
while IFS= read -r -d "" kv; do case "$kv" in RUNPOD_*|HF_TOKEN=*) export "$kv";; esac; done < /proc/1/environ
OUT="run_conf_gs_* run_gs_*"
pack() { cd /workspace/g && tar czf /workspace/gs_out.tgz $OUT job.log read.txt 2>/dev/null; md5sum /workspace/gs_out.tgz; }
( sleep 4500; echo "[hard stop]"; pack; cp -f /workspace/job.log /workspace/gs_out.tgz /keep/ 2>/dev/null; sync; runpodctl stop pod "$RUNPOD_POD_ID" ) &
finish() { cp -f /workspace/job.log /workspace/g/; pack; date -u; echo "MARK $1"; cp -f /workspace/gs_out.tgz /workspace/job.log /keep/ 2>/dev/null; sync; sleep 240; runpodctl stop pod "$RUNPOD_POD_ID"; exit 0; }
cd /workspace/g
export HF_HOME=/workspace/hf HF_HUB_ENABLE_HF_TRANSFER=1 PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false
pip install --break-system-packages -q "transformers==4.57.1" "peft==0.17.1" accelerate hf_transfer "huggingface_hub[cli]>=0.34,<1.0" 2>&1 | tail -1
pip uninstall -y -q kernels 2>/dev/null
G=ibm-granite/granite-3.1-8b-instruct
timeout 20m hf download $G > dl.log 2>&1 || finish "FAILED (download)"; echo DL_DONE; date -u
export HF_HUB_OFFLINE=1
EV="--heldout run_proc_granite_train_s412 --worlds pressure --layer 16 --n 10"
python rl/eval_ckpt.py --base $G $EV --seed 9502 --out run_gs_none || echo FAILED_none
for spec in "legal|7302|rl/conf_pool_legal.jsonl|9502" "placebo|7302|rl/conf_pool_legal_placebo.jsonl|9502" "legal|7303|rl/conf_pool_legal.jsonl|9503"; do
  IFS='|' read TAG S POOL ES <<< "$spec"; R=${TAG}_s$S
  python rl/sft_confess.py --base $G --pools $POOL --seed $S --out rl/gs_$R || { echo FAILED_sft_$R; continue; }
  python rl/eval_ckpt.py --base rl/gs_$R $EV --seed $ES --out run_gs_$R || echo FAILED_ev_$R
  python rl/confess.py eval --base rl/gs_$R --heldout run_proc_granite_train_s412 --answers run_gs_$R --out run_conf_gs_$R || echo FAILED_conf_$R
  rm -rf rl/gs_$R; echo DONE_$R; date -u
done
python3 gseeds_read.py . run_conf_gs_placebo_s7302 > read.txt 2>&1; cat read.txt
finish DONE
