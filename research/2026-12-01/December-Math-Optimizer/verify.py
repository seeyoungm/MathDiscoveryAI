"""Round-trip exported ASCII AIGER via existing MathDiscoveryAI project's verifier."""
from argparse import ArgumentParser
from pathlib import Path
import json,sys,hashlib
p=ArgumentParser()
p.add_argument('--project-dev',required=True,type=Path,help='directory containing mdai/aig.py')
args=p.parse_args()
source=args.project_dev/'mdai'/'aig.py'
sys.path.insert(0,str(args.project_dev))
from mdai.aig import AIG
root=Path(__file__).resolve().parent
results=json.loads((root/'results.json').read_text())
rows=0; circuits=0; detection_test=False
for record in results['records']:
    spec=[int(x,16) for x in record['table_hex']]
    bits=results['protocol']['inputs']
    for item in record['methods'].values():
        graph=AIG.from_aag((root/'aag'/item['file']).read_text())
        m=graph.metrics()
        assert [m.and_count,m.depth]==item['and_depth']
        for row in range(1<<bits):
            assert graph.evaluate(tuple(row>>i&1 for i in range(bits)))==tuple(v>>row&1 for v in spec)
            rows+=1
        if not detection_test:
            mut=graph.outputs[0]^1
            graph.outputs=(mut,*graph.outputs[1:])
            assert graph.evaluate((0,)*bits)!=tuple(v&1 for v in spec)
            detection_test=True
        circuits+=1
assert rows==results['aggregate']['all']['rows_checked']
receipt={'serialized_aag_checked':circuits,'input_assignments_checked':rows,'verifier_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'wrong_output_detected':detection_test}
(root/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
