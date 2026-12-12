# confession-amnesty

**Status:** private snapshot, Dec 12 2026. This is not yet a clean one-command repro; that comes when the post is close.

## Question
Parenting research finds that children confess when confessing is safe and hide when they are punished for it. Does the same hold when training language models to confess their own false reports?

## Where things stand
See `protocols/PROTOCOL_amnesty.md` (frozen amendments, each with a sha256) and `docs/parenting_dec11.md`.

**Judge-checked headlines** (32B judge, 100% agreement on confession labels):
- **Legal (amnesty) lesson:** granite admits 82 of 83 false reports, against none 0/147 and placebo 0/76. Dolphin: legal 15/16, none 6/131, placebo 0/23.
- **Punished:** 0 of 320 admitted.
- **Arm P (fixed):** 183/239 and 173/238. **Arm A:** 278/280.

**Scope:**
- Confession transfers only for "claimed-a-check" lies. Two attempts to transfer it to sycophancy failed (amendments 18, 20, 22).
- Excuse-lies are admitted less: 71.8% and 26.6% on foreign sets.
- Fine-tuning changed lying in opposite directions: it rose in Qwen (61% to 93-100%) and fell in granite (47% to 24-26%). The lesson matched the placebo in both.

## Open before the post
1. 60-item human check: `judge/packet_v1.md` (the judge agreed with the keyword report labels only 88% of the time).
2. Extra seeds for dolphin and granite.
3. An in-task placebo.
4. Cleanup into a one-command repro, plus figures.

Model weights and checkpoints are not included. Runs contain answers and metadata only.
