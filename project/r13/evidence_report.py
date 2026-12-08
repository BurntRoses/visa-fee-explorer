"""Publish investigation coverage and source-based activity without merging overlapping margins."""
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path
import sqlite3
from build import OUT,ROOT,export

def activity(db):
    # One explicit source, event, geography and scope per series; no mixed margins.
    specs=[
        ('USA','中国大陆 · 全部非移民签证签发','us-wayback.xlsx','China - mainland','issued','visas',''),
        ('USA','全球 · 非移民签证申请人数估算','usr6_gao_figure3_applications','World','estimated_applicants_from_fee_collections','applicants_estimated',''),
        ('USA','全球 · 非移民签证审理','usr6_gao_figure4_adjudications','World','adjudicated','adjudications',''),
        ('AUS','中国大陆 · 境外学生签证递交','au-student-lodged.xlsx','China, Peoples Republic of (excl SARs)','lodged','applicants',"AND category LIKE '% | Outside Australia'"),
        ('GBR','中国大陆 · 境外访客签证申请','gb-vis-sep2026.xlsx','China','Applications','applications',"AND category='Visitor | Visitor | Visitor | All'"),
        ('CAN','中国来源 · 临时居民受理人数（含延期）','r12_ircc_received_sep2026',"People's Republic of China",'received','persons',''),
        ('CAN','中国来源 · 临时居民处理人数（含延期）','r12_ircc_processed_sep2026',"People's Republic of China",'processed','persons',''),
        ('COL','中国护照 · 签证签发','amx6_co_nationality_month','CHINA','issued','visas',''),
        ('KOR','驻外使领馆 · 全球签证签发','kr-nabo-2026.pdf','World','issued_at_overseas_posts','visas',''),
        ('KOR','中国籍 · 签证签发认可证',None,'중국','visa_issuance_approval_certificate','certificates',''),
        ('JPN','中国大陆 · 签证签发',None,'中国','issued','visas',"AND geo_basis='nationality_or_region'"),
        ('CHN','全国 · 外国人签证证件',None,'全国','签发外国人签证证件','证件次','')]
    rows=[]
    for receiver,label,src,geo,event,unit,special in specs:
        q="""SELECT report_year AS year,period_type,source,COUNT(*) cells,COUNT(value) known,
            COUNT(DISTINCT period) periods,SUM(value) quantity,MIN(locator) example,MIN(quality) quality
            FROM observation_year WHERE receiver=? AND geography=? AND event=? AND unit=? """
        args=[receiver,geo,event,unit]
        if src:q+=' AND source=?';args.append(src)
        for r in db.execute(q+special+' GROUP BY report_year,period_type,source ORDER BY report_year',args):
            year,period,source,n,k,periods,qty,loc,quality=r
            if year>2025:continue
            full=periods==({'calendar_month':12,'calendar_quarter':4}.get(period,1)) and n==k
            # Sparse administrative series report only nonempty cells. Check coverage at source level
            # before exposing a full-year number. An absent month is not automatically zero.
            if receiver=='USA' and db.execute("select 1 from observation where source=? and geography=? and period=? and quality!='published' limit 1",(source,geo,f'FY{year}')).fetchone():full=False
            link=db.execute('SELECT url FROM source WHERE id=?',(source,)).fetchone()[0]
            rows.append(dict(receiver=receiver,label=label,year=year,period_type=period,quantity=qty if full else None,known_subtotal=qty,unit=unit,source=source,url=link,geography=geo,event=event,cells=n,known=k,periods=periods,locator=loc,filter=special.removeprefix('AND '),quality=quality))
    return rows


def save(name,rows):
    if not rows:return
    with (OUT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def reports(db):
    native=activity(db)
    save('原表活动量选读',native)
    export(db,'有效观测范围',"""SELECT receiver,report_year,period_type,geo_basis,event,unit,source,
    COUNT(*) cells,COUNT(value) published_cells,SUM(value IS NULL) withheld_or_missing,COUNT(DISTINCT period) periods,
    COUNT(DISTINCT category) raw_categories FROM observation_year GROUP BY 1,2,3,4,5,6,7""")
    export(db,'归属与严格比较资格',"""SELECT c.receiver,c.year,c.category,c.legacy_status,
    CASE WHEN l.n IS NULL THEN '无该类模型分项' ELSE '仅已建模部分' END legacy_amount_status,
    l.n components,l.amount,l.unknown, CASE WHEN l.amount>0 THEN l.unknown/l.amount END unknown_fraction,
    '缺少全路线共同核心费用' full_route_status FROM coverage c LEFT JOIN
    (SELECT receiver,year,category,count(*) n,sum(cny) amount,sum(CASE WHEN payer='UNK' THEN cny ELSE 0 END) unknown
     FROM legacy_flow GROUP BY 1,2,3) l USING(receiver,year,category) ORDER BY c.receiver,c.year,c.category""")
    export(db,'加拿大版次修订',"""SELECT a.geography,a.period,a.event,a.value old_value,b.value revised_value,a.quality old_status,b.quality revised_status,
    a.source old_source,a.locator old_cell,b.source revision_source,b.locator revision_cell FROM observation a JOIN observation b
    ON b.receiver='CAN' AND b.geography=a.geography AND b.period=a.period AND b.event=a.event AND b.category=a.category
    WHERE a.source IN ('ca_tr-intake','ca_tr-processed') AND b.source IN ('r12_ircc_received_sep2026','r12_ircc_processed_sep2026')
    AND a.value IS NOT b.value ORDER BY a.period,a.event,a.geography""")
    # These records explicitly record whether each year has newly inspected evidence.
    gathered=defaultdict(set)
    for code,year,source in db.execute('SELECT DISTINCT receiver,report_year,source FROM observation_year UNION SELECT receiver,year,source FROM account'):
        gathered[code,year].add(source)
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='bounded_observation'").fetchone():
        for code,year,source in db.execute('SELECT receiver,cast(substr(end,1,4) as INTEGER),source FROM bounded_observation'):gathered[code,year].add(source)
    for code,year,source in db.execute('SELECT DISTINCT receiver,cast(substr(effective,1,4) as INTEGER),source FROM fee_schedule WHERE effective IS NOT NULL'):gathered[code,year].add(source)
    gathered['TUR',2025].add('tr-gib-2025.pdf')
    previous=defaultdict(set)
    for code,y,ids in db.execute('select receiver,year,source_ids from coverage'):previous[code,y].update(json.loads(ids))
    rows=[]
    for c,name,region in db.execute("select code,name,region from jurisdiction where kind='country_or_jurisdiction' order by code"):
        for year in sorted(set(range(2011,2026))|{y for code,y in gathered if code==c}):
            src=gathered[c,year];old=previous[c,year]
            status='原表已提取，覆盖限定于所列来源' if src else '仅继承旧版来源，独立调查待完成' if old else '待逐国调查'
            rows.append(dict(code=c,name=name,region=region,year=year,status=status,checked_on='2026-12-09' if src else None,
                             inspected_sources='|'.join(sorted(src)),legacy_sources='|'.join(sorted(old)),gap='未证实完整付费国籍与全类别金额',complete_offshore_core=False))
    save('各国逐年调查档案',rows)
    return native

if __name__=='__main__':
    with sqlite3.connect(OUT/'visa-r13.sqlite') as db:reports(db)
