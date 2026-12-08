"""Evidence with inequalities or assumptions that cannot be added to the receipts ledger."""
from bs4 import BeautifulSoup
from decimal import Decimal
import re
from extract import RAW
from build import export

def store(db):
    db.execute('''CREATE TABLE IF NOT EXISTS bounded_observation(receiver TEXT,start TEXT,end TEXT,geo_basis TEXT,category TEXT,event TEXT,unit TEXT,relation TEXT,reference_value INTEGER,source TEXT REFERENCES source(id),locator TEXT,PRIMARY KEY(source,start,event))''')
    db.execute('''CREATE TABLE IF NOT EXISTS conditional_amount(receiver TEXT,payer TEXT,period TEXT,category TEXT,unit TEXT,scenario_amount REAL,formula TEXT,inputs TEXT,assumptions TEXT,PRIMARY KEY(receiver,payer,period,category))''')
    db.execute('DELETE FROM bounded_observation')
    for name,sid,yr,end,phrase,rel,num in [('vn_vna2024_original','spx_vn_2024h1_issued',2024,'06-30','issuing nearly 1.5 million e-visas','approx_nearly',1500000),('vn_vna2025','spx_vn_2025_issued',2025,'12-31','issued more than four million e-visas','strict_lower',4000000)]:
        doc=BeautifulSoup((RAW/'spatial_extension'/(name+'.html')).read_bytes(),'html.parser')
        assert phrase in ' '.join(doc.stripped_strings)
        db.execute('INSERT INTO bounded_observation VALUES(?,?,?,?,?,?,?,?,?,?,?)',('VNM',f'{yr}-01-01',f'{yr}-{end}','world_total','electronic_visa','issued','visas',rel,num,sid,'VNA report, '+phrase))
    db.execute('DELETE FROM conditional_amount')
    formula='B1, B2 and B1/B2 issuances / (1 - reported adjusted B refusal rate) × statutory MRV tariff'
    note='每人一次缴费，签发量等于去重后的终态签发人数，免缴、跨年、重复缴费和退款均忽略；官方拒签率按年度最后一次决定去重。条件未证实。'
    text=(RAW/'us/us_refusal_method.web.txt').read_text()
    assert 'omits all but the last action' in text
    q="""SELECT sum(issued),min(low/issued),max(high/issued) FROM tariff_scenario WHERE receiver='USA' AND payer_label='China - mainland' AND year=2024 AND issued>0"""
    count,low,high=db.execute(q).fetchone()
    assert low==high==185
    for y in [2024,2025]:
        t=(RAW/f'us/us_refusal{y}.web.txt').read_text()
        m=re.search(r'(L\d+@P\d+): CHINA\s+(\d+\.\d+)%',t)
        db.execute('INSERT INTO bounded_observation VALUES(?,?,?,?,?,?,?,?,?,?,?)',('USA',f'{y-1}-10-01',f'{y}-09-30','nationality_as_published','B','adjusted_refusal_rate','basis_points','rounded_published',int(Decimal(m[2])*100),f'us_refusal{y}',m[1]+' CHINA, percent × 100'))
        if y==2024:
            est=Decimal(count)*Decimal(185)/(1-Decimal(m[2])/100)
            db.execute('INSERT INTO conditional_amount VALUES(?,?,?,?,?,?,?,?,?)',('USA','CHN','FY2024','B non-BCC','USD',float(est),formula,'us-wayback.xlsx; us_refusal2024; us_refusal_method; us_mrv2023_notice',note))
    db.commit()
    export(db,'不等式与原始拒签率','SELECT * FROM bounded_observation ORDER BY receiver,start')
    export(db,'美国B类缴费条件估算','SELECT * FROM conditional_amount')
