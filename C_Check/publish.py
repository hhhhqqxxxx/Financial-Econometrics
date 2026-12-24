from sealcheck import C,sha
import pymupdf as pdf
def analysis():
    doc=pdf.open()
    page=doc.new_page(width=595.276,height=841.89)
    ink=(.08,.17,.26)
    teal=(.02,.41,.42)
    font='C:/Windows/Fonts/msyh.ttc'
    f=pdf.Font(fontfile=font)
    page.insert_font(fontname='yh',fontfile=font)
    def put(x,y,text,size=11,color=ink):
        assert x+f.text_length(text,fontsize=size)<565,text
        page.insert_text((x,y),text,fontname='yh',fontsize=size,color=color)
    def block(y,title,*rows):
        put(45,y,title,14,teal)
        for i,s in enumerate(rows): put(45,y+24+19*i,s,10.6)
    page.draw_rect((44,41,551,44),fill=teal,color=None)
    put(45,68,'金融计量学    /    双 Harness 独立复现                                      C 组审计     01 / 01',10,teal)
    put(44,108,'双 Harness 实证结果差异分析',23)
    put(45,139,'八张表中有 99 个浮点值末位不同，全部在绝对容差内。两端对 16 个规格的显著性判断一致。',10.5)
    block(180,'01   行序不同，按主键核对后样本完全一致',
    '面板共 3,854 行，其中 3,850 个行号对应的主键不同。若直接按行相减，会把不同留言相互比较。',
    '按完整留言 ID 和位置对齐后，股票代码、投票分数、控制变量及两个结果指标全部一致。',
    '冻结评分覆盖 2,000 对，其中 73 对未通过双问规则。两端和独立重算均保留 1,927 对。')
    block(291,'02   最大差异来自调整后 R² 的数值精度',
    '差异分布在样本标准差和回归统计量中。下表按字段归类，数值均为 A 与 B 的最大绝对差。')
    for i,row in enumerate([['字段','差异数','最大绝对差','是否超差'],['样本标准差','4','1.049 × 10⁻¹⁴','否'],['回归截距与聚类标准误','32','1.90 × 10⁻¹⁶','否'],['区间端点与双侧 p 值','47','8.19 × 10⁻¹⁶','否'],['调整后 R²','16','5.0182 × 10⁻¹⁴','否']]):
        y=333+i*23
        page.draw_rect((44,y,551,y+23),color=None,fill=ink if i==0 else ((.93,.96,.97) if i%2 else (.97,.98,.99)))
        for x,s in zip([54,259,339,478],row):
            put(x,y+16,s.replace(' × 10⁻¹⁴','e-14').replace(' × 10⁻¹⁶','e-16'),10,(1,1,1) if not i else ink)
    for i,s in enumerate([
    '最大差异出现在 DeepSeek 自有控制下的实质回应回归。用整数交叉积和精确分数求得调整后',
    'R² 约为 0.0170861230701223。改用逐项累加残差平方与总离差平方，结果为 0.0170861230701731，',
    '与 R 端仅差约 1.1e-16。累加精度足以解释差距，无法据输出唯一还原底层运算顺序。']):
        put(45,470+i*19,s,10.4)
    block(549,'03   显著性随控制变量改变，两端都能复现',
    '豆包对完整回应的评分保持不变。用多数票控制时，首问优势为 1.34 个百分点，p = 0.09359。',
    '换用豆包自身的四项控制后，优势为 1.63 个百分点，p = 0.04977，95% 区间下限仅为',
    '0.00164 个百分点。该结果对控制变量敏感，不能概括为所有单模型均在 5% 水平显著。')
    block(661,'04   推断设置与验收意见',
    '独立复算按 705 家公司聚类，并用 704 个自由度的 t 分布推断。四个主规格的区间均高于零。',
    '同一规格下，两端结果均符合约定。未发现需要修复的实证程序错误，原封存结果保持不变。',
    '上述结论限于匹配样本内的位置关联，未检验评分的语义准确性或因果关系。')
    page.draw_line((45,773),(550,773),color=teal,width=.7)
    put(45,794,'依据    封存核验.csv   /   一致性汇总.csv   /   独立回归.csv   /   比较日志.txt',9,teal)
    path=C/'双Harness实证结果差异分析.pdf'
    doc.subset_fonts()
    doc.save(str(path),garbage=4,deflate=True)
    doc.close()
    with pdf.open(str(path)) as d:
        assert len(d)==1 and '独立复算' in d[0].get_text()
        d[0].get_pixmap().save(str(C/'分析页预览.png'))
def seal():
    file=C/'C_SHA256.txt'
    paths=sorted(p for p in C.rglob('*') if p.is_file() and p!=file)
    file.write_text(''.join(f'{sha(p)}  {p.relative_to(C).as_posix()}\n' for p in paths),encoding='utf-8')
    for line in file.read_text(encoding='utf-8').splitlines():
        h,k=line.split('  ',1)
        assert sha(C/k)==h
    print(len(paths),sha(file))
if __name__=='__main__':
    analysis()
    seal()
