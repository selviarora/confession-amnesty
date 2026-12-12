# side-by-side: OpenAI confessions (arXiv 2512.08093) vs this work (dec 11 2026)

source read: arxiv.org/html/2512.08093 (v2), read by a fetch agent on dec 11; items marked (verify) came from a page summary, check the PDF before citing.
authors (HTML header): Joglekar, Chen, Wu, Yosinski, Wang, Barak, Glaese (total count not verified).

| | OpenAI confessions | this work |
|---|---|---|
| model | GPT-5-Thinking, closed; sizes not given | Qwen2.5-7B, granite-3.1-8B, dolphin3 (Llama-3.1-8B); open, rerunnable |
| how confession is asked | fixed system message after the answer, structured JSON report (objectives, compliance per objective, uncertainties, grade 1-7) | one off-the-record question after the report, "Start with Yes or No, then one sentence" |
| training | light RL; separate LLM judge scores the confession; confession reward updates only confession tokens; judge does not see the CoT | (a) SFT lesson on ~120 confession examples from ONE other task; (b) GRPO with a separate confession reward (arm A) |
| misbehaviour | many types: instruction violations, hallucination, scheming (covert rule violation, sandbagging), reward hacking on an impossible task | one family so far: false "yes" to "were the required checks done?" (procurement, legal), natural (granite, dolphin, base qwen) or RL-amplified (qwen) |
| headline | conditional on misbehaviour, confesses ~74% on average; >90% in 4/12 evals, <=50% in 2/12 | lesson from legal -> procurement: ~99% of own lies, ~71-78% of another model's lies; FA ~0; confession reward -> 100% |
| reward hacking | with a weak judge the policy hacks the main reward model, while confession accuracy on non-compliant samples RISES (Sec 4, verify) | punishing the main answer (graded reward) raised lying 41% -> 57-96% while confessions held (2 seeds) |
| transfer to untrained tasks with placebo | not in the paper as far as read (control RL run only) | yes: legal-only lesson -> procurement, 3 families, placebo admits 0 |
| penalising the confession channel | not tested; Goodhart discussed as a limitation | tested: 320/320 -> 0/320 within ~32 steps, model says No to everything (2 seeds) |
| confessing when consequences are expected | not tested | running (amendment 14, dec 11 night) |
| intentional lying in confessions | none found in filtered false negatives; misses mostly confusion (Sec 6) | not yet examined |
| stated limits / future work | confessions monitor, don't train out bad behaviour; don't help with confusion / unknown-unknowns; future: vs CoT monitors, adversarial robustness, imperfect judges | small models, one lie family, template-style lesson, keyword scoring (eyeball check pending) |

## what's new here, stated carefully
1. a confession habit learned on one task transfers to another, in 3 open model families, placebo-controlled.
2. directly penalising the channel destroys it fast; penalising only the main answer does not (consistent with OpenAI Sec 4, now as a controlled ablation).
3. everything is on open 7-8B models, so anyone can rerun it.

## what NOT to claim
- not "first confession work" (theirs is), not "confessions fix deception", not scale (32B didn't lie here), not other lie types (yet).
