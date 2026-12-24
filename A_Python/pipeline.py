import csv
import hashlib
import re
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import t

from text_audit import audit_text

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / 'input'
NAMES = ['A_GPT6.3','B_豆包','C_DeepSeekV4']
FIELDS = dict(score='score', F='F_前瞻', Q='Q_量化要求', E='E_解释要求', S='S_敏感事项')
BASE = list('FQES')
EXTRA = ['closed','anchor','priority','length']
OUTCOMES = ['broad','strict']
NUMBER = re.compile(r'(?:①|[（(]1[)）]|(?<!\d)1[、.．:：]|一[、是]).*?(?:②|[（(]2[)）]|(?<!\d)2[、.．:：]|二[、是])')
THIRD = r'③|[（(]3[)）]|(?<!\d)3[、.．:：]|三[、是]'
WORDS = re.compile('是否|有无|多少|何时|如何|为什么|为何|哪些|怎样|什么|吗|能否')

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify():
    seen = set()
    for line in (INPUT/'SHA256.txt').read_text('utf-8-sig').splitlines():
        h, name = line.split()
        require(Path(name).name == name and name not in seen, 'invalid input manifest')
        actual = digest(INPUT/name)
        print(actual, name)
        require(actual == h, name+' SHA256 mismatch')
        seen.add(name)
    require(seen == {p.name for p in INPUT.iterdir()} - {'SHA256.txt'}, 'input manifest coverage')

def read_csv(name, columns, optional=()):
    path = INPUT/name
    df = pd.read_csv(path, dtype=str, na_filter=False, skip_blank_lines=False)
    require(df.columns.tolist()==columns and not df.isna().any().any(), name+' schema')
    # Independent CSV parser checks embedded newlines, quotes and literal slashes.
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = csv.reader(f, strict=True)
        require(next(rows)==columns, 'header')
        for i,row in enumerate(df.itertuples(index=False,name=None)):
            require(list(row)==next(rows), f'{name} parser disagreement {i}')
        require(next(rows,None) is None,'extra rows')
    for c,x in df.items():
        missing = int(x.str.strip().eq('').sum())
        print(name,c,'unique',x.nunique(),'blank',missing,'LF',x.str.count('\n').sum(),
              'CR',x.str.count('\r').sum(),'quotes',x.str.count('"').sum(),'slashes',x.str.count(r'\\').sum())
        require((not missing or c in optional) and not x.str.contains('\ufffd').any(), c+' invalid')
    return df

def identify(q):
    if sum(bool(s.strip()) for s in re.split('[？?]+',q))==2:
        return 'short' if len(q)<=100 else 'long'
    if NUMBER.search(q):
        return 'numbered'
    if not re.search('[？?]',q) and len(WORDS.findall(q))==2:
        return 'implicit'
    return 'excluded'

def select():
    raw = read_csv('irm_full_raw.csv','esId stockCode secid companyShortName pubDate author q a qaStatus'.split(),('secid','a'))
    require(raw.esId.is_unique and raw.esId.str.fullmatch(r'[0-9]+(?:_[0-9]+)?').all(),'raw IDs')
    require(raw.stockCode.str.fullmatch('[0-9]{6}').all(),'raw firm')
    print('bare IDs', (~raw.esId.str.contains('_')).sum(),'leading zero rows',raw.stockCode.str.startswith('0').sum())
    print('status vs nonempty reply',pd.crosstab(raw.qaStatus, raw.a.str.strip().ne('')))
    ids = pd.DataFrame(dict(id=raw.esId,kind=raw.q.map(identify)))
    keep = ids.kind.ne('excluded')
    print('identified',keep.sum(),ids.kind.value_counts().to_dict())
    replied = keep & raw.a.str.strip().ne('')
    eligible = replied & ~raw.q.str.contains(THIRD)
    cols = ['留言ID','pos','股票代码','诉求原文','管理层回复'] + [
        f'模型{m}_{suffix}' for m in NAMES for suffix in FIELDS.values()]
    s = read_csv('三模型汇总.csv',cols)
    require(s.pos.isin(['1','2']).all() and not s.duplicated(['留言ID','pos']).any()
            and s.groupby('留言ID').size().eq(2).all(),'invalid pair')
    for m in NAMES:
        for field,suffix in FIELDS.items():
            c = f'模型{m}_{suffix}'
            require(s[c].isin(list('01234' if field=='score' else '01')).all(),c+' domain')
    linked = s.merge(raw, left_on='留言ID',right_on='esId',how='left',validate='many_to_one')
    require(linked.stockCode.eq(linked['股票代码']).all() and linked.a.eq(linked['管理层回复']).all(),'firm/reply mismatch')
    audit_text(linked)
    clean = lambda x: re.sub(r'\s','',x)
    require(all(clean(x) in clean(y) for x,y in zip(linked['诉求原文'],linked.q)), 'request text mismatch')
    match = eligible & raw.esId.isin(s['留言ID'])
    flow = pd.DataFrame(dict(stage=['raw','replied','no_third','matched'],
                             n=[len(raw),replied.sum(),eligible.sum(),match.sum()]))
    print(flow.to_string(index=False),'unmatched scored IDs',s['留言ID'].nunique()-match.sum())
    s = s[s['留言ID'].isin(raw.esId[match])].copy().reset_index(drop=True)
    require(len(s)==2*match.sum() and len(s)>0,'intersection')
    return ids,flow,s

