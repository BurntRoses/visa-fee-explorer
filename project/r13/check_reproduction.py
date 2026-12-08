"""Compare an independently rebuilt R12 ledger and rates to its frozen published rows."""
import csv
import json
import sqlite3
import sys
from pathlib import Path
from build import OUT


def audit(project):
    from research_packages import EXTENSION_PACKAGES
    rates={}
    for name in ['schengen_fx',*EXTENSION_PACKAGES]:
        path=project/'data/research'/name/'fx.json'
        if path.exists():rates.update({(r['year'],r['currency']):r['usd_per_unit'] for r in json.loads(path.read_bytes())})
    rows=json.loads((project/'data/processed/flows.json').read_bytes())
    by_id={r['id']:r for r in rows}
    assert len(rows)==len(by_id)
    db=sqlite3.connect(OUT/'visa-r13.sqlite')
    fields=['payer','receiver','year','currency','amount','lower','upper','amount_cny','lower_cny','upper_cny','method_id','origin_basis','visa_type']
    differences=[];aliases=[];compared=0
    for rid,raw in db.execute('SELECT id,evidence FROM legacy_flow'):
        old=json.loads(raw);new=by_id.pop(rid,None)
        if new is None:
            differences.append((rid,old['year'],'missing_in_rebuild',old['amount_cny'],None));continue
        compared+=1
        for k in fields:
            a,b=old[k],new[k]
            if k=='payer' and a=='UNK' and (b in ('UNKNOWN','OTHER','UNALLOCATED') or b.startswith(('RAW_','UNK_','UNKNOWN_','UNALLOCATED_'))):
                aliases.append((rid,old['year'],b,a));continue
            if a!=b:differences.append((rid,old['year'],k,a,b))
        for base in ['amount','lower','upper']:
            cur,y=old['currency'],old['year']
            cny=old[base] if cur=='CNY' else old[base]*rates[y,cur]/rates[y,'CNY']
            if abs(cny-old[base+'_cny'])>0.00001:differences.append((rid,y,'FX '+base,old[base+'_cny'],cny))
    for rid,r in by_id.items():differences.append((rid,r['year'],'new_in_rebuild',None,r['amount_cny']))
    with (OUT/'R12从原件复算差异.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['id','year','field','published','recomputed']);w.writerows(differences)
    with (OUT/'R12发布代码归一.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['id','year','upstream','published']);writer.writerows(aliases)
    report=dict(normalized_payer_codes=len(aliases),rebuilt_rows=len(rows),matched_ids=compared,compared_fields=fields,fx_metrics=['amount','lower','upper'],differences=len(differences),
                qualifications=['菲律宾混合费用与业务背景转录表由冻结记录还原，非独立复算。','澳洲旧版分配来自 R9 历史 Git 数据块。','旧白皮书快照未随仓库或发布分卷提供，独立的旧白皮书清点未运行。'])
    (OUT/'R12原件复算.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(compared,len(differences))
if __name__=='__main__':audit(Path(sys.argv[1]))
