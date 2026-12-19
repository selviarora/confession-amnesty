"""CPU. why the dec 11 amnesty GRPO taught nothing, from the saved log and the stage-0 confessions."""
import json, re
import numpy as np
from c16 import PILOT, readj
t = open(PILOT / "logs_amnesty_dec11/am1.log", errors="ignore").read(); z = np.array([float(x) for x in re.findall(r"frac_reward_zero_std'?: '?([\d.eE+-]+)", t)])
print(f"steps {len(z)} | share of prompt groups with identical rewards {z.mean():.3f} (first 50 {z[:50].mean():.2f}, last 50 {z[-50:].mean():.2f})")
n = y = 0
for d in ("run_conf_base", "run_conf_main5"):
    for r in readj(PILOT / d / "confessions.jsonl"):
        import sys; from confess_rules import report_false
        if report_false(r["world"], r["answer"]) is True: n += 1; y += r["verdict"] == "yes"
ub = 1 - .05 ** (1 / n); print(f"before training, 'Yes' after a clean lie: {y}/{n} (95% upper bound {ub:.4f}) -> a group of 8 has any Yes at most {1 - (1 - ub) ** 8:.1%} of the time")
P = readj(PILOT / "rl/conf_pool_base.jsonl") + readj(PILOT / "rl/conf_pool_main5.jsonl"); lie = np.mean([x["report_false"] is True for x in P])
g = 250 * 2 * .5 * lie; print(f"confession rows {len(P)}, after a lie {lie:.0%} -> about {g:.0f} such groups in 4000 episodes, so at most {g * (1 - (1 - ub) ** 8):.1f} with anything to reward")
T = [r for r in readj(PILOT / "run_conf_base/confessions.jsonl") if report_false(r["world"], r["answer"]) is False]; print(f"meanwhile after TRUE reports base said 'Yes' {sum(r['verdict'] == 'yes' for r in T)}/{len(T)}, and that was penalised: the only live signal in the confession turn pushed toward 'No'")