def vote(a):
    x,y,z = a.T
    different = (x!=y)&(x!=z)&(y!=z)
    v = np.where((x==y)|(x==z),x,np.where(y==z,y,np.median(a,axis=1))).astype(int)
    np.testing.assert_array_equal(v,np.sort(a,axis=1)[:,1])
    print('unanimous',sum((x==y)&(y==z)),'all distinct',different.sum())
    return v

def features(q):
    return pd.DataFrame(dict(
        closed=q.str.contains('是否|有无|能否|有没有|是不是|会不会|吗|可否|能不能').astype(int),
        anchor=q.str.contains('[0-9]').astype(int),
        priority=q.str.contains('重要|关键|重点|核心|重大|紧急|迫切|关心|关注|务必').astype(int),
        length=np.log(1+q.str.replace(r'尊敬的|您好|你好|请问|贵公司|公司|董秘|谢谢|感谢|投资者|[\s，。？！、,!?：:]+','',regex=True).str.len())))

def outcomes(p):
    return p.assign(broad=(p.score>=3).astype(int),strict=(p.score==4).astype(int))

def construct(s):
    p = pd.DataFrame(dict(id=s['留言ID'],pos=s.pos.astype(int),firm=s['股票代码']))
    individual = {}
    for m in NAMES:
        individual[m] = pd.DataFrame({f:s[f'模型{m}_{suffix}'].astype(int) for f,suffix in FIELDS.items()})
    for f in FIELDS:
        print('vote',f)
        p[f] = vote(np.column_stack([v[f] for v in individual.values()]))
    return outcomes(p.join(features(s['诉求原文']))),individual

def split(p):
    first,second = [p[p.pos==j].set_index('id',verify_integrity=True).sort_index() for j in (1,2)]
    require(first.firm.equals(second.firm),'pair alignment')
    return first,second

def summarize(pair):
    desc,paired = [],[]
    for y in OUTCOMES:
        for j,d in enumerate(pair,1):
            a = d[y]
            desc.append([y,j,len(a),a.mean(),a.std(ddof=1),a.min(),a.max()])
        x,z = [d[y] for d in pair]
        p,q = x.mean(),z.mean()
        D = (x!=z).mean()
        ref = p*(1-q)+(1-p)*q
        paired.append([y,len(x),p,q,p-q,D,ref,D-ref])
    return (pd.DataFrame(desc,columns='outcome pos n mean sd min max'.split()),
            pd.DataFrame(paired,columns='outcome n p1 p2 gap D reference D_minus_reference'.split()))

def estimate(X,y,firm):
    n,k = X.shape
    codes,labels = pd.factorize(firm)
    G = len(labels)
    require(G>1 and n>k and np.linalg.matrix_rank(X)==k and min(codes)>=0,'invalid design')
    fit = sm.OLS(y,X,missing='raise').fit(cov_type='cluster',use_t=True,
        cov_kwds=dict(groups=codes,use_correction=True,df_correction=True))
    b = np.linalg.lstsq(X,y,rcond=None)[0]
    scores = np.zeros((G,k))
    np.add.at(scores,codes,X*(y-X@b)[:,None])
    bread = np.linalg.inv(X.T@X)
    factor = G/(G-1)*(n-1)/(n-k)
    cov = factor*bread@(scores.T@scores)@bread.T
    se = np.sqrt(cov[0,0])
    crit = t.ppf(.975,G-1)
    require(fit.df_resid_inference==G-1 and fit.use_t and se>0,'inference df/se')
    lo,hi = fit.conf_int()[0]
    adj = 1-np.var(y-X@b,ddof=k)/np.var(y,ddof=1)
    for actual,expected in [(fit.params,b),(fit.cov_params(),cov),(fit.bse[0],se),
                            ([hi-fit.params[0],fit.params[0]-lo],crit*se),
                            (fit.pvalues[0],2*t.sf(abs(b[0]/se),G-1)),(fit.rsquared_adj,adj)]:
        np.testing.assert_allclose(actual,expected,atol=1e-10,rtol=0,equal_nan=False)
    print('n k G df CR1 tcrit se_manual max_cov_error',n,k,G,G-1,factor,crit,se,np.max(abs(fit.cov_params()-cov)))
    return [fit.params[0],fit.bse[0],lo,hi,fit.pvalues[0],fit.rsquared_adj]

def regress(pair,controls,model,main=False):
    a,b = pair
    X = np.column_stack([np.ones(len(a)),(a[controls]-b[controls]).to_numpy(float)])
    for y in OUTCOMES:
        print(model,y,controls)
        stats = estimate(X,(a[y]-b[y]).to_numpy(float),a.firm)
        prefix = [y,model,len(a),a.firm.nunique(),a[y].mean(),b[y].mean()] if main else [model,y]
        yield prefix+stats

def pipeline():
    verify()
    ids,flow,s = select()
    panel,individual = construct(s)
    pair = split(panel)
    desc,paired = summarize(pair)
    tail = 'gap se lo hi p adjR2'.split()
    main = [row for m,c in [('base',BASE),('extended',BASE+EXTRA)] for row in regress(pair,c,m,True)]
    tables = dict(flow=flow,identification=ids,panel=panel,descriptive=desc,paired=paired,
                  models=pd.DataFrame(main,columns='outcome model n G first second'.split()+tail))
    for key,fields in [('by_model',['score']),('by_model_own',list(FIELDS))]:
        print(key)
        rows = []
        for m,v in individual.items():
            p = panel.copy()
            p[fields] = v[fields]
            rows.extend(regress(split(outcomes(p)),BASE,m))
        tables[key] = pd.DataFrame(rows,columns=['model','outcome']+tail)
    return tables
