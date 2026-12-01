# MathDiscoveryAI: bounded exact oracle

**Question:** How often would a respectable truth-table baseline call a design good when a smaller one actually exists? An exact oracle adds a missing reference point independent of proposal source.

Build and reproduce (C++17, Python 3, SymPy):
```sh
g++ -O3 -std=c++17 exact.cpp -o exact
python -m unittest -v
python run.py
```

- Exhaustive topological AND network enumeration with free inversion, constants and fanout. Limits: four inputs / five ANDs; five inputs / four ANDs. Every minimum circuit has a topological order, all gates reachable, no constant-input or repeated-source gate (each simplifies), and no two earlier signals computing an identical truth table up to inversion (replace later fanout with earlier signal, and remove redundant gate). Removing these branches therefore preserves minimum reachable gate count. Use one representative per output complement (bit 0 = 0); inversion is free. Record depth only among the minimum-gate circuits. Outside each size cap report only absent within cap, not a minimum. Each compressed witness is independently simulated in scalar code over all input rows; a separate small fully unpruned enumeration cross-checks pruning.
- With fixed seed 621127, draw up to 64 distinct output-complement representatives per exact-size stratum, requiring all inputs to matter. Controls are full enumeration of variable orders in straightforward Shannon expansion with structural hashing, plus minimized SOP and POS mapped to balanced AIG operators. These controls are not industrial mapping passes. Take lexicographic best (reachable AND count then depth). Both controls replay every row.
- Four-input set: 83/192 controls match the exact minimum; 109/192 improve without increasing depth. Totals: 911 vs 768 ANDs. Five-input set: 14/64 match; 46/64 improve without increasing depth; another 4 trade area for depth. Totals: 311 vs 256 ANDs. Pooled 97/256 match; 155/256 improve without raising depth. This is a deliberately bounded, stratified corpus, not a representative estimate for arbitrary logic. The 5-input full-support slice is necessarily read-once at four gates, and is not a hard-scale claim.
- The catalogue consists of 5,027 and 15,448 complement representatives, respectively; 574,768 independent witness-row replays. Exact calibration is useful as a low-fan-in component and test oracle, not a replacement for scalable synthesis.
