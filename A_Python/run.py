import sys
import os
import platform
import traceback
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime
from pathlib import Path
from importlib.metadata import version

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True

def run(folder):
    print(datetime.now().astimezone(),sys.version,sys.executable,platform.platform(),sys.argv)
    for package in ['numpy','pandas','statsmodels','scipy','patsy','packaging','python-dateutil','six','tzdata','pytz']:
        print(package,version(package))
    import pipeline as p
    import tests
    import pandas as pd
    for path in sorted(ROOT.glob('*.py')):
        print(p.digest(path),path.name)
    tables = p.pipeline()
    suite = unittest.defaultTestLoader.loadTestsFromModule(tests)
    p.require(unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful(),'tests failed')
    tests.check_tables(tables)
    print('table checks passed')
    snapshot = folder/'out'
    snapshot.mkdir()
    lines = []
    for key,df in sorted(tables.items()):
        path = snapshot/(key+'.csv')
        df.to_csv(path,index=False,encoding='utf-8',float_format='%.17g',lineterminator='\n')
        back = pd.read_csv(path,dtype={'id':str,'firm':str},float_precision='round_trip')
        pd.testing.assert_frame_equal(df,back,check_dtype=False,check_exact=True)
        lines.append(f'{p.digest(path)}  out/{path.name}\n')
        print(path.name,len(df),lines[-1].strip())
        if key not in ['panel','identification']:
            print(df.to_string(index=False))
    (folder/'outputs.sha256').write_text(''.join(lines),encoding='utf8',newline='\n')
    p.verify()
    out = ROOT/'out'
    out.mkdir(exist_ok=True)
    for path in snapshot.iterdir():
        dest = out/path.name
        tmp = folder/(path.name+'.tmp')
        tmp.write_bytes(path.read_bytes())
        os.replace(tmp,dest)
        p.require(p.digest(dest)==p.digest(path),'output copy')
    print(datetime.now().astimezone(),'PASS')

if __name__=='__main__':
    folder = ROOT/'logs'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    folder.mkdir(parents=True)
    print(folder,flush=True)
    with (folder/'run.log').open('x',encoding='utf8',buffering=1) as log:
        with redirect_stdout(log),redirect_stderr(log):
            try:
                run(folder)
            except BaseException:
                traceback.print_exc()
                raise
    print('PASS')
