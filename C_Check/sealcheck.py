from pathlib import Path
import csv, hashlib, re, sys, datetime
C=Path(__file__).resolve().parent
roots=[C.parent/x for x in ('A_Python','B_R')]
tables='flow identification panel descriptive paired models by_model by_model_own'.split()
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest(p):
    d={}
    for s in p.read_text(encoding='utf-8-sig').splitlines():
        h,k=s.split('  ',1)
        if not re.fullmatch('[a-f0-9]{64}',h) or k in d or not (p.parent/k).resolve().is_relative_to(p.parent):
            raise ValueError(s)
        d[k]=h
    return d
def save(name,rows):
    with (C/name).open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows(rows)
def verify():
    frozen=manifest(C/'SHA256.txt')
    frozen['SHA256.txt']=sha(C/'SHA256.txt')
    errors=[]
    checks=[['project','path','expected','observed','frozen']]
    for k,h in frozen.items():
        if k.endswith('.md') and sha(C/k)!=h: errors.append(k)
    for root in roots:
        seal=root/'SEALED.sha256'
        d=manifest(seal)
        checks.append([root.name,seal.name,'',sha(seal),''])
        files={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p!=seal and not (root==roots[0] and p.parent==root/'__pycache__' and p.suffix=='.pyc')}
        required={'input/'+k for k in frozen}|{'out/'+k+'.csv' for k in tables}
        print(root.name,len(d),'extra',files-d.keys())
        for k in sorted(files|d.keys()|required):
            ref=frozen.get(k[6:],'') if k.startswith('input/') else ''
            h=sha(root/k) if k in files and k in d else ''
            checks.append([root.name,k,d.get(k),h,ref])
            if not h or h!=d.get(k) or (ref and h!=ref): errors.append((root.name,k))
    save('封存核验.csv',checks)
    if errors: raise SystemExit(str(errors))
if __name__=='__main__': verify()
