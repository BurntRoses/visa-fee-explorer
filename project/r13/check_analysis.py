import csv,json,sqlite3
from collections import Counter
from compare import common_panel
from build import OUT,ROOT

def validate():
    db=sqlite3.connect(OUT/'visa-r13.sqlite')
    results={}
    def check(key,result):results[key]=bool(result)
    def one(query,args=()):return db.execute(query,args).fetchone()[0]
    def q(records,objects=('A','B'),**kw):return common_panel(records,objects,scope='fee',event='receipt',category='visitor',**kw)
    def r(o,y,c='X',v=7,**kw):return dict(dict(object=o,year=y,counterpart=c,unit='EUR',method='receipt',value=v,scope='fee',category='visitor',event='receipt',period_type='calendar_year',complete=True),**kw)
    base=[r(o,y) for o in ('A','B') for y in (2022,2023)]
    check('latest common year',q(base+[r('A',2024)])['years']==[2023])
    check('explicit missing year',not q(base,year=2024)['eligible'])
    check('fixed years and counterpart',q(base+[r('A',2022,'Y'),r('B',2022,'Y')],cumulative=True)['counterparts']==['X'])
    check('duplicate cell excluded',not q([*base,r('A',2023)],year=2023)['eligible'])
    for key,value in [('unit','CAD'),('method','scenario'),('event','issued'),('period_type','fiscal'),('scope','mixed'),('category','work'),('complete',False),('value',None)]:
        check('mismatch '+key,not q([r('A',2023),r('B',2023,**{key:value})])['eligible'])
    check('conditional legal zero across currencies',q([r('A',2023,v=0,method='statutory_zero'),r('B',2023,v=0,method='statutory_zero',unit='CAD')])['eligible'])
    check('incompatible latest panel falls back',q(base+[r(o,2024,c,unit=u) for o in ('A','B') for c,u in [('X','EUR'),('Y','CAD')]])['years']==[2023])
    check('global matrix off-diagonal',one('select count(*) from global_core_matrix')==250*249*15)
    check('no full route false zero',one('select count(cny) from global_core_matrix')==0)
    check('legal zeros limited to scope',one("select count(*) from strict_bilateral where scope='ordinary_passport_eligible_short_visit' and year=2025 and payer='CHN'")==2)
    check('accounting and cash never merged',one("select amount from account where id='AUS-vac_cash-2025'")-one("select amount from account where id='AUS-vac_revenue-2025'")==37864000)
    check('unallocated denominator intact',round(one("select sum(case when payer='UNK' then cny else 0 end)/sum(cny) from legacy_flow where year=2025")*100,3)==42.694)
    articles=list(csv.DictReader(open(OUT/'中国大陆七条路线.csv',encoding='utf-8-sig')))
    for receiver in ['USA','GBR','AUS','JPN','KOR','CAN','SCH']:
        rows=[r for r in articles if r['destination']==receiver]
        check(receiver+' calendar coverage and missing amount',len(rows)==15 and len({r['year'] for r in rows})==15 and all(r['r13_core_cny']=='' for r in rows))
    check('US historical Chinese nationality',one("select sum(value) from observation where receiver='USA' and geography='China - mainland' and period='FY2013' and event='issued'")==1467563)
    check('Australia monthly tariff reaggregation',one("select sum(low) from tariff_scenario where receiver='AUS' and year=2025 and payer_label='China, Peoples Republic of (excl SARs)'")==108878000)
    check('no tariff from prior-year US structure',one("select count(*) from tariff_scenario where receiver='USA' and year=2025")==0)
    check('Japan separate embassy margin',one("select value from observation where receiver='JPN' and period='2025' and geo_basis='nationality_or_region' and geography='中国'")==5709706)
    check('Korea separate issuing stage',one("select value from observation where source='kr-nabo-2026.pdf' and period='2025'")==2317200)
    check('revised IRCC not added to prior vintage',one("select count(*) from selected_observation where source='ca_tr-intake'")==0 and one("select count(*) from observation where source='ca_tr-intake'")>0)
    check('Schengen lodgement is distinct',one("select count(*) from observation where category='schengen_uniform_short_stay' and geo_basis!='consulate_location'")==0)
    check('foreign keys',not db.execute('pragma foreign_key_check').fetchone())
    repro=json.loads((OUT/'R12原件复算.json').read_bytes())
    check('R12 monetary rebuild and FX',repro['differences']==0 and repro['matched_ids']==80456)
    (OUT/'分析回归.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    if not all(results.values()):raise AssertionError([k for k,v in results.items() if not v])
    print(len(results),0)
if __name__=='__main__':validate()
