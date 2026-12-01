import argparse, collections, itertools, json, random, subprocess, time
from pathlib import Path
from sympy import symbols
from sympy.logic.boolalg import SOPform, POSform, And, Or, Not, BooleanTrue, BooleanFalse

P=Path(__file__).resolve().parent
def catalog(n,k):
    t=time.perf_counter()
    p=subprocess.run([P/'exact',str(n),str(k)],capture_output=True,text=True,check=True)
    C={}
    cells=0
    for line in p.stdout.splitlines():
        f,N,D,w=line.split(); f=int(f,16); N,D,w=int(N),int(D),int(w,16)
        ls=[((w>>(10*i))&31,(w>>(10*i+5))&31) for i in range(N)]
        op=2*(n+N)+(w>>63) if N else w*2
        # independent row-by-row replay of every witness, with graph checks.
        depths=[0]*(n+1)
        for a,b in ls:
            assert a//2 < b//2 < len(depths)
            depths.append(1+max(depths[a//2],depths[b//2]))
        assert depths[op//2]==D
        reachable=set()
        def walk(o):
            v=o//2
            if v<=n or v in reachable:return
            reachable.add(v)
            for l in ls[v-n-1]:walk(l)
        walk(op)
        assert len(reachable)==N
        for row in range(1<<n):
            gate=[0]+[(row>>i)&1 for i in range(n)]
            for a,b in ls:
                gate.append((gate[a//2]^(a&1))&(gate[b//2]^(b&1)))
            assert gate[op//2]^(op&1)==(f>>row)&1
            cells+=1
        C[f]=(N,D)
    return C,p.stderr.strip().splitlines(),round(time.perf_counter()-t,3),cells

class Graph:
    def __init__(self,n):
        self.n=n;self.g=[];self.memo={}
    def AND(self,a,b):
        if a==0 or b==0 or a==(b^1):return 0
        if a==1:return b
        if b==1 or a==b:return a
        p=tuple(sorted((a,b)))
        if p not in self.memo:
            self.g.append(p); self.memo[p]=2*(self.n+len(self.g))
        return self.memo[p]
    def OR(self,a,b):return self.AND(a^1,b^1)^1
    def get(self,o,t):
        live=set()
        def depth(l):
            i=l//2
            if i<=self.n:return 0
            live.add(i)
            return 1+max(map(depth,self.g[i-self.n-1]))
        d=depth(o)
        for r in range(1<<self.n):
            vals=[0]+[(r>>i)&1 for i in range(self.n)]
            def at(l):return vals[l//2]^(l&1)
            for a,b in self.g:vals.append(at(a)&at(b))
            assert at(o)==((t>>r)&1)
        return len(live),d
def shannon(n,t,order):
    g=Graph(n)
    def build(rows,pos):
        a0=(t>>rows[0])&1
        if all(((t>>r)&1)==a0 for r in rows):return a0
        v=order[pos]; x=2*(v+1)
        a=build([r for r in rows if r>>v&1],pos+1)
        b=build([r for r in rows if not(r>>v&1)],pos+1)
        return a if a==b else g.OR(g.AND(x,a),g.AND(x^1,b))
    return g.get(build(list(range(1<<n)),0),t)
def cover(n,t,func):
    V=symbols(f'x0:{n}')
    rows=[[r>>i&1 for i in range(n)] for r in range(1<<n) if t>>r&1]
    expr=func(V,rows)
    g=Graph(n)
    def fold(xs,op,identity):
        if not xs:return identity
        if len(xs)==1:return xs[0]
        h=len(xs)//2
        return op(fold(xs[:h],op,identity),fold(xs[h:],op,identity))
    def build(x):
        if x in V:return 2*(V.index(x)+1)
        if isinstance(x,BooleanTrue):return 1
        if isinstance(x,BooleanFalse):return 0
        if x.func==Not:return build(x.args[0])^1
        if x.func==And:return fold(list(map(build,x.args)),g.AND,1)
        if x.func==Or:return fold(list(map(build,x.args)),g.OR,0)
        raise ValueError(x)
    return g.get(build(expr),t)
def full_support(n,t):
    return all(any(((t>>r)^(t>>(r^(1<<i))))&1 for r in range(1<<n)) for i in range(n))
def main():
    allrows=[]
    rng=random.Random(621127)
    stats={}
    for n,k in [(4,5),(5,4)]:
        C,attempts,secs,witness_rows=catalog(n,k)
        full={t:v for t,v in C.items() if full_support(n,t)}
        # Canonical output-complement representatives; sample exact-size strata before scoring.
        stats[n]={'gate_cap':k,'all_truth_tables_within_cap':2*len(C),
                  'truth_tables_total':2**(2**n),'full_support_tables_within_cap':2*len(full),
                  'witness_rows':witness_rows,'catalog_and_verify_s':secs,'attempts':attempts,
                  'counts_by_optimum':dict(sorted(collections.Counter(s for s,d in full.values()).items()))}
        samples=[]
        for s in sorted({x[0] for x in full.values()}):
            pool=sorted(t for t,v in full.items() if v[0]==s)
            samples.extend(rng.sample(pool,min(len(pool),64)))
        perms=list(itertools.permutations(range(n)))
        for t in samples:
            S=min(shannon(n,t,o) for o in perms)
            COV=min(cover(n,t,SOPform),cover(n,t,POSform))
            best=min(S,COV); optimum,dep=full[t]
            assert best[0]>=optimum
            allrows.append(dict(n=n,truth_hex=f'{t:x}',optimum=optimum,depth_at_optimum=dep,
                                ordered_shannon=S,sop_pos=COV,conventional=best))
        R=[r for r in allrows if r['n']==n]
        stats[n].update(sample=len(R), optimal=sum(r['optimum']==r['conventional'][0] for r in R),
                        sums=[sum(r['conventional'][0] for r in R),sum(r['optimum'] for r in R)],
                        lower_gate_no_depth_penalty=sum(r['optimum']<r['conventional'][0] and r['depth_at_optimum']<=r['conventional'][1] for r in R))
    out={'protocol_seed':621127,'four_five_input_bounded_scope':stats,'sample':allrows}
    (P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(stats,indent=2))
if __name__=='__main__':main()
