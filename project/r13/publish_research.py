"""Build compact workbench manifests from the same database as the CSV exports."""
import csv
import json
from pathlib import Path
import sqlite3
from build import OUT, ROOT
from evidence_report import reports

def generate(db):
    db.row_factory=sqlite3.Row
    def rows(query):
        return [dict(r) for r in db.execute(query)]
    audit=rows("""SELECT year,receiver,sum(cny) amount,sum(case when payer='UNK' then cny else 0 end) unknown,
        sum(case when payer!='UNK' and geo_basis not in ('nationality','observed_nationality') then cny else 0 end) proxy
        FROM legacy_flow GROUP BY year,receiver ORDER BY year,receiver""")
    accounts=rows("""SELECT a.*,s.url FROM account a JOIN source s ON s.id=a.source ORDER BY receiver,scope,year""")
    checks=rows('SELECT passed,count(*) n FROM research_check GROUP BY passed')
    strict=[r for r in accounts if r['method']=='statutory_zero']
    activity=reports(db)
    scenarios=rows("""SELECT receiver,year,period_type,payer_label,visa_class,currency,sum(issued) quantity,sum(low) low,sum(high) high,
      COUNT(*) cells,group_concat(DISTINCT tariff_sources) tariff_sources,quantity_source, min(locator) example
      FROM tariff_scenario WHERE payer_label IN ('China - mainland','China, Peoples Republic of (excl SARs)')
      GROUP BY receiver,year,period_type,payer_label,visa_class,currency,quantity_source ORDER BY year,receiver,visa_class""")
    src={r['id']:r['url'] for r in rows("SELECT id,url FROM source")}
    for r in scenarios:
        r['quantity_url']=src[r['quantity_source']]
        r['fee_urls']=[src[k] for k in r['tariff_sources'].split(',')]
    data={'activity':activity,'recognized':[r for r in accounts if r['method']=='recognized_revenue'],'scenarios':scenarios,'version':'R13 研究版','strictBilateral':strict,'accounts':[r for r in accounts if r['method']=='official_receipts'],'audit':audit,'checks':checks}
    target=ROOT/'project/app/workbench/src/research-data.json'
    target.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n')

if __name__=='__main__':
    with sqlite3.connect(OUT/'visa-r13.sqlite') as db:generate(db)

