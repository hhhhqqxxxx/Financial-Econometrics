import itertools
import re
import unittest
import numpy as np
import pandas as pd
import pipeline as p

class Rules(unittest.TestCase):
    def test_priority_and_length(self):
        for q,k in [('①是否？②如何','short'),('a??？\u3000?b','short'),
                    ('😀'*98+'?b','short'),('😀'*99+'?b','long'),
                    ('1、甲\n2、乙','excluded'),('11.甲12.乙','excluded'),
                    ('(1）甲②乙','numbered'),('为什么能否','implicit'),
                    ('为什么能否？','excluded'),('是否有无吗','excluded')]:
            self.assertEqual(p.identify(q),k)
        self.assertIsNone(re.search(p.THIRD,'13.'))
        self.assertTrue(re.search(p.THIRD,'（3)'))
    def test_vote(self):
        triples = np.array(list(itertools.product(range(5),repeat=3)))
        np.testing.assert_equal(p.vote(triples),[sorted(row)[1] for row in triples])
    def test_features(self):
        x = p.features(pd.Series(['您好，请问贵公司？','紧急吗３','a1😀']))
        np.testing.assert_allclose(x,[[0,0,0,0],[1,0,1,np.log(5)],[0,1,0,np.log(4)]])
    def test_pairs(self):
        a = p.outcomes(pd.DataFrame(dict(id=['01','02','02','01'],pos=[1,2,1,2],
                                          firm=['001']*4,score=[4,3,2,0])))
        _,d = p.summarize(p.split(a))
        np.testing.assert_allclose(d[['gap','D','reference']],[[0,1,.5],[.5,.5,.5]])
    def test_cluster_intercept(self):
        # Company sums of residuals are +2, -2 and 0.
        stats = p.estimate(np.ones((6,1)),np.array([1.,1.,-1.,-1.,0.,0.]),np.array(list('aabbcc')))
        self.assertAlmostEqual(stats[1],np.sqrt(1/3))

def check_tables(t):
    panel = t['panel']
    n = len(panel)//2
    counts = t['flow'].n.tolist()
    p.require(counts==sorted(counts,reverse=True) and counts[-1]==n and
              counts[0]==len(t['identification']),'flow')
    p.require(panel.groupby('id').pos.apply(lambda x: sorted(x)==[1,2]).all(),'positions')
    p.require(t['models'].G.eq(panel.firm.nunique()).all() and t['models'].n.eq(n).all(),'sample')
    for name,size in dict(models=4,by_model=6,by_model_own=6,paired=2,descriptive=4).items():
        p.require(len(t[name])==size,name)
    for df in t.values():
        p.require(not df.isna().any().any() and np.isfinite(df.select_dtypes('number')).all().all(),'nonfinite')
    for y in p.OUTCOMES:
        x = panel.pivot(index='id',columns='pos',values=y)
        d = t['paired'].set_index('outcome').loc[y]
        np.testing.assert_allclose([d.gap,d.D],[(x[1]-x[2]).mean(),(x[1]-x[2]).abs().mean()],atol=1e-14)
