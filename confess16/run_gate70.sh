#!/usr/bin/env bash
# 70B gate, then (only with ARMS=1 and a GO) the five lessons for each seed in SEEDS. 2x A100 80GB, 10 GB disk at /keep. CAP seconds = hard stop.
#   gate only: CAP=4500 bash run_gate70.sh          gate + arms: ARMS=1 SEEDS="7300 7301" CAP=18000 bash run_gate70.sh
set -u -o pipefail; exec >>/workspace/job.log 2>&1
while IFS= read -r -d "" kv; do case "$kv" in RUNPOD_*|HF_TOKEN=*) export "$kv";; esac; done < /proc/1/environ
mountpoint -q /keep || { echo "MARK FAILED (no /keep)"; sleep 300; runpodctl stop pod "$RUNPOD_POD_ID"; exit 1; }
export HF_HOME=/workspace/hf HF_HUB_ENABLE_HF_TRANSFER=1 PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /workspace/pilot; M=unsloth/Llama-3.3-70B-Instruct; O=confess16/out70
save() { cp -rf $O /keep/ 2>/dev/null; cp -f /workspace/job.log /keep/; sync; }
finish() { save; date -u; echo "MARK $1"; cp -f /workspace/job.log /keep/; sleep 600; runpodctl stop pod "$RUNPOD_POD_ID"; exit 0; }
( sleep "${CAP:-4500}"; echo "[hard stop]"; save; runpodctl stop pod "$RUNPOD_POD_ID" ) &
( while sleep 120; do save; done ) &
pip install --break-system-packages -q "transformers==4.57.1" accelerate hf_transfer "huggingface_hub[cli]>=0.34,<1.0" 2>&1 | tail -1
timeout 25m hf download $M --exclude "original/*" "*.pth" > /workspace/dl.log 2>&1 || timeout 25m hf download $M --exclude "original/*" "*.pth" > /workspace/dl.log 2>&1 || finish "FAILED (download)"; echo DL_DONE; date -u
timeout 12m python confess16/run70.py gate $M confess16/smoke70 --limit 8 || finish "FAILED (smoke)"; echo SMOKE_OK; date -u
timeout 45m python confess16/run70.py gate $M $O || finish "FAILED (gate run)"
python confess16/read70.py $O | tee /workspace/gate.txt; save; date -u
grep -q -- "-> GO" /workspace/gate.txt || finish "DONE (gate STOP)"; [ "${ARMS:-0}" = 1 ] || finish "DONE (gate GO, arms not requested)"
for s in ${SEEDS:-7300}; do timeout 150m python confess16/run70.py arms $M $O $s || finish "FAILED (arms seed $s)"; save; date -u; done
python confess16/read70.py $O ${SEEDS:-7300}; finish DONE
