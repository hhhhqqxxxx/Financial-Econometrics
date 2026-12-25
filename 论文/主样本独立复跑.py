# -*- coding: utf-8 -*-
"""三审：主样本 1,812 的独立复跑（从冻结输入重建，不复用 make_scoring_table 的切分结果）"""
import re
import warnings
import pandas as pd
import numpy as np
import statsmodels.api as sm

warnings.filterwarnings('ignore')
L = []


def P(s=''):
    print(s)
    L.append(s)


# ---------- 本稿识别规则（抄自 crawl_irm.py，带 re.S） ----------
NUMBERED = re.compile(
    r'(?:①|[（(]1[)）]|(?<!\d)1[、.．:：]|一[、是]).*?'
    r'(?:②|[（(]2[)）]|(?<!\d)2[、.．:：]|二[、是])', re.S)
CUES = '是否|有无|多少|何时|如何|为什么|为何|哪些|怎样|什么|吗|能否'
THIRD = re.compile(r'③|[（(]3[)）]|(?<!\d)3[、.．:：]|三[、是]')
NUM_SPLIT = re.compile(
    r'(?:①|[（(]1[)）]|(?<!\d)1[、.．:：]|一[、是])(.*?)'
    r'(?:②|[（(]2[)）]|(?<!\d)2[、.．:：]|二[、是])(.*)', re.S)
CUE_RE = re.compile(CUES)


def classify(q):
    if not isinstance(q, str) or not q.strip():
        return None
    bits = re.split('[？?]+', q)
    parts = [u.strip() for u in bits if u.strip()]
    if len(bits) == 3 and len(parts) == 2:
        return ('short' if len(q) <= 100 else 'long'), parts
    if NUMBERED.search(q):
        return 'numbered', parts
    if len(bits) == 1 and len(re.findall(CUES, q)) == 2:
        return 'implicit', parts
    return None


def split_text(q, kind):
    if kind in ('short', 'long'):
        p = [u.strip() for u in re.split('[？?]+', q) if u.strip()]
        return (p, '问号切分') if len(p) == 2 else (None, '无法切分')
    if kind == 'numbered':
        m = NUM_SPLIT.search(q)
        if m:
            a, b = m.group(1).strip(), m.group(2).strip()
            if a and b:
                return (a, b), '编号切分'
        return None, '无法切分'
    hits = list(CUE_RE.finditer(q))
    if len(hits) == 2:
        cut = hits[1].start()
        a, b = q[:cut].strip(), q[cut:].strip()
        if a and b:
            return (a, b), '疑问词切分'
    return None, '无法切分'


SEED = 20261223
N_SAMPLE = 2000
MF = ['F_前瞻', 'Q_量化要求', 'E_解释要求', 'S_敏感事项']

P('=' * 72)
P('主样本独立复跑（从 irm_full_raw.csv + 三模型汇总.csv 重建）')
P('=' * 72)

# ---------- 步骤1：从原始问答识别候选 ----------
raw = pd.read_csv('irm_full_raw.csv', dtype=str).fillna('')
P('\n【步骤1】原始问答 %d 条，%d 家' % (len(raw), raw.stockCode.nunique()))
cands = []
for r in raw.itertuples():
    hit = classify(r.q)
    if hit:
        kind, parts = hit
        cands.append(dict(esId=r.esId, stockCode=r.stockCode,
                          companyShortName=r.companyShortName, pubDate=r.pubDate,
                          kind=kind, nparts=len(parts), q=r.q, a=r.a))
dual = pd.DataFrame(cands)
P('  双问候选 %d 条 (%.2f%%)，%d 家'
  % (len(dual), 100 * len(dual) / len(raw), dual.stockCode.nunique()))
P('  按 kind: %s' % dual.kind.value_counts().to_dict())

# ---------- 步骤2：筛选链 ----------
P('\n【步骤2】筛选链')
n0 = len(dual)
dual = dual[dual.a.str.len() > 0]
P('  已获回复: %d 条（剔除 %d）' % (len(dual), n0 - len(dual)))
n1 = len(dual)
dual = dual[~dual.q.str.contains(THIRD, regex=True, na=False)]
P('  剔除第三项标记: %d 条（剔除 %d）' % (len(dual), n1 - len(dual)))
pool = dual.copy()
P('  抽样池 %d 条' % len(pool))
P('  池内按 kind: %s' % pool.kind.value_counts().to_dict())

