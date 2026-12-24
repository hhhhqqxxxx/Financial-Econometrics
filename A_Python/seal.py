import hashlib
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
seal = root/'SEALED.sha256'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

if sys.argv[1:]==['--create']:
    files = sorted(p for p in root.rglob('*') if p.is_file() and p!=seal
                   and not {'.git','__pycache__'}.intersection(p.relative_to(root).parts))
    with seal.open('x',encoding='utf8',newline='\n') as f:
        for p in files:
            f.write(f'{digest(p)}  {p.relative_to(root).as_posix()}\n')
elif sys.argv[1:]:
    raise SystemExit('usage: python seal.py [--create]')
entries = seal.read_text('utf8').splitlines()
for line in entries:
    expected,name = line.split('  ',1)
    path = (root/name).resolve()
    if not path.is_relative_to(root) or digest(path)!=expected:
        raise SystemExit('failed '+name)
print('SHA256 PASS',len(entries))
