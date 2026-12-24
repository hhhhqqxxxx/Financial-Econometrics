import pandas as pd
from pathlib import Path
import hashlib
for line in Path('input/SHA256.txt').read_text('utf-8-sig').splitlines():
    h,name=line.split()
    assert hashlib.sha256((Path('input')/name).read_bytes()).hexdigest()==h
for path in Path('input').glob('*.csv'):
    df=pd.read_csv(path,dtype=str,na_filter=False)
    print(path,df.shape)
    for c,x in df.items():
        print(c,x.nunique(),x.str.strip().eq('').sum(),x.str.contains(r'\\').sum(),x.str.contains('\n').sum(), x.value_counts().to_dict() if x.nunique()<12 else '')
    if 'esId' in df: raw=df
    else: scores=df
print(raw.stockCode.str.len().value_counts(),scores['股票代码'].str.len().value_counts())
print(raw.esId.str.replace(r'\d+','N',regex=True).value_counts().head())
d=scores.merge(raw,left_on='留言ID',right_on='esId',how='left')
print('missing',d.esId.isna().sum(),'firm differences',(d.stockCode!=d['股票代码']).sum())
print('reply differences',(d.a!=d['管理层回复']).sum(),(d.a.str.strip()!=d['管理层回复'].str.strip()).sum())
print('request substring',sum(x in str(y) for x,y in zip(d['诉求原文'],d.q)))