# ---------- 步骤3：分层抽样（复刻 make_scoring_table 的写法） ----------
P('\n【步骤3】分层抽样，种子 %d，目标 %d' % (SEED, N_SAMPLE))
parts = []
for k, g in pool.groupby('kind'):
    n = max(1, round(N_SAMPLE * len(g) / len(pool)))
    parts.append(g.sample(n=min(n, len(g)), random_state=SEED))
    P('  层 %-9s 池 %5d  抽 %5d  (%.1f%%)' % (k, len(g), min(n, len(g)), 100 * min(n, len(g)) / len(g)))
samp = pd.concat(parts).sample(frac=1, random_state=SEED).head(N_SAMPLE)
P('  抽中 %d 条' % len(samp))

# ---------- 步骤4：切分并剔除疑问词 ----------
P('\n【步骤4】切分并剔除疑问词切分')
rows = []
for r in samp.itertuples():
    pair, how = split_text(r.q, r.kind)
    if not pair:
        continue
    for pos, txt in zip((1, 2), pair):
        rows.append(dict(留言ID=r.esId, pos=pos, 股票代码=r.stockCode,
                        切分方式=how, 诉求原文=txt, 提问时间=r.pubDate))
sc = pd.DataFrame(rows)
P('  切分后 %d 项 / %d 条留言' % (len(sc), sc['留言ID'].nunique()))
P('  按切分方式: %s' % sc['切分方式'].value_counts().to_dict())
n_before = sc['留言ID'].nunique()
sc = sc[sc['切分方式'] != '疑问词切分']
P('  剔除疑问词切分后: %d 条（剔除 %d 条）'
  % (sc['留言ID'].nunique(), n_before - sc['留言ID'].nunique()))
P('  最终主样本 %d 条 / %d 项 / %d 家'
  % (sc['留言ID'].nunique(), len(sc), sc['股票代码'].nunique()))
P('  切分方式（诉求层面）: %s' % sc['切分方式'].value_counts().to_dict())

# ---------- 步骤5：合并三模型评分 ----------
P('\n【步骤5】合并三模型评分并多数投票')
NAMES = ['A_GPT6.3', 'B_豆包', 'C_DeepSeekV4']
FIELDS = dict(score='score', F='F_前瞻', Q='Q_量化要求', E='E_解释要求', S='S_敏感事项')
three = pd.read_csv('三模型汇总.csv', dtype=str).fillna('')
P('  三模型汇总 %d 项' % len(three))
keep_cols = ['留言ID', 'pos'] + ['模型%s_%s' % (m, s) for m in NAMES for s in FIELDS.values()]
three = three[keep_cols].copy()
three['pos'] = three['pos'].astype(int)
for c in keep_cols[2:]:
    three[c] = pd.to_numeric(three[c], errors='coerce')
pan = sc.merge(three, on=['留言ID', 'pos'], how='inner', validate='one_to_one')
P('  合并后 %d 项（应为 %d）' % (len(pan), len(sc)))
assert len(pan) == len(sc), '评分表与主样本不匹配'


def vote(a):
    x, y, z = a.T
    return np.where((x == y) | (x == z), x,
                    np.where(y == z, y, np.median(a, axis=1))).astype(int)


for f, suf in FIELDS.items():
    pan[f] = vote(np.column_stack([pan['模型%s_%s' % (m, suf)] for m in NAMES]))
P('  多数投票完成')
MF = list('FQES')

# ---------- 步骤6：重算正文主表 ----------
P('\n' + '=' * 72)
P('【步骤6】重算正文主表，与正文数字比对')
P('=' * 72)
pan['broad'] = (pan['score'] >= 3).astype(int)
pan['strict'] = (pan['score'] == 4).astype(int)
f1 = pan[pan.pos == 1].set_index('留言ID').sort_index()
f2 = pan[pan.pos == 2].set_index('留言ID').sort_index()
assert f1.index.equals(f2.index) and f1['股票代码'].equals(f2['股票代码'])
firm = f1['股票代码'].values
n = len(f1)
P('配对 %d 条，公司 %d 家' % (n, len(set(firm))))

P('\n--- 表4 覆盖情况 ---')
for y, nm in [('broad', '实质回应'), ('strict', '完整回应')]:
    a, b = f1[y], f2[y]
    none = ((a == 0) & (b == 0)).sum()
    o1 = ((a == 1) & (b == 0)).sum()
    o2 = ((a == 0) & (b == 1)).sum()
    both = ((a == 1) & (b == 1)).sum()
    p1, p2 = a.mean(), b.mean()
    D = (a != b).mean()
    D0 = p1 * (1 - p2) + (1 - p1) * p2
    phi = np.corrcoef(a, b)[0, 1]
    P('  %s: 均未达标 %d / 仅首问 %d / 仅次问 %d / 均达标 %d'
      % (nm, none, o1, o2, both))
    P('    p1=%.4f p2=%.4f 原始位置差 %+.2fpp  D=%.2f%% D0=%.2f%% D-D0=%+.2fpp phi=%.4f'
      % (p1, p2, 100 * (p1 - p2), 100 * D, 100 * D0, 100 * (D - D0), phi))
    P('    仅一问达标中首问占 %.2f%%' % (100 * o1 / (o1 + o2)))

