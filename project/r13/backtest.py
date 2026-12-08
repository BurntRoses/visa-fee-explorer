"""Historical tests with withheld current-period issuance and monthly lodgement structure."""
from collections import defaultdict
import sqlite3
from build import OUT
from evidence_report import save

def evaluate(db):
    hist={}
    for y,china,world,bad in db.execute("""SELECT cast(substr(period,3) as integer),
      sum(CASE WHEN geography='China - mainland' THEN value ELSE 0 END),sum(value),sum(quality!='published')
      FROM observation WHERE source='us-wayback.xlsx' GROUP BY period"""):
        if not bad:hist[y]=(china,world)
    us=[]
    for y,(actual,world) in sorted(hist.items()):
        if y-1 not in hist or y<2011:continue
        prior,prior_world=hist[y-1]
        estimate=world*prior/prior_world
        us.append(dict(fiscal_year=y,payer_label='China - mainland',previous_world_issued=prior_world,previous_china_issued=prior,
                       current_world_issued=world,withheld_observed_china_issued=actual,prior_share_prediction=round(estimate,2),
                       error_visas=round(estimate-actual,2),relative_error=(estimate-actual)/actual,
                       unit='issued visas',source='us-wayback.xlsx',formula='current worldwide issues × previous mainland China share; compare to held-out current nationality count'))
    save('美国上年国籍权重留年回测',us)
    aus=[]
    for year in [2024,2025]:
        s=db.execute("""SELECT quantity_source,tariff_sources,locator,issued,low FROM tariff_scenario
          WHERE receiver='AUS' AND year=? AND payer_label='China, Peoples Republic of (excl SARs)' ORDER BY locator""",(year,)).fetchall()
        assert len(s)==12
        qty=sum(v[3] for v in s);exact=sum(v[4] for v in s);rates={round(row[4]/row[3]) for row in s}
        assert len(rates)==2
        baseline=qty*sum(rates)/2
        aus.append(dict(year=year,payer='CHN',scope='offshore primary student applications only',applicants=qty,currency='AUD',
                        first_half_applicants=sum(v[3] for v in s[:6]),second_half_applicants=sum(v[3] for v in s[6:]),
                        low_rate=min(rates),high_rate=max(rates),monthly_standard_fee_scenario=exact,equal_half_scenario=baseline,
                        timing_difference=exact-baseline,quantity_source=s[0][0],fee_source=s[0][1],
                        formula='actual monthly counts × applicable standard tariff versus half of annual counts at each tariff'))
    save('澳大利亚收费日期敏感性',aus)
    return us,aus
if __name__=='__main__':
    with sqlite3.connect(OUT/'visa-r13.sqlite') as db:evaluate(db)
