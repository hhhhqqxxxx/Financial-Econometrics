from pathlib import Path
import shutil,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'C_Check'))
import Comparator as c
shutil.copyfile(root/'冻结底稿/SHA256.txt',c.C/'SHA256.txt')
sources={'C':c.independent()}
for name,path in zip('AB',c.roots):
    sources[name]={t:c.read(path/'out'/(t+'.csv'),c.spec[t]) for t in c.tables}
c.compare(sources)
print('PASS')
