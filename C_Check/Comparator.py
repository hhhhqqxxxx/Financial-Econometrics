from sealcheck import *
from collections import Counter
from decimal import Decimal as D
import math, numpy as np, scipy
from scipy.special import betainc,betaincinv
from contextlib import redirect_stdout

spec=dict(zip(tables, [s.split() for s in [
'stage n','id kind','id pos firm score F Q E S closed anchor priority length broad strict',
'outcome pos n mean sd min max','outcome n p1 p2 gap D reference D_minus_reference',
'outcome model n G first second gap se lo hi p adjR2']+['model outcome gap se lo hi p adjR2']*2]))
keys=dict(zip(tables,[s.split() for s in ['stage','id','id pos','outcome pos','outcome']+['outcome model']*3]))
ints=set('n G pos score F Q E S closed anchor priority broad strict min max'.split())
strings=set('id firm model stage kind outcome'.split())
tol=D('1e-10')
def check(ok,*msg):
    if not ok: raise ValueError(msg)
def read(p,cols=None):
    with p.open(encoding='utf-8-sig',newline='') as f:
        r=csv.reader(f,strict=True)
        h=next(r)
        check(len(set(h))==len(h) and (cols is None or h==cols),p,h)
        return [dict(zip(h,row,strict=True)) for row in r]
def evidence():
    for i,root in enumerate(roots):
        d=manifest(root/'SEALED.sha256')
        runs=sorted(p for p in (root/('logs','runs')[i]).iterdir() if p.is_dir())
        if i:
            for run in runs[:-2]: print('development',run.name,(run/'controller.log').read_text(encoding='utf-8-sig'))
            runs=[p for p in runs if p.name in ('20261224_083521_59092','20261224_083556_61912')]
        check(len(runs)==2,runs)
        for run in runs:
            log=(run/('run.log','controller.log')[i]).read_text(encoding='utf-8-sig')
            check(('COMPLETE' in log and log.count(' PASS')==5) if i else log.strip().endswith('PASS'),run)
            if i:
                for stage in 'audit sample variables estimate validate'.split():
                    s=(run/stage/'run.log').read_text(encoding='utf-8-sig')
                    check('PASS '+stage in s and 'R version' in s,stage)
            else:
                for k,h in d.items():
                    if k.endswith('.py') and h in log: print('run source matched',k)
                check('statsmodels 0.14.4' in log,run)
            for t in tables:
                sub=('sample' if t in tables[:2] else 'variables' if t=='panel' else 'estimate') if i else 'out'
                k=(run/sub/(t+'.csv')).relative_to(root).as_posix()
                check(d[k]==d['out/'+t+'.csv'],k)
                print('PASS',root.name,k,d[k])
