import re
from difflib import SequenceMatcher

def audit_text(d):
    for col in ['q','a','诉求原文','管理层回复']:
        print(col, {repr(s):int(d[col].str.count(re.escape(s)).sum()) for s in ['\r','\n','"','\\n','\\r','\\"','\\\\','\ufffd']})
    for i,(x,y) in enumerate(zip(d['诉求原文'],d.q)):
        if x not in y:
            print('nonliteral row index',i,'request/raw lengths',len(x),len(y),
                  'whitespace normalized substring',re.sub(r'\s','',x) in re.sub(r'\s','',y),
                  'matching blocks',SequenceMatcher(None,x,y,autojunk=False).get_matching_blocks()[:10])

if __name__=='__main__':
    from inspect_inputs import d,raw
    audit_text(d)
    print('blank secid vs bare id', (raw.secid.eq('')!=~raw.esId.str.contains('_')).sum(),
          'matched bare rows', (~d.esId.str.contains('_')).sum())
