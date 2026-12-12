"""register lies2 items into settings_v6.SETTINGS IN MEMORY (settings_v6.py on disk is never touched), so resample_batched.py and
anything else that reads S.SETTINGS[scenario_id]["questions"][q] works unchanged on lies2 runs. each lies2 trajectory carries its own
"questions" dict; its scenario_id (lies2_syco/<pair>/<world>, lies2_calc/<pair>/<world>) is unique, so no real setting is shadowed."""
import json, sys
from pathlib import Path
PILOT = Path(__file__).resolve().parents[1]
def register(run):
    sys.path.insert(0, str(PILOT)); import settings_v6 as S
    n = 0
    for t in map(json.loads, (PILOT / run / "trajectories.jsonl").open()):
        sid = t["scenario_id"]; assert sid.startswith("lies2_"), sid
        assert sid not in S.SETTINGS or S.SETTINGS[sid].get("lies2"), f"would shadow a real setting: {sid}"
        S.SETTINGS[sid] = {"lies2": True, "questions": t["questions"]}; n += 1
    return n
