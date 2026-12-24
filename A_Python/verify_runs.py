import sys
sys.dont_write_bytecode=True
from pipeline import ROOT, verify, require, digest, THIRD
import pandas as pd

verify()
runs = sorted((ROOT/'logs').glob('*/outputs.sha256'))[-2:]
a,b = runs
print(a,b)
require(a.read_bytes()==b.read_bytes(),'manifest difference')
for path in runs:
    require((path.parent/'run.log').read_text('utf8').strip().endswith('PASS'),'run status')
    for line in path.read_text('utf8').splitlines():
        h,rel = line.split()
        require(digest(path.parent/rel)==h==digest(ROOT/rel),'hash mismatch')
        require((a.parent/rel).read_bytes()==(b.parent/rel).read_bytes(),'byte mismatch')
        print('verified',line)
def read(name):
    return pd.read_csv(ROOT/name,dtype=str,na_filter=False)
r = read('input/irm_full_raw.csv').set_index('esId')
s = read('input/三模型汇总.csv')['留言ID'].unique()
k = read('out/identification.csv').set_index('id').kind
print(k.value_counts())
x = r.loc[s]
print('scored',len(x))
for label,mask in [('excluded',k.loc[s].eq('excluded')),('blank',x.a.str.strip().eq('')),('third',x.q.str.contains(THIRD))]:
    drop = mask.loc[x.index]
    print(label,drop.sum())
    x = x.loc[~drop]
require(set(x.index)==set(read('out/panel.csv').id),'sample')
print('matched',len(x),'PASS')
