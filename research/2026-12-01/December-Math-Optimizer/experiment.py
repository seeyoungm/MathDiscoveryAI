from itertools import product, permutations
from math import prod
from pathlib import Path
from random import Random
import json, hashlib, time, platform
import sympy as S
from sympy.logic.boolalg import SOPform, POSform, And, Or, Not

ROOT=Path(__file__).resolve().parent
PROTOCOL=(ROOT/'protocol.json').read_bytes()
P=json.loads(PROTOCOL)
N=P['inputs']; R=1<<N
MASK=(1<<R)-1

class Aig:
    def __init__(self):
        self.nodes={}; self.rev={}; self.dep={}; self.reach={}
    def and_(self,a,b):
        if a==b:return a
        if not a or not b or a==b^1:return 0
        if a==1:return b
        if b==1:return a
        key=tuple(sorted((a,b)))
        if key not in self.nodes:
            i=len(self.nodes)+N+1
            self.nodes[key]=i<<1;self.rev[i]=key
            self.dep[i]=1+max(self.dep.get(a>>1,0),self.dep.get(b>>1,0))
            self.reach[i]=frozenset((i,)) | self.reach.get(a>>1,frozenset()) | self.reach.get(b>>1,frozenset())
        return self.nodes[key]
    def or_(self,a,b):
        return self.and_(a^1,b^1)^1
    def mux(self,s,hi,lo):
        if hi==lo:return hi
        return self.or_(self.and_(s,hi),self.and_(s^1,lo))
    def score(self,outputs):
        return len(frozenset().union(*(self.reach.get(x>>1,frozenset()) for x in outputs))),max(self.dep.get(x>>1,0) for x in outputs)
    def checked_rows(self,outs,rows):
        # Independent bit-parallel simulation; cost and generation never use this check.
        values={0:0,**{i+1:sum(((r>>i)&1)<<r for r in range(R)) for i in range(N)}}
        def read(x):
            return values[x>>1]^(MASK if x&1 else 0)
        for i,(a,b) in self.rev.items():
            values[i]=read(a)&read(b)
        got=[read(x) for x in outs]
        expect=[sum(row[j]<<r for r,row in enumerate(rows)) for j in range(len(outs))]
        if got!=expect:raise ValueError('truth table mismatch')
        return R
    def aag(self, outputs):
        reach=sorted(frozenset().union(*(self.reach.get(x>>1,frozenset()) for x in outputs)))
        remap={i:i for i in range(N+1)}
        remap.update({old:new for new,old in enumerate(reach,N+1)})
        def conv(x):return remap[x>>1]*2+(x&1)
        lines=[f'aag {N+len(reach)} {N} 0 {len(outputs)} {len(reach)}']
        lines.extend(str(2*i) for i in range(1,N+1))
        lines.extend(str(conv(x)) for x in outputs)
        for i in reach:
            hi,lo=sorted((conv(x) for x in self.rev[i]),reverse=True)
            lines.append(f'{remap[i]*2} {hi} {lo}')
        return '\n'.join(lines)+'\n'

def table(family,seed):
    # Fixed semantic templates, fresh seeded wiring/polarity and family settings.
    rng=Random(seed)
    perm=rng.sample(range(N),N); inv=[rng.choice([False,True]) for i in perm]
    t=rng.choice([2,3]); modes=rng.sample(range(4),3)
    rows=[]
    for r in range(R):
        a,b,c,d,e,f,g=((r>>i)&1 ^ v for i,v in zip(perm,inv))
        if family=='panel':
            ready=(a and b) or (c and d)
            inhibit=e and f
            r0=ready and not inhibit
            vals=(r0 and g,r0 and (a or c),r0 and (b or f),r0 and (d or e))
        elif family=='classifier':
            score=a+b+c+d
            vals=(score>=t and e, score>=t and f, score>=t and (e or g), score>=t+1 and (e or f or g))
        elif family=='routing':
            line=(b if a else c) if d else (f if a else e)
            vals=((line or a) and g,(line or d) and g,line and (a or e),line and (b or g))
        rows.append(tuple(int(vals[i]) for i in modes))
    return rows

SYMS=S.symbols('a b c d e f g')
def lower(aig,expr):
    if expr==S.true:return 1
    if expr==S.false:return 0
    if expr in SYMS:return (SYMS.index(expr)+1)*2
    if expr.func is Not:return lower(aig,expr.args[0])^1
    op={And:aig.and_,Or:aig.or_}[expr.func]
    vals=[lower(aig,x) for x in expr.args]
    while len(vals)>1:
        vals=[op(vals[i],vals[i+1]) if i+1<len(vals) else vals[i] for i in range(0,len(vals),2)]
    return vals[0]

