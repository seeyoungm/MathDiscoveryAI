"""MD blind pilot: safe expression compilation, deterministic baselines, exact evaluation."""
import argparse, ast, hashlib, itertools, json, pathlib, random, time
from functools import lru_cache
from sympy import symbols, SOPform, POSform
from sympy.logic.boolalg import And, Or, Not
from repo_aig import AIG
P=pathlib.Path(__file__).parent
def mask(n): return (1<<(1<<n))-1
def cleanup(g,s,a,b):
    if a==b:return a
    if a==(b^1):return g.xor(s,b)
    return g.or_(g.and_(s,a),g.and_(s^1,b))
def xor(g,a,b):
    if a==b:return 0
    if a==(b^1):return 1
    return g.xor(a,b)
def compile_tree(g,expr):
    if not isinstance(expr,str) or len(expr)>4096:raise ValueError("oversized expression")
    tree=ast.parse(expr,mode='eval').body
    names=dict(zip(g.input_names,g.input_literals))
    def walk(t):
        if isinstance(t,ast.Name) and t.id in names:return names[t.id]
        if isinstance(t,ast.Constant) and type(t.value) is int and t.value in (0,1):return t.value
        if isinstance(t,ast.UnaryOp) and isinstance(t.op,ast.Invert):return walk(t.operand)^1
        if isinstance(t,ast.BinOp):
            a,b=walk(t.left),walk(t.right)
            if isinstance(t.op,ast.BitAnd):return g.and_(a,b)
            if isinstance(t.op,ast.BitOr):return g.or_(a,b)
            if isinstance(t.op,ast.BitXor):return xor(g,a,b)
        if isinstance(t,ast.Call) and isinstance(t.func,ast.Name) and t.func.id=='mux' and not t.keywords and len(t.args)==3:
            return cleanup(g,*(walk(j) for j in t.args))
        raise ValueError(f"unsupported syntax: {type(t).__name__}")
    return walk(tree)
def score(g,root):
    g.outputs=(root,)
    m=g.metrics()
    return m.and_count,m.depth
def validate(g,root,tt):
    g.outputs=(root,)
    g=AIG.from_aag(g.to_aag())
    bad=[r for r in range(1<<len(g.input_names)) if g.evaluate([(r>>i)&1 for i in range(len(g.input_names))])[0] != ((tt>>r)&1)]
    return bad
def balanced(g, xs, op, ident):
    if not xs:return ident
    while len(xs)>1:
        xs=[op(xs[i],xs[i+1]) if i+1<len(xs) else xs[i] for i in range(0,len(xs),2)]
    return xs[0]
def canonical(g,tt,kind):
    n=len(g.input_names)
    if kind in ('dnf','cnf'):
        sy=symbols(' '.join(g.input_names)); d=dict(zip(sy,g.input_literals))
        def go(f):
            if f in d:return d[f]
            if str(f) in ('True','False'):return int(str(f)=='True')
            if f.func==Not:return go(f.args[0])^1
            return balanced(g,[go(x) for x in f.args],g.and_ if f.func==And else g.or_,int(f.func==And))
        return go((SOPform if kind=='dnf' else POSform)(sy,[[r>>i&1 for i in range(n)] for r in range(1<<n) if tt>>r&1]))
    def anf(t,polarity):
        q=[t>>(i^polarity)&1 for i in range(1<<n)]
        for i in range(n):
            for m in range(1<<n):
                if m&(1<<i):q[m]^=q[m^(1<<i)]
        xs=[g.input_literals[i]^(polarity>>i&1) for i in range(n)]
        return balanced(g,[balanced(g,[xs[i] for i in range(n) if r>>i&1],g.and_,1) for r in range(1<<n) if q[r]],lambda a,b:xor(g,a,b),0)
    assert kind.startswith('anf:')
    return anf(tt,int(kind.split(':')[1]))
@lru_cache(maxsize=100000)
def cofactor(t,n,i,k):
    return sum(((t>>((r&((1<<i)-1))|((r>>i)<<(i+1))|(k<<i)))&1)<<r for r in range(1<<(n-1)))
def ordered(g,tt,order,kind):
    @lru_cache(None)
    def go(t,live,order):
        n=len(live)
        if t==0:return 0
        if t==mask(n):return 1
        if t&1:return go(t^mask(n),live,order)^1
        v=order[0]; i=live.index(v); rem=live[:i]+live[i+1:]
        a,b=[cofactor(t,n,i,k) for k in (0,1)]; s=g.input_literals[v]
        if a==b:return go(a,rem,order[1:])
        if a^b==mask(n-1): return xor(g,s,go(a,rem,order[1:]))
        if kind=='shannon':return cleanup(g,s,go(b,rem,order[1:]),go(a,rem,order[1:]))
        if kind=='davio+':return xor(g,go(a,rem,order[1:]),g.and_(s,go(a^b,rem,order[1:])))
        return xor(g,go(b,rem,order[1:]),g.and_(s^1,go(a^b,rem,order[1:])))
    return go(tt,tuple(range(len(order))),order)
