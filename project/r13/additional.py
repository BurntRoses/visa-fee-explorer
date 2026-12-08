"""Independent readings of fiscal and administrative rows with explicit denominators."""
from collections import defaultdict
from decimal import Decimal
import re
from bs4 import BeautifulSoup
from pypdf import PdfReader
from extract import RAW, NEW, INSERT, check


def fiscal(db, receiver, year, start, end, period, category, scope, fee, ccy, raw, scale, source, locator):
    db.execute('INSERT INTO account VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(
        f'{receiver}-{scope}-{year}',receiver,'UNK',year,start,end,period,category,scope,fee,'account_receipt',ccy,
        int(Decimal(str(raw))*scale),'official_receipts',source,locator,f'{raw} × {scale}',f'original scale {scale}'))


def read(db):
    receipts={}
    for edition,page in [(2017,23),(2019,29),(2020,26),(2021,32),(2022,31),(2023,29)]:
        source=f'evx_irl_account{edition}'
        text=PdfReader(RAW/f'europe_expansion_v4/irl_account{edition}.pdf').pages[page-1].extract_text(extraction_mode='layout')
        assert 'Realised' in text and '€000' in text
        part=text.split('Visa fees',1)[1].split('Dormant accounts')[0]
        values=re.findall(r'\b\d{1,3}(?:,\d{3})+\b',part)
        for year,v in zip([edition,edition-1],values[-2:]):
            val=int(v.replace(',',''))
            if year in receipts:check(db,f'Irish subsequent report {year}',val,receipts[year][0])
            else:receipts[year]=(val,source,f'PDF p{page}, Vote 24, note 4.1 Visa fees, {year} Realised')
    for year,(v,src,loc) in receipts.items():
        cat='entry_and_reentry' if year<2023 else 'visa_and_atypical_work_scheme'
        fiscal(db,'IRL',year,f'{year}-01-01',f'{year}-12-31','calendar_year',cat,'vote24_'+cat,'visa_fee' if year<2023 else 'mixed_work_and_visa_fee','EUR',v,1000,src,loc)
    t=PdfReader(RAW/'india_recent_v7/mea_annual_2025.pdf').pages[390].extract_text(extraction_mode='layout')
    assert 'Rs. 1488.38' in t and 'FY 2024-25' in t
    values=re.findall(r'^\s*Visa\s+([\d.]+)\s+\d+%',t,re.M)
    check(db,'India fiscal rows',len(values),5)
    for year,v in enumerate(values,2021):
        fiscal(db,'IND',year,f'{year-1}-04-01',f'{year}-03-31','IN_fiscal_year','all_visas','mea_visa_receipts','government_visa_fee','INR',v,10000000,'ir7_mea_annual2025',f'PDF p391, Visa, FY ending March {year}, INR crore')
    t=PdfReader(RAW/'asia_expansion_v6/idn_lkpp_2025_audited.pdf').pages[305].extract_text(extraction_mode='layout')
    for code,kind in [('425212','immigration_visa'),('425221','overseas_visa')]:
        line=next(l for l in t.splitlines() if l.strip().startswith(code+' '))
        values=re.findall(r'(?<!\d)\d{1,3}(?:\.\d{3}){2,}',line)
        assert 'Visa' in line and len(values)>=3
        for year,v in zip([2025,2024],values[1:3]):
            fiscal(db,'IDN',year,f'{year}-01-01',f'{year}-12-31','calendar_year',kind,code,'government_visa_fee','IDR',int(v.replace('.','')),1,'av6_idn_lkpp2025',f'PDF p306, {code}, Realisasi {year}')
    pdf=PdfReader(NEW/'au-migration-2025.pdf')
    for i,category,pattern in [(10,'Skill stream',r'from ([\d,]+) applications in 2023-24 to ([\d,]+) applications'),(11,'Family stream',r'from ([\d,]+) in 2023-24 to ([\d,]+) in 2024-')]:
        t=' '.join(pdf.pages[i].extract_text(extraction_mode='layout').split())
        assert 'second stage' in t
        values=re.search(pattern,t).groups()
        for fy,v in zip(['2023-24','2024-25'],values):
            db.execute(INSERT,('AUS','World','world_total',fy,'AU_fiscal_year',category,'lodged_first_stage','applications',int(v.replace(',','')),'au-migration-2025.pdf',f'PDF p{i+1}, Lodgements, footnote on exclusions','published'))
    # Independent reconciliation against the separately archived worldwide workload.
    t=(RAW/'us/us_workload2024.web.txt').read_text()
    m=re.search(r'Grand Total ([\d,]+) ([\d,]+) ([\d,]+)',t)
    issued,refused,processed=[int(v.replace(',','')) for v in m.groups()]
    check(db,'US 2024 independent workload issued',db.execute("SELECT sum(value) FROM observation WHERE receiver='USA' AND period='FY2024'").fetchone()[0],issued)
    check(db,'US 2024 year-end workload',issued+refused,processed)
    for event,v in [('issuances_world',issued),('year_end_refused',refused),('workload',processed)]:
        db.execute(INSERT,('USA','World','world_total','FY2024','US_fiscal_year','all_nonimmigrant',event,'applications',v,'us_workload2024','Grand Total, archived L84','separate_control'))

