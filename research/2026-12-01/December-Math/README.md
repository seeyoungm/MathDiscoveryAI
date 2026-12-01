# MathDiscoveryAI: blind proposer's decomposition pilot

Question: Can a model, given only small Boolean truth tables, contribute useful factorization beyond fixed algorithmic baselines?

## Sealing and controls
- Six intentionally structured classroom functions (5–8 inputs), generated from private templates by permuting input positions and flipping polarities and output. Frozen payload SHA256 `fc847dd2a4d895bcef96fd9ca2242b0c15a2727eca3cfb296b069908e933967d`. Public for reproduction now; not a holdout for future experiments.
- Separate model proposer read only the payload, not generator/source routines/benchmark answers. It wrote a deterministic recursive one-bit block-factor search combined with local Shannon decompositions and returned one expression per problem. Proposal file frozen at SHA256 `16103a203570073db805acc5a0c3f308cd8c64abf297398c7fbefd63b0989f2e`. This is model-authored deterministic search, not unaided natural-language solving, Claude, or Quorum. Its tool solver reported 1.712 s, model authoring and generation time are not accounted for; time and candidate budget not matched.
- Stronger than a raw truth table expansion: no-model control chooses best from minimized SOP/POS, all polarity variants of algebraic normal form, and up to 512 orders each of Shannon, positive Davio and negative Davio. Variable orders fixed independently of proposal and same checker/lowering for control and model. No proprietary synthesis tool comparison or proof of global optimum.
- Objective: reachable AIG AND count first, depth breaks ties. Inversions are free, topologically hashed ANDs shared. Canonical AAG with the existing MathDiscoveryAI implementation (copied as `repo_aig.py` with sha256 `7e869748a1b04d2f45a681286263d9cdf2a9c20d66ba7a403797fb1836fa65a1`, upstream snapshot unchanged). Every control checked by all-rows bit-parallel evaluation; emitted best designs and all proposals checked after AAG serialization round-trip with a row-wise verifier. In the prospective payload simplification covers constant/equal branches; actual evaluator also folds complemented mux branches into XOR and structurally identical/opposite XORs into constants. Same lowering applies to both paths.
- Post-hoc ablation (not an independent study): remove the model solver's block decomposition only and rescore, without changing any frozen proposal.

## Findings after strengthening the control

| case | rows | model AND/depth | strongest control, all orders AND/depth | without block decomposition AND/depth |
|---|---:|---:|---:|---:|
| F01 | 32 | 6/4 | 7/4 | 9/6 |
| F02 | 64 | 10/5 | 10/5 | 10/5 |
| F03 | 64 | 10/4 | 11/5 | 18/8 |
| F04 | 128 | 10/5 | 14/7 | 16/7 |
| F05 | 128 | 16/9 | 18/12 | 17/11 |
| F06 | 256 | 9/5 | 14/11 | 16/11 |

All 6 proposals agree on all 672 input rows. Five wins and one tie; pooled AND gates 61 vs 74 (17.6% fewer). Against the same algorithm without the subset stage, 61 vs 86. The causal ablation supports that the deterministic subset stage drove the gains in this suite; there is no evidence a live model would be needed for every new circuit once the algorithm is implemented. Results are limited to structured 5–8 input functions, intentionally don't test generic random or cryptographic functions, and do not establish speed superiority, optimality or generalization. The largest win remains F06 (9 vs 14 ANDs and 5 vs 11 depth). The original 512-order sample missed the stronger F06 control: its score was 18/11, and the pooled comparison was 61 vs 78. The follow-up evaluated all 40,320 variable orders for each of Shannon, positive Davio and negative Davio on F06, also scanning all orders for F01–F05. Only F06’s control cost changed. These are stronger baselines within the tested families, not a search over all circuits. The original proposal and its hash did not change; the hashes verify file identity, not what information the proposer saw.

## Reproduce
Python 3 and SymPy 1.14.0. From inside this directory run `python run.py --all-orders`, `python ablate.py` and `python -m unittest -v test_run`. The first command writes to `all-orders/` by default; allow about a minute on the tested cloud CPU. `python run.py` without flags reproduces the original sampled comparison. `generate.py` regenerates the identical problem payload. To also regenerate the model's original deterministic proposal from the frozen solver, run `python December-Math/blind-proposer.py` from its parent directory, where the reproduced bundle directory continues to be named `December-Math`. See `all-orders/result.json` and `all-orders/F??-control.aag` for the revised comparison and baseline witnesses. The original `result.json`, `F??-*.aag`, and `ablation-results.json` remain as historical evidence.
