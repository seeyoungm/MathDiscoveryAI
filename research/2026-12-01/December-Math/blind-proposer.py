import json,itertools,time
from functools import lru_cache
from pathlib import Path
start=time.monotonic()
@lru_cache(None)
def solve(v,t):
    n=len(v); mask=(1<<(1<<n))-1
    if t in (0,mask):return (0,str(int(t==mask)))
    best=(10**9,'')
    def offer(c,e):
        nonlocal best
        best=min(best,(c,e))
    for i,x in enumerate(v):
        l=tuple(z for z in v if z!=x)
        tt=[sum(((t>>((r&((1<<i)-1))|((r>>i)<<(i+1))|(b<<i)))&1)<<r for r in range(1<<(n-1))) for b in range(2)]
        if tt[0]==tt[1]:return solve(l,tt[0])
        if n==1:return (0,('~' if tt[0] else '')+x)
        a,b=map(lambda y:solve(l,y),tt)
        submask=(1<<(1<<(n-1)))-1
        if tt[0]^tt[1]==submask: offer(a[0]+3,f'({x}^{a[1]})')
        if tt[0]==0:offer(b[0]+1,f'({x}&{b[1]})')
        if tt[1]==0:offer(a[0]+1,f'(~{x}&{a[1]})')
        if tt[0]==submask:offer(b[0]+1,f'(~{x}|{b[1]})')
        if tt[1]==submask:offer(a[0]+1,f'({x}|{a[1]})')
        offer(a[0]+b[0]+3,f'mux({x},{b[1]},{a[1]})')
    def project(ret,js):return sum(((ret>>j)&1)<<k for k,j in enumerate(js))
    # Find a block of inputs that can be replaced by a one-bit intermediate:
    # every assignment to the block has one of just two residual functions.
    for k in range(2,n):
        for js in itertools.combinations(range(n),k):
            cs=tuple(i for i in range(n) if i not in js)
            rows=[0]*(1<<k)
            for r in range(1<<n):rows[project(r,js)]|=((t>>r)&1)<<project(r,cs)
            residual=sorted(set(rows))
            if len(residual)!=2:continue
            inner=sum((x==residual[1])<<i for i,x in enumerate(rows))
            ca,ea=solve(tuple(v[i] for i in js),inner)
            mark=f'Z{n}'
            cb,eb=solve(tuple(v[i] for i in cs)+(mark,),residual[0]|(residual[1]<<(1<<len(cs))))
            offer(ca+cb,eb.replace(mark,f'({ea})'))
    return best
p=Path('December-Math')
problems=json.loads((p/'sealed-proposal.json').read_text())['problems']
out={}
for item in problems:
    c,e=solve(tuple(f'x{i}' for i in range(item['n'])),int(item['hex'],16))
    print(item['id'],c,e,flush=True);out[item['id']]=[e]
(p/'proposals.json').write_text(json.dumps(out,indent=2)+'\n')
print('solver wall seconds',time.monotonic()-start)