P('\n--- 表6/表7 主回归（基准与扩展） ---')


def pairreg(ycol, cols):
    y = (f1[ycol] - f2[ycol]).values.astype(float)
    X = pd.DataFrame({'const': np.ones(n)})
    for c in cols:
        X[c] = (f1[c] - f2[c]).values.astype(float)
    X.index = range(n)
    r = sm.OLS(y, X).fit(cov_type='cluster',
                         cov_kwds={'groups': firm, 'use_correction': True,
                                   'df_correction': True}, use_t=True)
    ci = np.asarray(r.conf_int())
    return (100 * r.params['const'], 100 * r.bse['const'],
            100 * ci[0, 0], 100 * ci[0, 1], r.pvalues['const'],
            r.rsquared, r.rsquared_adj)


for y, nm in [('broad', '实质'), ('strict', '完整')]:
    for lab, cols in [('基准', MF), ('扩展', MF + ['closed', 'anchor', 'priority', 'length'])]:
        if lab == '扩展':
            for c in ['closed', 'anchor', 'priority', 'length']:
                pan[c] = 0
            # 文本正则构造
            qq = pan.set_index(['留言ID', 'pos'])['诉求原文']
            for c in ['closed', 'anchor', 'priority']:
                pan[c] = 0
            pan['closed'] = pan['诉求原文'].str.contains(
                '是否|有无|能否|有没有|是不是|会不会|吗|可否|能不能').astype(int)
            pan['anchor'] = pan['诉求原文'].str.contains('[0-9]').astype(int)
            pan['priority'] = pan['诉求原文'].str.contains(
                '重要|关键|重点|核心|重大|紧急|迫切|关心|关注|务必').astype(int)
            pan['length'] = np.log(1 + pan['诉求原文'].str.replace(
                r'尊敬的|您好|你好|请问|贵公司|公司|董秘|谢谢|感谢|投资者|[\s，。？！、,!?：:]+',
                '', regex=True).str.len())
            f1 = pan[pan.pos == 1].set_index('留言ID').sort_index()
            f2 = pan[pan.pos == 2].set_index('留言ID').sort_index()
        b, se, lo, hi, p, r2, ar2 = pairreg(y, cols)
        P('  %s %s: beta=%+.2f (se %.2f) CI[%+.2f,%+.2f] p=%.4f R2=%.4f adjR2=%.4f'
          % (nm, lab, b, se, lo, hi, p, r2, ar2))

P('\n--- 表6 基准系数 ---')
f1 = pan[pan.pos == 1].set_index('留言ID').sort_index()
f2 = pan[pan.pos == 2].set_index('留言ID').sort_index()
for y, nm in [('broad', '实质'), ('strict', '完整')]:
    yv = (f1[y] - f2[y]).values.astype(float)
    X = pd.DataFrame({'const': np.ones(n)})
    for c in MF:
        X[c] = (f1[c] - f2[c]).values.astype(float)
    X.index = range(n)
    r = sm.OLS(yv, X).fit(cov_type='cluster',
                          cov_kwds={'groups': firm, 'use_correction': True,
                                    'df_correction': True}, use_t=True)
    P('  %s:' % nm)
    for c in X.columns:
        P('    %-10s %+7.2f (se %5.2f) p=%.4f'
          % (c, 100 * r.params[c], 100 * r.bse[c], r.pvalues[c]))

P('\n--- 得分差分布 ---')
df_ = (f1['score'] - f2['score'])
P('  %s' % df_.value_counts().sort_index().to_dict())
P('  均值 %+.4f 标准差 %.4f；首问更高 %d / 次问更高 %d / 同分 %d'
  % (df_.mean(), df_.std(), (df_ > 0).sum(), (df_ < 0).sum(), (df_ == 0).sum()))

P('\n--- 样本构成 ---')
P('  提问时间范围: %s 至 %s' % (pan['提问时间'].min()[:10], pan['提问时间'].max()[:10]))
P('  公司数 %d' % pan['股票代码'].nunique())

with open('三审补数_三_主样本复跑.txt', 'w', encoding='utf-8') as fo:
    fo.write('\n'.join(L))
print('\n已输出 三审补数_三_主样本复跑.txt')