def graph(n):return AIG(tuple(f'x{i}' for i in range(n)))
def controls(n, all_orders=False):
    for kind in ('dnf','cnf'):yield kind,None
    for p in range(1<<n):yield f'anf:{p}',None
    # Deterministic input order budget, capped at 512 per mode.
    rng=random.Random(90210+n)
    perms=list(itertools.permutations(range(n)))
    orders=perms if all_orders else [perms[0],perms[-1],*rng.sample(perms[1:-1], min(len(perms)-2,510))]
    for kind in ('shannon','davio+','davio-'):
        for o in orders:yield kind,o
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all-orders', action='store_true', help='try every order in each of the three ordered control families')
    parser.add_argument('--output-dir', type=pathlib.Path, help='directory for result JSON and AAG witnesses')
    args=parser.parse_args()
    out=args.output_dir or (P/'all-orders' if args.all_orders else P)
    out.mkdir(parents=True, exist_ok=True)
    data=(P/'sealed-proposal.json').read_bytes()
    src=P/'proposals.json'
    proposals=json.loads(src.read_text()) if src.exists() else {}
    if set(proposals)-set(p['id'] for p in json.loads(data)['problems']):raise ValueError("unknown proposal ID")
    result=[]
    for p in json.loads(data)['problems']:
        ident,n,tt=p['id'],p['n'],int(p['hex'],16)
        start=time.perf_counter_ns()
        best=None; modes={}; count=0; unique=set()
        for kind,order in controls(n, args.all_orders):
            g=graph(n)
            root=canonical(g,tt,kind) if order is None else ordered(g,tt,order,kind)
            cost=score(g,root); aag=g.to_aag(); unique.add(aag); count+=1
            key=kind.split(':')[0]
            # Verify every candidate with exhaustive all-row bit-mask evaluation below.
            vals=[0,*[sum(((r>>i)&1)<<r for r in range(1<<n)) for i in range(n)]]
            m=mask(n)
            def lit(l):return vals[l>>1]^(m if l&1 else 0)
            for a,b in g._gates:vals.append(lit(a)&lit(b))
            assert lit(root)==tt, (ident,kind,order)
            if key not in modes or cost<tuple(modes[key]['cost']):
                modes[key]={'cost':cost,'method':kind,'order':order}
            if best is None or cost<best[0]:best=(cost,kind,order,aag)
        ms=(time.perf_counter_ns()-start)/1e6
        assert not validate(AIG.from_aag(best[3]),AIG.from_aag(best[3]).outputs[0],tt)
        (out/f'{ident}-control.aag').write_text(best[3])
        sub=proposals.get(ident,[])
        if not isinstance(sub,list) or len(sub)>2:raise ValueError("max 2 candidates")
        scores=[]
        for i,expr in enumerate(sub,1):
            try:
                g=graph(n); root=compile_tree(g,expr); cost=score(g,root); bad=validate(g,root,tt)
                if not bad:(out/f'{ident}-model{i}.aag').write_text(g.to_aag())
                scores.append(dict(expression=expr,cost=cost,valid=not bad,first_mismatch=bad[0] if bad else None,rows_checked=1<<n))
            except (ValueError, SyntaxError, RecursionError) as exc:scores.append(dict(expression=expr,valid=False,error=str(exc)))
        model=min((tuple(s['cost']) for s in scores if s['valid']),default=None)
        verdict='abstain' if not scores else 'invalid' if model is None else 'WIN' if model<best[0] else 'TIE' if model==best[0] else 'LOSS'
        result.append(dict(id=ident,n=n,rows=1<<n,no_ai=dict(method=best[1],order=best[2],cost=best[0],by_family=modes,attempts=count,distinct_serializations=len(unique),generate_score_verify_ms=ms),model=scores,model_best=model,verdict=verdict))
        print(ident,best[0],best[1],model,verdict,round(ms,1),flush=True)
    (out/'result.json').write_text(json.dumps(dict(payload_sha256=hashlib.sha256(data).hexdigest(),proposal_sha256=hashlib.sha256(src.read_bytes()).hexdigest() if src.exists() else None,results=result),indent=2)+'\n')
if __name__=='__main__':main()
