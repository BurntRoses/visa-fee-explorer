"""Build a separate research database and audit outputs without rewriting the R12 release."""
import csv
import gzip
import hashlib
import json
import logging
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import extract as x
import additional
import programs
import expanded

ROOT = x.HERE.parent.parent
OUT = x.HERE/'results'
OUT.mkdir(exist_ok=True)
FROZEN = ROOT/'site/app/data/full-data.json.gz'
DUMP_HASH = '2e2ff0237d98c05881e174249f611bbe390ba94f252991b660f338a82d04d6a9'


def js(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',',':'))


def export(db, name, query):
    cur=db.execute(query)
    with (OUT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(col[0] for col in cur.description)
        w.writerows(cur)


def decision(f):
    method,status=f['method_id'],f['model_status']
    if status=='FY2025_flat_time_proxy_2024_shares':return 'prior_year_nationality_and_fiscal_period'
    if 'budget' in method or 'budget' in status:return 'budget_is_not_outturn'
    if f['receiver']=='USA' and 'allocation' in method:return 'issuance_weights_not_paid_events'
    if 'schengen' in method or method.startswith('sch_consulate'):return 'lodgement_location_not_nationality'
    if f['origin_basis']=='source_country_proxy':return 'source_country_definition_unverified'
    if any(t in method for t in ('entry_stock','prewaiver_new','turkey_channel')):return 'mobility_to_paid_event_assumptions'
    if 'calendar_bridge' in method or 'runrate' in status or 'fiscal' in status:return 'calendar_conversion_or_scope_requires_evidence'
    if f['payer']=='UNK':return 'unallocated_or_incomplete_scope'
    if f['amount_cny']==0:return 'verify_waiver_scope_and_dates' if method=='observed_waiver_zero' else 'zero_component_not_free_route'
    return 'fee_event_exemptions_and_scope_unverified'


def legacy(db,d):
    totals=defaultdict(float)
    known_codes={r['code'] for r in d['world_inventory'] if r['kind']=='country_or_jurisdiction'}
    for f in d['flows']:
        k=(f['year'],f['payer'],f['receiver'])
        totals[k]+=f['amount_cny']
        z=None
        if f['amount_cny']==0:
            z='waiver_claim' if f['method_id']=='observed_waiver_zero' or 'exempt' in f['model_status'] else 'zero_quantity' if f.get('quantity')==0 else 'model_zero'
        db.execute('INSERT INTO legacy_flow VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(f['id'],f['payer'],f['receiver'],f['year'],f['visa_group'],f['visa_type'],f['currency'],f['amount'],f['amount_cny'],f['method_id'],f['origin_basis'],decision(f),z,js(f)))
    for m,c in zip(d['flow_matrix'],d['flow_meta']['annual_checks'],strict=True):
        year=m['year']
        printed=defaultdict(float)
        for row in m['cells']:
            payer=row['payer']
            if payer not in known_codes and payer!='SCH':
                payer='UNK'
            printed[year,payer,row['receiver']]+=row['amount_cny']
        observed={k:v for k,v in totals.items() if k[0]==year}
        x.check(db,f'R12 {year} published routes',set(printed)==set(observed),True)
        x.check(db,f'R12 {year} route cents',all(abs(v-printed[k])<.01 for k,v in observed.items()),True)
        x.check(db,f'R12 {year} annual cents',abs(sum(observed.values())-c['edge_total_cny'])<.01 and c['year']==year,True)
    for r in d['coverage_inventory']:
        reason='未证明境外核心费用、收费事件与已选类别的完整性' if r['source_ids'] else 'R12 底册没有列出该项来源；独立检索待办'
        db.execute('INSERT INTO coverage VALUES(?,?,?,?,?,?,?,?)',(r['code'],r['year'],r['visa_group'],r['status'],js(r['source_ids']),None,0,reason))
    x.check(db,'coverage all jurisdictions',len(known_codes),250)
    x.check(db,'coverage unique dimensions',db.execute('select count(*) from coverage').fetchone()[0],len(known_codes)*15*6)


def register(db,d):
    for s in d['sources']:
        db.execute('INSERT INTO source VALUES(?,?,?,?,?)',(s['source_id'],s.get('url'),s.get('local_path'),s.get('sha256'),s.get('title')))
    for file in ['downloads.json','retrieval-log.json','retrieval-supplement.json','priority-log.json','au-work-family-log.json','kr-tr-log.json','dec09-supplement.json','uk-retry-log.json']:
        for s in json.loads((x.NEW/file).read_bytes()):
            if s.get('sha256'):
                p=x.NEW/s['file']
                x.check(db,'archive '+s['file'],hashlib.sha256(p.read_bytes()).hexdigest(),s['sha256'])
                db.execute('INSERT INTO source VALUES(?,?,?,?,?)',(s['file'],s['url'],str(p.relative_to(x.HERE.parent)),s['sha256'],('维护页面；不得取证' if s['file']=='th-mutual.html' else '政府原件的互联网档案馆快照' if s['file']=='us-wayback.xlsx' else '归档文件，见来源登记及原始用途')))
    for e in d['world_inventory']:
        db.execute('INSERT INTO jurisdiction VALUES(?,?,?,?)',(e['code'],e['name'],e['kind'],e.get('region')))


def exports(db):
    export(db,'R12年度复算',"""SELECT year,sum(cny) modeled_cny,sum(CASE WHEN payer='UNK' THEN cny ELSE 0 END) unallocated_cny,
      sum(CASE WHEN payer='UNK' THEN cny ELSE 0 END)/sum(cny) unallocated_fraction,count(distinct receiver) receivers,count(*) components
      FROM legacy_flow GROUP BY year ORDER BY year""")
    export(db,'R12收款方国籍归属',"""SELECT year,receiver,sum(cny) modeled_cny,sum(CASE WHEN payer='UNK' THEN cny ELSE 0 END) unallocated_cny,
      sum(CASE WHEN payer='UNK' THEN cny ELSE 0 END)/nullif(sum(cny),0) unallocated_fraction FROM legacy_flow GROUP BY year,receiver ORDER BY year,receiver""")
    export(db,'R12双边基线','SELECT * FROM annual_bilateral_r12 ORDER BY year,payer,receiver')
    export(db,'R13已核实自然年金额','SELECT * FROM annual_bilateral_verified ORDER BY year,receiver,payer')
    export(db,'已证实双边分项','SELECT * FROM route_evidence ORDER BY year,payer,receiver')
    export(db,'固定账户面板','SELECT * FROM native_fixed_panel ORDER BY receiver,year')
    export(db,'财政原期实收',"SELECT * FROM account WHERE method='official_receipts' ORDER BY receiver,year")
    export(db,'财政确认收入',"SELECT * FROM account WHERE method='recognized_revenue' ORDER BY receiver,year,scope")
    export(db,'加拿大决算重述','SELECT * FROM account_version ORDER BY account_id,edition')
    export(db,'英国费率原表',"SELECT * FROM fee_schedule WHERE receiver='GBR' ORDER BY effective,source,locator")
    export(db,'国家年份类别调查底册','SELECT c.*,j.name,j.region FROM coverage c JOIN jurisdiction j ON c.receiver=j.code ORDER BY c.receiver,c.year,c.category')
    export(db,'方法审计与金额差异','SELECT year,receiver,method,decision,count(*) components,sum(cny) r12_cny,NULL r13_comparable_cny FROM legacy_flow GROUP BY year,receiver,method,decision ORDER BY year,receiver,method')
    export(db,'美国B类标准费情景',"SELECT * FROM tariff_scenario WHERE receiver='USA' ORDER BY year,payer_label,visa_class")
    export(db,'澳洲境外学生标准费情景',"SELECT * FROM tariff_scenario WHERE receiver='AUS' ORDER BY year,payer_label,locator")
    export(db,'验证记录','SELECT * FROM research_check ORDER BY name')
    export(db,'来源','SELECT * FROM source ORDER BY id')
    # Membership is applied to collecting governments. Transitional years keep member-issued short visas only.
    sch=set('AUT BEL CHE CZE DEU DNK ESP EST FIN FRA GRC HUN ISL ITA LIE LTU LUX LVA MLT NLD NOR POL PRT SVK SVN SWE'.split())
    with (OUT/'中国大陆七条路线.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['year','payer','destination','r12_cny','r12_components','r13_core_cny','strict_status','scope'])
        for y in range(2011,2026):
            for c in ['USA','GBR','AUS','JPN','KOR','CAN','SCH']:
                members=sorted(sch|({'HRV'} if y>=2023 else set())|({'BGR','ROU'} if y>=2024 else set())) if c=='SCH' else [c]
                sql='SELECT sum(cny),count(*) FROM legacy_flow WHERE year=? AND payer=? AND receiver IN ('+','.join('?'*len(members))+')'
                if c=='SCH':sql+=" AND (method LIKE '%schengen%' OR method LIKE 'sch_consulate%')"
                amount,n=db.execute(sql,[y,'CHN',*members]).fetchone()
                w.writerow([y,'CHN',c,amount,n,None,'无完整同口径双边金额','成员签发短期申根签证' if c=='SCH' else 'R12 纳入的所有分项'])


def main():
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    pending=OUT/'visa-r13.building'
    pending.unlink(missing_ok=True)
    db=sqlite3.connect(pending)
    db.executescript((x.HERE/'schema.sql').read_text())
    x.check(db,'R12 frozen package',hashlib.sha256(FROZEN.read_bytes()).hexdigest(),DUMP_HASH)
    d=json.load(gzip.open(FROZEN))
    register(db,d)
    legacy(db,d)
    del d
    for name,action in [('US',x.us),('fiscal',x.national_accounts),('Japan',x.japan),('JP history',programs.historical_japan),('national programs',programs.other_programs),('additional accounts',additional.read),('UK',x.uk),('Canada',x.canada),('AU student',lambda db:x.australia(db,'au-student-lodged.xlsx')),('AU graduate',lambda db:x.australia(db,'au-temp-graduate.xlsx'))]:
        print(name,flush=True)
        action(db)
    expanded.collect(db)
    expanded.historical_and_revised(db)
    expanded.korea_turkey(db)
    programs.tariffs(db)
    x.check(db,'database foreign keys',len(list(db.execute('PRAGMA foreign_key_check'))),0)
    exports(db)
    db.commit()
    db.close()
    pending.replace(OUT/'visa-r13.sqlite')


if __name__=='__main__':
    main()

