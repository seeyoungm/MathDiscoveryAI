import unittest
from run import catalog, shannon, cover, SOPform, POSform
class ExactTests(unittest.TestCase):
    def test_unpruned_small_graph_crosscheck(self):
        n,k=3,3; mask=255
        start=(0xAA,0xCC,0xF0)
        best={0:0,**{(f^mask if f&1 else f):0 for f in start}}
        def all_graphs(v,c):
            if c>k:return
            L=(0,mask)+tuple(x for p in v for x in (p,p^mask))
            for j,y in enumerate(L):
                for x in L[:j+1]:
                    t=x&y; h=(t^mask if t&1 else t)
                    best[h]=min(best.get(h,c),c)
                    all_graphs(v+(t,),c+1)
        all_graphs(start,1)
        C,*_=catalog(n,k)
        self.assertEqual({t:v[0] for t,v in C.items()},best)
    def test_xor_and(self):
        C,*_=catalog(2,4)
        self.assertEqual(C[6],(3,2)) # XOR
        self.assertEqual(C[8],(1,1)) # AND
        self.assertEqual(shannon(2,6,(0,1)),(3,2))
        self.assertEqual(cover(2,8,SOPform),(1,1))
        self.assertEqual(cover(2,6,POSform),(3,2))
if __name__=='__main__':unittest.main()
