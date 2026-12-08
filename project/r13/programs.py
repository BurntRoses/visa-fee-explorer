from collections import Counter
from io import BytesIO
from pathlib import Path
import re
import sys
from zipfile import ZipFile
from bs4 import BeautifulSoup
from openpyxl.utils import get_column_letter
from pypdf import PdfReader
from extract import RAW, NEW, INSERT, book, check


def historical_japan(db):
    norm=lambda v:''.join(str(v).split())
    for y in range(2011,2024):
        w=book(RAW/f'history_expansion/japan_{y}.xlsx')
        totals=[]
        for s in w:
            if not s.title.startswith(('国籍別','公館別')):continue
            rows=list(s.values)
            col=min(i for r in rows[1:3] for i,v in enumerate(r) if norm(v)=='発給数')
            geo=next(i for i,v in enumerate(rows[3]) if norm(v)=='合計')
            total=rows[3][col]
            items=[('JPN',r[geo],'consular_post' if s.title.startswith('公館') else 'nationality_or_region',str(y),'calendar_year','all','issued','visas',r[col],f'hxp_jpn_issued{y}',f'{s.title}!{get_column_letter(col+1)}{n}','separate_marginal') for n,r in enumerate(rows[4:],5) if r[geo] and isinstance(r[col],int)]
            check(db,f'Japan {y} {s.title}',sum(r[8] for r in items),total)
            db.executemany(INSERT,items)
            totals.append(total)
        check(db,f'Japan {y} two marginal totals',totals[0],totals[1])
        w.close()


def other_programs(db):
    import pycountry
    sources={r[0]:r[1] for r in db.execute('SELECT path,id FROM source')}
    for year in range(2011,2026):
        path=RAW/(f'time_space/schengen_{year}.xlsx' if year<2015 else f'history/schengen_{year}.xlsx' if year<2024 else f'schengen/{year}-consulates.xlsx')
        w=book(path)
        s=w['Data for consulates'] if year>=2014 else w.worksheets[0]
        rows=list(s.values)
        clean=lambda v:' '.join(str(v).lower().split())
        n,head=next((n,r) for n,r in enumerate(rows[:6]) if any('applied for' in clean(v) for v in r))
        q=next(i for i,v in enumerate(head) if clean(v) in ('uniform visas applied for','c visas applied for'))
        g=next(i for i,v in enumerate(head) if 'country where' in clean(v))
        city=g+1
        records=[]
        for i,r in enumerate(rows[n+1:],n+2):
            if not all(r[j] for j in [0,g,city]) or not isinstance(r[q],(float,int)):continue
            dc=str(r[0]).strip()
            if 'total' in dc.lower():continue
            code=pycountry.countries.lookup(dc).alpha_3 if dc.lower() not in ('czech republic','czech rep.') else 'CZE'
            records.append((code,r[g],'consulate_location',str(year),'calendar_year','schengen_uniform_short_stay','applications','applications',r[q],sources[str(path.relative_to(RAW.parent.parent))],f'{s.title}!{get_column_letter(q+1)}{i}','consular_activity'))
        db.executemany(INSERT,records)
        if year>=2014:
            control=next(r[1] for r in w['Totals - Schengen State'].values if clean(r[0])=='grand total')
            check(db,'Schengen printed total '+str(year),sum(r[8] for r in records),control)
        w.close()
    for year in (2024,2025):
        zpath=RAW/f'korea/yearbook{year}_excel.zip'
        from bs4 import BeautifulSoup
        import hashlib
        from urllib.parse import urljoin
        index=BeautifulSoup((RAW/f'korea/yearbook{year}_index.html').read_bytes(),'html.parser')
        anchor=next(a for a in index.select('a[href*="download.do"]') if '.zip' in a.parent.get_text(' ',strip=True).lower())
        base=db.execute('SELECT url FROM source WHERE id=?',(f'kr_yearbook{year}',)).fetchone()[0]
        sid=f'kr_yearbook{year}_excel'
        db.execute('INSERT INTO source VALUES(?,?,?,?,?)',(sid,urljoin(base,anchor['href']),str(zpath.relative_to(RAW.parent.parent)),hashlib.sha256(zpath.read_bytes()).hexdigest(),'대한민국 출입국외국인정책 통계연보 · 엑셀 통계표'))
        with ZipFile(zpath) as z:
            def decode(name):
                try:return name.encode('cp437').decode('cp949')
                except (UnicodeError,LookupError):return name
            fname=next(a for a in z.namelist() if '사증발급인정서' in decode(a) and a.endswith('xlsx'))
            w=book(BytesIO(z.read(fname)))
            s=w.active
            rows=list(s.values)
            for n,r in enumerate(rows[1:],2):
                if r[2]!='총계' or (not r[1] and r[0]!='기타 총계'):continue
                for i,v in enumerate(r[4:],4):
                    if v is None:continue
                    assert isinstance(v,int)
                    db.execute(INSERT,('KOR',r[1] or r[0],'nationality' if r[1] else 'unspecified',str(year),'calendar_year',str(rows[0][i]),'visa_issuance_approval_certificate','certificates',v,sid,f'{decode(fname)} / {s.title}!{get_column_letter(i+1)}{n}','preliminary_approval_only'))
            check(db,'Korea certificate totals '+str(year),db.execute("SELECT sum(value) FROM observation WHERE receiver='KOR' AND period=?",(str(year),)).fetchone()[0],rows[1][3])
            w.close()
    # Reuse the published table layout parser, including its documented incomplete margins.
    sys.path.insert(0,str(RAW.parent.parent/'scripts'))
    import research_asia_pacific as apac
    temp=NEW.parent/'results'/'nz'
    previous=apac.OUT
    try:
        apac.OUT=temp
        nz,checks=apac.nz_decisions()
    finally:apac.OUT=previous
    for r in nz:
        db.execute(INSERT,('NZL',r['nationality'],'world_total' if r['nationality']=='WORLD' else 'nationality',r['period_label'],'NZ_fiscal_year',r['visa_type'],r['metric'],'applications',r['value'],r['source_id'],r['source_locator'],'decision_not_payment'))
    import json
    (temp/'source-margins.json').write_text(json.dumps(checks,indent=2))


