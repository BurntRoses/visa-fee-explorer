"""Generate reproducible matrices, evidence maps and a release decision from the SQLite database."""
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import re
import sqlite3
from build import OUT, export
from evidence_report import save


def general_category(code,raw,source):
    if code=='GBR':
        top=raw.split(' | ')[0]
        return {'Visitor':'visitor','Study':'student','Work':'work','Family':'family','Transit':'transit'}.get(top,'other_or_unresolved')
    if code=='AUS':
        if source=='au-student-lodged.xlsx':return 'student'
        if source=='au-temp-graduate.xlsx':return 'post_study_work'
        return {'Family':'family','Child':'family','Skilled':'skilled_migration','Special Eligibility':'other_migration','Family stream':'family','Skill stream':'skilled_migration'}.get(raw.split(' | ')[0],'other_or_unresolved')
    if raw=='schengen_uniform_short_stay':return 'short_stay_mixed_purposes'
    if code=='USA':
        cls=raw.replace('-','')
        if re.fullmatch(r'[FM][123]',cls):return 'student' if cls[-1]=='1' else 'student_dependant'
        if cls in ('B1','B2','B1,2','B1/B2'):return 'visitor'
    if code=='NZL' and raw in ('student','work','visitor'):return raw
    if code=='CAN' and raw=='visitor V-1':return 'visitor'
    if code=='CAN' and raw=='new study permits':return 'student_permit'
    return 'mixed_or_unresolved'


def generate(db):
    from conditional import store
    store(db)
    db.execute('CREATE TABLE IF NOT EXISTS class_map(receiver TEXT,raw_class TEXT,source TEXT REFERENCES source(id),unified_class TEXT,PRIMARY KEY(receiver,raw_class,source))')
    db.execute('DELETE FROM class_map')
    for c,raw,s in db.execute('SELECT DISTINCT receiver,category,source FROM selected_observation'):
        db.execute('INSERT INTO class_map VALUES(?,?,?,?)',(c,raw,s,general_category(c,raw,s)))
    db.commit()
    export(db,'原始类别映射','SELECT * FROM class_map ORDER BY receiver,source,raw_class')
    export(db,'英国两版季度修订',"""WITH v AS (SELECT period,geography,category,event,source,sum(value) n FROM observation
      WHERE source IN ('uk_entry_clearance_jun2026','gb-vis-sep2026.xlsx') AND substr(period,1,4)<='2025' GROUP BY 1,2,3,4,5),
      p AS (SELECT period,geography,category,event,max(CASE WHEN source='uk_entry_clearance_jun2026' THEN n END) june,
      max(CASE WHEN source='gb-vis-sep2026.xlsx' THEN n END) september FROM v GROUP BY 1,2,3,4)
      SELECT * FROM p WHERE june IS NOT september ORDER BY period,geography,category,event""")
    export(db,'固定原期财政账户',"""SELECT * FROM account WHERE method IN ('official_receipts','recognized_revenue') ORDER BY receiver,scope,method,currency,period_type,year""")
    export(db,'全部已核费率快照','SELECT * FROM fee_schedule ORDER BY receiver,effective,raw_class')
    export(db,'美国原表异常',"SELECT period,geography,category,value,locator,quality FROM observation WHERE source='us-wayback.xlsx' AND quality<>'published' ORDER BY period,geography,category")
    # Dense cells explicitly carry a missing value; separate the few eligible narrow-scope fees.
    query=db.execute('SELECT * FROM global_core_matrix ORDER BY year,payer,receiver')
    with (OUT/'全球年度双边核心费用矩阵.csv.gz').open('wb') as out, gzip.GzipFile(fileobj=out,mode='wb',mtime=0) as gz, io.TextIOWrapper(gz,encoding='utf-8-sig',newline='') as text:
        w=csv.writer(text);w.writerow(c[0] for c in query.description);w.writerows(query)
    rows=[]
    for path in sorted((OUT.parent/'sources').glob('*.json')):
        try:log=json.loads(path.read_bytes())
        except ValueError:continue
        if not isinstance(log,list):continue
        for rec in log:
            if 'url' not in rec:continue
            f=rec.get('file') or str(rec.get('year',''));valid=bool(rec.get('sha256'))
            result='有校验值的归档' if valid else str(rec.get('status','未确认'))
            if f=='th-mutual.html':result='维护页面，未作为条约依据'
            if f=='us-wayback.xlsx':result='政府工作表，经 Internet Archive 取回'
            rows.append(dict(register=path.name,file=f,url=rec['url'],result=result,sha256=rec.get('sha256'),accessed=rec.get('accessed'),original_country_search_complete=False))
    save('来源检索与失败记录',rows)

if __name__=='__main__':
    with sqlite3.connect(OUT/'visa-r13.sqlite') as db:generate(db)