def independent():
    frozen=manifest(C/'SHA256.txt')
    def source(k):
        p=C.parent/'冻结底稿'/k
        check(sha(p)==frozen[k],k)
        print(k,sha(p))
        return read(p)
    raw=source('irm_full_raw.csv')
    scores=source('三模型汇总.csv')
    check(len(raw)==29471 and len(scores)==4000 and len(scores[0])==20,'input size')
    R={r['esId']:r for r in raw}
    check(len(R)==len(raw) and all(R),'id')
    print('firms',len({r['stockCode'] for r in raw}),'blank secid',sum(not r['secid'] for r in raw),'CR rows/chars',sum(chr(13) in r['q'] for r in raw),sum(r['q'].count(chr(13)) for r in raw))
    out={t:[] for t in tables}
    def add(t,*values):
        out[t].append(dict(zip(spec[t],map(str,values),strict=True)))
    def marker(j):
        return fr"(?:{'①②③'[j-1]}|[（(]{j}[)）]|(?<!\d){j}[、.．:：]|{'一二三'[j-1]}[、是])"
    num=re.compile(marker(1)+'.*?'+marker(2))
    third=re.compile(marker(3))
    def kind(q):
        if sum(bool(x.strip()) for x in re.split('[？?]+',q))==2:
            return 'short' if len(q)<=100 else 'long'
        if num.search(q): return 'numbered'
        if not re.search('[？?]',q) and len(re.findall('是否|有无|多少|何时|如何|为什么|为何|哪些|怎样|什么|吗|能否',q))==2: return 'implicit'
        return 'excluded'
    kinds={k:kind(r['q']) for k,r in R.items()}
    for k,v in kinds.items(): add('identification',k,v)
    identified={k for k in R if kinds[k]!='excluded'}
    replied={k for k in identified if R[k]['a'].strip()}
    kept={k for k in replied if not third.search(R[k]['q'])}
    models=['A_GPT6.3','B_豆包','C_DeepSeekV4']
    votes={}; scored=set(); unusual=[]
    for row in scores:
        k=row['留言ID']; j=int(row['pos'])
        check((k,j) not in votes and j in (1,2) and row['股票代码']==R[k]['stockCode'] and row['管理层回复']==R[k]['a'] and all(row.values()),k)
        scored.add(k)
        if row['诉求原文'] not in R[k]['q']:
            unusual.append((k,j,re.sub(r'\s','',row['诉求原文']) in re.sub(r'\s','',R[k]['q'])))
        a=np.array([[int(row['模型'+m+'_'+f]) for f in ['score','F_前瞻','Q_量化要求','E_解释要求','S_敏感事项']] for m in models])
        check(np.all((a>=0)&(a<=[4,1,1,1,1])),k)
        votes[k,j]=(a,row['诉求原文'])
    check(len(scored)*2==len(votes),'pairs')
    ids=sorted(kept&scored)
    print('kind',Counter(kinds.values()),len(identified),'scored excluded',Counter(kinds[k] for k in scored-kept),'text exceptions',unusual)
    for s,x in zip(['raw','replied','no_third','matched'],[R,replied,kept,ids]): add('flow',s,len(x))
    print(out['flow'])
    rows=[]; ties=0
    for k in ids:
        for j in [1,2]:
            a,q=votes[k,j]
            ties+=len(set(a[:,0]))==3
            med=np.sort(a,axis=0)[1]
            ext=[int(bool(re.search(p,q))) for p in ['是否|有无|能否|有没有|是不是|会不会|吗|可否|能不能','[0-9]','重要|关键|重点|核心|重大|紧急|迫切|关心|关注|务必']]
            ext.append(math.log1p(len(re.sub(r'尊敬的|您好|你好|请问|贵公司|公司|董秘|谢谢|感谢|投资者|[\s，。？！、,!?：:]+','',q))))
            add('panel',k,j,R[k]['stockCode'],*med,*ext,int(med[0]>=3),int(med[0]==4))
            rows.append([*med,*ext])
    print('all distinct',ties)
    n=len(ids)
    _,group=np.unique([R[k]['stockCode'] for k in ids],return_inverse=True)
    G=int(group.max()+1); df=G-1
    z=betaincinv(df/2,.5,.05)
    crit=math.sqrt(df*(1-z)/z)
    print('G df critical',G,df,crit)
    panel=np.array(rows).reshape(n,2,9)
    indiv=np.array([votes[k,j][0] for k in ids for j in (1,2)]).reshape(n,2,3,5)
    fits=[['table','model','outcome','n','G','k','df','CR1','gap','variance','se','lo','hi','p','adjR2','p<0.05']]
    cov=[['table','model','outcome','term','estimate','cov_with','CR1_cov']]
    for yname,threshold in [('broad',3),('strict',4)]:
        Y=(panel[:,:,0]>=threshold).astype(int)
        a,b=map(int,Y.sum(axis=0))
        for j,u in enumerate((a,b),1):
            add('descriptive',yname,j,n,u/n,math.sqrt(u*(n-u)/(n*(n-1))),Y[:,j-1].min(),Y[:,j-1].max())
        discord=int(np.count_nonzero(Y[:,0]!=Y[:,1]))
        ref=(n*(a+b)-2*a*b)/n**2
        add('paired',yname,n,a/n,b/n,(a-b)/n,discord/n,ref,discord/n-ref)
        print(yname,'00 01 10 11',np.bincount(Y@[2,1]))
        def fit(t,m,y,x):
            X=np.column_stack((np.ones(n),x[:,0]-x[:,1]))
            k=X.shape[1]; dy=y[:,0]-y[:,1]
            U,s,Vt=np.linalg.svd(X,full_matrices=False)
            check(s.min()>1e-10,m)
            H=(Vt.T/s)@U.T
            beta=H@dy
            e=dy-X@beta
            influence=np.zeros((G,k))
            np.add.at(influence,group,H.T*e[:,None])
            factor=G*(n-1)/((G-1)*(n-k))
            V=factor*(influence.T@influence)
            gap=beta[0]; se=math.sqrt(V[0,0])
            p=betainc(df/2,.5,df/(df+(gap/se)**2))
            adj=1-(e@e)/(n-k)/np.var(dy,ddof=1)
            if (t,m,yname)==("by_model_own","C_DeepSeekV4","broad"):
                from diagnostics import diagnose
                diagnose(X,dy,group,adj,p,se)
            stats=[gap,se,gap-crit*se,gap+crit*se,p,adj]
            fits.append([t,m,yname,n,G,k,df,factor,gap,V[0,0],*stats[1:],p<.05])
            terms='intercept F Q E S closed anchor priority length'.split()[:k]
            for i,u in enumerate(terms):
                for j,v in enumerate(terms): cov.append([t,m,yname,u,beta[i],v,V[i,j]])
            if t=='models': add(t,yname,m,n,G,a/n,b/n,*stats)
            else: add(t,m,yname,*stats)
        base=panel[:,:,1:5]
        fit('models','base',Y,base)
        fit('models','extended',Y,panel[:,:,1:])
        for i,m in enumerate(models):
            y=(indiv[:,:,i,0]>=threshold).astype(int)
            fit('by_model',m,y,base)
            fit('by_model_own',m,y,indiv[:,:,i,1:])
    save('独立回归.csv',fits)
    save('系数与聚类协方差.csv',cov)
    for t in ['paired','descriptive']: save('C_'+t+'.csv',[spec[t]]+[list(r.values()) for r in out[t]])
    return out

