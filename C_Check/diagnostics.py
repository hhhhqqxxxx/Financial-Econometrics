from fractions import Fraction
from decimal import Decimal as D
import numpy as np
def check(ok,msg):
    if not ok: raise ValueError(msg)
def diagnose(X,dy,group,adj,p,se):
    import statsmodels.api as sm
    n,k=X.shape
    # Integer Gram products and exact Gauss-Jordan elimination.
    mat=np.column_stack((X,dy)).astype('int64')
    gram=mat.T@mat
    a=[list(map(Fraction,row)) for row in gram.tolist()]
    for i in range(k):
        a[i]=[z/a[i][i] for z in a[i]]
        for j in range(k+1):
            if j!=i: a[j]=[u-a[j][i]*v for u,v in zip(a[j],a[i])]
    rss=a[k][k]
    tss=Fraction(int(gram[k,k]))-Fraction(int(gram[0,k])**2,n)
    exact=1-rss*(n-1)/(tss*(n-k))
    print('exact adjR2',exact,D(exact.numerator)/D(exact.denominator))
    check(abs(float(exact)-adj)<1e-14,exact)
    def sequential(v):
        total=0.
        for x in v: total+=float(x)**2
        return total
    residual=dy-X@np.array([float(r[-1]) for r in a[:-1]])
    print('sequential adjR2',1-sequential(residual)*(n-1)/(sequential(dy-dy.mean())*(n-k)))
    print('statsmodels',sm.__version__)
    for use in (None,True):
        fit=sm.OLS(dy,X).fit(cov_type='cluster',cov_kwds={'groups':group},use_t=use)
        print('requested use_t',use,'actual',fit.use_t,'df_inference',fit.df_resid_inference,'se',fit.bse[0],'p',fit.pvalues[0])
        check(abs(fit.bse[0]-se)<1e-10 and (not use or abs(fit.pvalues[0]-p)<1e-10),'software')
