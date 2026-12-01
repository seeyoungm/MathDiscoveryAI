import json, unittest
from hashlib import sha256
from run import AIG, controls, compile_tree, graph, score, validate, P
class PilotTests(unittest.TestCase):
    def test_literal_and_depth(self):
        g=graph(5);out=compile_tree(g,'((x0 ^ x1) & x2) | (x3 & x4)')
        self.assertEqual(score(g,out),(6,4))
        tt=sum(int((((r&1)^((r>>1)&1))&((r>>2)&1)) | (((r>>3)&1)&((r>>4)&1)))<<r for r in range(32))
        self.assertEqual(validate(g,out,tt),[])
        self.assertEqual(validate(g,out,tt^16),[4])
    def test_parser_rejects_non_dsl(self):
        for s in ('__import__("os")','x3**x4','x0 >> 1','(x0,x1)','mux(x0,x1,x2,1)','x1.bad'):
            with self.subTest(s=s), self.assertRaises(ValueError): compile_tree(graph(5),s)
    def test_frozen_graphs_and_digests(self):
        result=json.loads((P/'result.json').read_text())
        for file,key in [('proposals.json','proposal_sha256'),('sealed-proposal.json','payload_sha256')]:
            self.assertEqual(sha256((P/file).read_bytes()).hexdigest(),result[key])
        for p, item in zip(json.loads((P/'sealed-proposal.json').read_text())['problems'],result['results']):
            self.assertEqual(p['id'],item['id'])
            ident,tt=p['id'],int(p['hex'],16)
            for tag,cost in [('control',item['no_ai']['cost']),('model1',item['model_best'])]:
                g=AIG.from_aag((P/f'{ident}-{tag}.aag').read_text())
                self.assertEqual(list(score(g,g.outputs[0])),cost)
                self.assertFalse(validate(g,g.outputs[0],tt))
    def test_all_orders_covers_each_family(self):
        for family in ('shannon', 'davio+', 'davio-'):
            orders = [o for k, o in controls(8, all_orders=True) if k == family]
            self.assertEqual(len(orders), 40320)
            self.assertEqual(len(set(orders)), 40320)
            self.assertEqual(sum(k == family for k, _ in controls(8)), 512)
    def test_strengthened_control_artifacts(self):
        orig = json.loads((P/'result.json').read_text())
        revised = json.loads((P/'all-orders'/'result.json').read_text())
        for key in ('payload_sha256', 'proposal_sha256'):
            self.assertEqual(orig[key], revised[key])
        self.assertEqual(sum(r['rows'] for r in revised['results']), 672)
        self.assertEqual(sum(r['no_ai']['cost'][0] for r in revised['results']), 74)
        self.assertEqual(sum(r['model_best'][0] for r in revised['results']), 61)
        self.assertEqual([r['verdict'] for r in revised['results']].count('WIN'), 5)
        self.assertEqual([r['verdict'] for r in revised['results']].count('TIE'), 1)
        for task, before, row in zip(json.loads((P/'sealed-proposal.json').read_text())['problems'],orig['results'],revised['results'],strict=True):
            self.assertEqual(task['id'], row['id'])
            self.assertEqual(before['model'], row['model'])
            expected = [14, 11] if row['id'] == 'F06' else before['no_ai']['cost']
            self.assertEqual(row['no_ai']['cost'], expected)
            g = AIG.from_aag((P/'all-orders'/f"{row['id']}-control.aag").read_text())
            self.assertEqual(list(score(g,g.outputs[0])),expected)
            self.assertFalse(validate(g,g.outputs[0],int(task['hex'],16)))
if __name__=='__main__':unittest.main()
