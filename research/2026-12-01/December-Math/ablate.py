"""Mechanism-only ablation; executed after blind proposals froze."""
import ast
import json
import time
from pathlib import Path
from run import compile_tree, graph, score, validate
here=Path(__file__).parent
tree=ast.parse((here/'blind-proposer.py').read_text())
# Retain imports and solve definition; excise ONLY the nested subset-factor stage.
tree.body=[stmt for stmt in tree.body if isinstance(stmt,(ast.Import,ast.ImportFrom,ast.FunctionDef))]
solve_def=tree.body[-1]
assert solve_def.name=='solve'
indices=[i for i,x in enumerate(solve_def.body) if isinstance(x,ast.For) and isinstance(x.target,ast.Name) and x.target.id=='k']
assert len(indices)==1
solve_def.body.pop(indices[0])
scope={}
exec(compile(tree,'frozen-proposer-without-subset-factor','exec'),scope)
results=json.loads((here/'result.json').read_text())['results']
problems=json.loads((here/'sealed-proposal.json').read_text())['problems']
baseline=[]
for p,original in zip(problems,results):
    n,tt=p['n'],int(p['hex'],16)
    start=time.perf_counter_ns()
    _,expr=scope['solve'](tuple(f'x{i}' for i in range(n)),tt)
    ms=(time.perf_counter_ns()-start)/1e6
    g=graph(n);r=compile_tree(g,expr)
    assert not validate(g,r,tt)
    item=dict(id=p['id'],rows_checked=1<<n,without_subset_decomp=score(g,r),with_subset_decomp=original['model_best'],without_ms=ms,without_expr=expr)
    baseline.append(item)
    print(item)
(here/'ablation-results.json').write_text(json.dumps(baseline,indent=2)+'\n')
