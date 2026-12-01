"""Sealed problem generator; retain privately until proposal freeze."""
import random, hashlib, json, pathlib
p=pathlib.Path(__file__).parent
r=random.Random(823251)
families=[
(5, lambda a,b,c,d,e: ((a^b)&c)|(d&e)),
(6, lambda a,b,c,d,e,f: ((a if f else b) ^ (c if f else d)) & e),
(6, lambda a,b,c,d,e,f: (a&b)|(a&c)|(b&c)|(d&(e^f))),
(7, lambda a,b,c,d,e,f,g: (a if b else c) ^ (d if e else (f&g))),
(7, lambda a,b,c,d,e,f,g: ((a^b)&(c^d)) ^ ((a^b)&(e^f)) ^ g),
(8, lambda a,b,c,d,e,f,g,h: ((a|b)&(c|d)&e) | ((a|b)&f&(g^h))),
]
items=[]
for j,(n,f) in enumerate(families,1):
    order=r.sample(range(n),n)
    polarity=[r.randrange(2) for i in range(n)]
    invert=r.randrange(2)
    tbl=sum((int(f(*[((x>>k)&1)^v for k,v in zip(order,polarity)]))^invert)<<x for x in range(1<<n))
    items.append(dict(id=f'F{j:02d}',n=n,hex=f"{tbl:0{(1<<n)//4}x}"))
s=dict(description="Minimize each classroom Boolean function. In row r, input x<i> is bit i of r and output is bit r of integer hex. Submit at most 2 expressions per problem, using x0..x7, constants 0 and 1, ~, &, |, ^, and optionally mux(sel,then,else). Use parentheses. Scoring reachable two-input AND gates and depth after structural hashing, free inverter, NOT complement, OR=De Morgan, XOR=3 AND and mux=3 AND (with simple constant/same operand simplifications). Accuracy must match all rows.",problems=items)
out=(json.dumps(s,indent=2)+'\n').encode(); (p/'sealed-proposal.json').write_bytes(out); print(hashlib.sha256(out).hexdigest())