def tariffs(db):
    sg=' '.join(BeautifulSoup((RAW/'singapore/waiver-2024.html').read_bytes(),'html.parser').stripped_strings)
    th=(RAW/'root-fee-web-snapshot.txt').read_text()
    assert '9 February 2024' in sg and '30 days' in sg and 'ordinary passports' in sg
    assert '2024年3月1日正式生效' in th and '每180日累计停留不超过90日' in th
    for r,curr,sid,loc in [('SGP','SGD','sg_waiver','ICA §1, ordinary PRC passport, stay ≤30 days'),('THA','THB','th_waiver_mutual','foreign ministry announcement L58, ≤30 days per stay, ≤90/180')]:
        db.execute('INSERT INTO account VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(
            f'{r}-CHN-waiver-2025',r,'CHN',2025,'2025-01-01','2025-12-31','calendar_year','qualifying_short_visit','ordinary_passport_eligible_short_visit','core_visa_fee','eligible_visa_free_entry',curr,0,'statutory_zero',sid,loc,'qualifying visa-free entry × 0; other purposes excluded','exact statutory zero'))
    # Scenario uses only offshore primary student applicants. Exemptions and fee concessions
    # remain unidentified. No overlap with R12 visitor models or the all-category cash control.
    for year in (2024,2025):
        pdf=PdfReader(RAW/f'australia/fee-amendment-{year}.pdf')
        t=pdf.pages[15].extract_text(extraction_mode='layout')
        assert f'1 July {year}' in pdf.pages[4].extract_text(extraction_mode='layout')
        m=re.search(r'1222\(2\)\(a\)\(ii\).*?table item 1\).*?Omit “\$([\d ]+)”, substitute “\$([\d ]+)”',t,re.S)
        rates=[int(v.replace(' ','')) for v in m.groups()]
        counts=db.execute("""SELECT geography, period, sum(value) FROM observation WHERE source='au-student-lodged.xlsx'
            AND period LIKE ? AND category LIKE '% | Primary | Outside Australia' GROUP BY geography,period""",(f'{year}-%',))
        for payer,month,value in counts:
            rate=rates[int(month[-2:])>=7]
            db.execute('INSERT INTO tariff_scenario VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',('AUS',payer,year,'calendar_month','offshore_primary_student',value,'AUD',value*rate,value*rate,
                f'{month} offshore primary lodgers × AUD {rate} standard base; exemptions, concessions, refunds unknown',f'au_fee_legislation_{year}','au-student-lodged.xlsx',month+' | Primary | Outside Australia | '+payer))