def pool(aig, rows, rng):
    orders=list(permutations(range(N)))
    orders=[tuple(range(N)),tuple(reversed(range(N)))]+rng.sample(orders,P['order_attempts']-2)
    cols=list(zip(*rows)); found=[{} for c in cols]
    for j,col in enumerate(cols):
        minterms=[[r>>i&1 for i in range(N)] for r in range(R) if col[r]]
        for name,expr in [('sop',SOPform(SYMS,minterms)),('pos',POSform(SYMS,minterms))]:
            found[j].setdefault(lower(aig,expr),name)
    for oi,order in enumerate(orders):
        memo={}
        def rec(vals,k):
            if all(v==vals[0] for v in vals):return vals[0]
            key=(vals,k)
            if key in memo:return memo[key]
            out=aig.mux((order[k]+1)*2,rec(vals[1::2],k+1),rec(vals[::2],k+1))
            memo[key]=out
            return out
        reorder=[sum((i>>k&1)<<order[k] for k in range(N)) for i in range(R)]
        for j,col in enumerate(cols):
            found[j].setdefault(rec(tuple(col[i] for i in reorder),0),f'shannon:{oi}')
    return found

def search(aig, options, ref, mode, seed):
    t0=time.perf_counter_ns()
    rng=Random(seed)
    maxdepth=aig.score(ref)[1]
    budget=P['joint_candidate_budget']
    best=ref
    checked={}
    current=ref
    draws=0
    opts=[tuple(x for x in xs if aig.dep.get(x>>1,0)<=maxdepth) for xs in options]
    target=min(budget,prod(map(len,opts)))
    while len(checked)<target and draws<budget*100:
        draws+=1
        # Shared initial point, then stratified random restarts for both methods.
        if draws==1: trial=ref
        elif mode=='random' or draws%5==0:
            trial=tuple(rng.choice(x) for x in opts)
        else:
            trial=list(current)
            changed=[rng.randrange(len(opts))]
            if draws%3==0:changed=rng.sample(range(len(opts)),2)
            for j in changed:trial[j]=rng.choice(opts[j])
            trial=tuple(trial)
        if trial in checked:continue
        score=aig.score(trial)
        if score[1]>maxdepth: raise AssertionError('depth cap')
        checked[trial]=score
        if score<checked[best]:best=trial
        if draws%5==0 or score<checked[current]:current=trial
    if len(checked) != target: raise RuntimeError('distinct proposal budget not reached')
    return best,len(checked),draws,(time.perf_counter_ns()-t0)/1e6

def run_one(fam,seed):
    rng=Random(seed+1234)
    rows=table(fam,seed)
    start=time.perf_counter_ns()
    aig=Aig(); pools=pool(aig,rows,rng)
    pool_ms=(time.perf_counter_ns()-start)/1e6
    opts=[sorted(p,key=lambda x:(aig.score([x]),x)) for p in pools]
    ref=tuple(x[0] for x in opts)
    viable=[sum(aig.dep.get(o>>1,0)<=aig.score(ref)[1] for o in x) for x in opts]
    checks=0; by={}
    path=ROOT/'aag';path.mkdir(exist_ok=True)
    for name in ('reference','random','sharing'):
        winner,evals,draws,ms=(ref,0,0,0) if name=='reference' else search(aig,opts,ref,name,seed*41)
        checks+=aig.checked_rows(winner,rows)
        file=f'{fam}-{seed}-{name}.aag';(path/file).write_text(aig.aag(winner))
        by[name]={'and_depth':aig.score(winner),'scored':evals,'draws':draws,'ms':ms,'choice':[p[x] for p,x in zip(pools,winner)],'file':file}
    if by['random']['scored']!=by['sharing']['scored']:
        raise ValueError(f'unmatched distinct candidate counts: {fam} {seed}')
    # Post hoc diagnostic only: not a budgeted competing method.
    oracle_options=[tuple(o for o in x if aig.dep.get(o>>1,0)<=aig.score(ref)[1]) for x in opts]
    oracle=min(aig.score(trial) for trial in product(*oracle_options))
    return {'pool_oracle_and_depth':oracle,'family':fam,'seed':seed,'pool_ms':pool_ms,'pool_sizes':list(map(len,pools)),'viable_pool_sizes':viable,
            'rows_checked':checks,'table_hex':[hex(sum(row[j]<<r for r,row in enumerate(rows))) for j in range(P['outputs'])],'methods':by}

def main():
    records=[run_one(f,s) for f in P['families'] for s in P['seeds']]
    out={'protocol':P,'protocol_sha256':hashlib.sha256(PROTOCOL).hexdigest(),'python':platform.python_version(),'sympy':S.__version__,
         'records':records}
    def aggregate(items):
        def vals(m):return [r['methods'][m]['and_depth'][0] for r in items]
        def score(r,m):return tuple(r['methods'][m]['and_depth'])
        x,y,z=(vals(m) for m in ['reference','random','sharing'])
        return {'n':len(x),'area_totals':dict(reference=sum(x),random=sum(y),sharing=sum(z)),
                'sharing_area_wtl_vs_random':[sum(a<b for a,b in zip(z,y)),sum(a==b for a,b in zip(z,y)),sum(a>b for a,b in zip(z,y))],
                'sharing_strict_area_no_deeper':sum(score(r,'sharing')[0]<score(r,'random')[0] and score(r,'sharing')[1]<=score(r,'random')[1] for r in items),
                'sharing_deeper_than_random':sum(score(r,'sharing')[1]>score(r,'random')[1] for r in items),
                'rows_checked':sum(r['rows_checked'] for r in items)}
    out['aggregate']={'all':aggregate(records),**{f:aggregate([r for r in records if r['family']==f]) for f in P['families']}}
    (ROOT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out['aggregate'],indent=2))
if __name__=='__main__':main()
