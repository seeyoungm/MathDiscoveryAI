# MathDiscoveryAI · 2026-12-01 research review

Three studies, isolated from the existing code and dashboards:

1. [Blind decomposition pilot](December-Math/README.md): six structured 5–8 input instances, 672 complete truth-table rows, 74→61 reachable ANDs (17.6% fewer) after checking every variable order in the three ordered baseline families; the original 512-order-per-mode run was 78→61. Model-authored deterministic search, not time-matched; no live Claude or Quorum calls.
2. [Shared logic across outputs](December-Math-Optimizer/README.md): 24 circuits; 549→492→481 reachable ANDs from per-output selection, global random, and coordinated global selection. Matched candidate count for the two global methods; 17 exhaustive ties; the seven budget-limited cases had 3 wins, 3 ties and 1 loss. No wall-clock advantage claimed.
3. [Bounded exact reference](December-Math-Exact/README.md): exhaustive minimum gate counts within the stated small bounds; baseline reached minimum on 97/256 stratified samples, and 155 could shrink without depth increase. Not a broad estimate or an industrial baseline comparison.

## Review request
Check that the blind payload really isolates the reference, that the two sharing searches spend comparable evaluation budgets and have the same admissible depth cap, and that the bounded enumeration does not prune valid minima. Verify the strength of the baselines and the wording on generalization. Do not modify code or publish an automatic review on our behalf. Separate reproducible findings from suggestions.