def compare(sources):
    details=[['pair','table','key','column','left','right','absolute','classification','fail']]
    summary=[['pair','table','column','type','common','left_only','right_only','different_text','max_absolute','failed']]
    structure=[['source','table','rows','unique','duplicates','missing','nonfinite','schema']]
    totals=Counter()
    for t in tables:
        indexed={}
        for src,data in sources.items():
            idx={}; invalid=missing=0
            for r in data[t]:
                key=tuple(r[c] for c in keys[t])
                for c,v in r.items():
                    if not v.strip() or v in ('NA','NULL'): missing+=1
                    elif c in ints: check(re.fullmatch('[0-9]+',v),src,t,c,v)
                    elif c not in strings and not D(v).is_finite(): invalid+=1
                idx[key]=r
            count=len(data[t])
            structure.append([src,t,count,len(idx),count-len(idx),missing,invalid,'OK'])
            save('结构核查.csv',structure)
            check(count==len(idx) and not missing and not invalid,structure[-1])
            if t=='flow': check(list(idx)==[(s,) for s in ['raw','replied','no_third','matched']],src)
            indexed[src]=idx
        for pair in ['AB','AC','BC']:
            x,y=[indexed[k] for k in pair]
            common=sorted(x.keys()&y.keys())
            print(t,pair,'common',len(common),'position mismatches',sum(a!=b for a,b in zip(x,y)))
            for k in sorted(x.keys()^y.keys()):
                details.append([pair,t,'|'.join(k),'KEY',k in x,k in y,'','unmatched',1])
                totals['fail']+=1
            for c in spec[t]:
                typ='str' if c in strings else 'int' if c in ints else 'decimal'
                peak=D(0); bad=diff=0
                for k in common:
                    a,b=x[k][c],y[k][c]
                    totals[pair]+=1
                    if a==b: continue
                    diff+=1
                    delta=None if typ=='str' else abs(D(a)-D(b))
                    if delta is not None: peak=max(peak,delta)
                    fail=typ=='str' or delta>(tol if typ=='decimal' else 0)
                    reason='mismatch' if fail else 'format' if delta==0 or float(a)==float(b) else 'roundoff'
                    details.append([pair,t,'|'.join(k),c,a,b,delta,reason,int(fail)])
                    bad+=fail
                    totals[pair+reason]+=1
                totals['fail']+=bad
                summary.append([pair,t,c,typ,len(common),len(x)-len(common),len(y)-len(common),diff,peak,bad])
                print(*summary[-1])
    save('一致性汇总.csv',summary)
    save('逐字段差异.csv',details)
    print(totals)
    for pair in ['AB','AC','BC']:
        print(pair,'peak',max((r for r in details[1:] if r[0]==pair and isinstance(r[6],D)),key=lambda r:r[6],default=None))
    check(not totals['fail'],'review differences')

def main():
    print(datetime.datetime.now().astimezone(),sys.version,np.__version__,scipy.__version__,'atol',tol,'rtol 0')
    verify()
    evidence()
    sources={'C':independent()}
    for name,root in zip('AB',roots):
        sources[name]={t:read(root/'out'/(t+'.csv'),spec[t]) for t in tables}
    compare(sources)
    verify()
    print('PASS',datetime.datetime.now().astimezone())
if __name__=='__main__':
    import traceback
    with (C/'比较日志.txt').open('w',encoding='utf-8') as log,redirect_stdout(log):
        try: main()
        except BaseException:
            traceback.print_exc(file=log)
            raise
