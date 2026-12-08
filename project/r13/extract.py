"""Read source documents in their own periods. No allocation from arrivals or grants."""
import calendar
from collections import Counter
from pathlib import Path
import json
import re
from zipfile import ZipFile

from bs4 import BeautifulSoup
from lxml import etree
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
import pdfplumber
from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
RAW = HERE.parent / 'data/raw'
NEW = HERE / 'sources'
INSERT = 'INSERT INTO observation VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?,?)'


def check(db, name, value, expected):
    passed = value == expected
    db.execute('INSERT INTO research_check VALUES(?,?,?,?)', (name, str(value), str(expected), passed))
    if not passed:
        raise ValueError((name, value, expected))


def book(path):
    return load_workbook(path, read_only=True, data_only=True)


def us(db):
    w = book(NEW/'us-wayback.xlsx')
    rule = PdfReader(NEW/'us-tariff2012.pdf').pages[0].extract_text()
    assert '$140 to $160' in rule and 'April 13, 2012' in rule
    notice = (RAW/'us/us_mrv2023_notice.web.txt').read_text()
    assert 'June 17, 2023' in notice and '$160 to $185' in notice
    for sheet in w:
        rows = list(sheet.values)
        header = rows[0]
        year = int(header[0][-4:])
        total_col = header.index('Grand Total')
        columns = [i for i in range(1, total_col) if header[i] and header[i] != 'Total Visas']
        printed = next(r for r in rows if str(r[0]).strip() in ('Grand Total', 'Grand Totals'))
        by_class = Counter()
        for n, row in enumerate(rows[1:], 2):
            if not isinstance(row[total_col], (float, int)) or str(row[0]).startswith(('Totals for', 'Grand Total')):
                continue
            items = []
            for i in columns:
                value = row[i]
                if value is None:
                    continue
                if isinstance(value,str) and value.isdecimal():
                    value=int(value)
                assert isinstance(value, (float, int))
                by_class[i] += value
                cell = f'{sheet.title}!{get_column_letter(i+1)}{n}'
                quality = 'non_integer_source_value_quarantined' if int(value) != value else 'published'
                if value < 0: quality = 'negative_source_count_quarantined'
                items.append(('USA', row[0], 'nationality', f'FY{year}', 'US_fiscal_year', header[i], 'issued', 'visas', value, 'us-wayback.xlsx', cell, quality))
                if year >= 2012 and header[i] in ('B-1','B-2','B-1,2','B1','B2','B1/B2') and quality == 'published':
                    low = 140 if year == 2012 else 160 if year <= 2023 else 185
                    high = 160 if year < 2023 else 185
                    if abs(sum(float(row[j] or 0) for j in columns) - row[total_col]) >= 1e-7:continue
                    db.execute('INSERT INTO tariff_scenario VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                               ('USA',row[0],year,'US_fiscal_year',header[i],value,'USD',value*low,value*high,
                                'issued × period minimum/maximum standard application tariff; counterfactual only; no paid-event or refusal adjustment',
                                'us-tariff2012.pdf,us_mrv2023_notice','us-wayback.xlsx',cell))
            if abs(sum(r[8] for r in items)-row[total_col])>=1e-7:
                items=[(*r[:-1],'row_sum_disagrees_with_published_total') for r in items]
            db.executemany(INSERT, items)
        check(db, f'US {year} class totals', all(abs(by_class[i]-(printed[i] or 0))<1e-6 for i in columns), True)
        check(db, f'US {year} grand total', round(sum(by_class.values()),2), printed[total_col])
    w.close()
    for year, name in [(2024,'budget2026_state.pdf'),(2025,'budget2027_state_correct.pdf')]:
        with pdfplumber.open(RAW/'us'/name) as pdf:
            page = pdf.pages[2]
            text = page.crop((0,0,page.width/2,page.height)).extract_text(x_tolerance=1)
        assert f'{year} actual' in text and '019–5713' in text
        pattern = r'1130 Machine-Readable Visa Fee, Consular and Border Security\s+Programs\s+\.+\s+([\d,]+|\.+)'
        actual = [int(v.replace(',','')) for v in re.findall(pattern,text) if not v.startswith('.')]
        check(db,f'US FY{year} actual revenue column',len(actual),1)
        account(db,'USA',year,'US_fiscal_year',f'{year-1}-10-01',f'{year}-09-30','nonimmigrant_including_BCC','mrv','government_application_fee','USD',actual[0]*1000000,'us_omb'+str(year+2),'PDF p3 left, 019–5713, row 1130 MRV, actual','million USD')


def account(db, dest, year, period, start, end, cat, scope, fee, currency, amount, source, locator, precision):
    db.execute('INSERT INTO account VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
               (f'{dest}-{scope}-{year}',dest,'UNK',year,start,end,period,cat,scope,fee,'account_receipt',currency,amount,'official_receipts',source,locator,'reported amount × 1,000,000',precision))


def national_accounts(db):
    soup = BeautifulSoup((RAW/'france/senate-visa-report-20250924.html').read_bytes(),'html.parser')
    text = next(' '.join(p.stripped_strings) for p in soup.select('p') if '2020 (61' in p.get_text(' ',strip=True))
    text = ' '.join(text.split())
    entries = re.findall(r'(20\d\d)\s*(?:\(|à près de )(\d+)\s*millions',text)
    check(db,'France fiscal years',sorted(int(y) for y,_ in entries),[2019,2020,2021,2024])
    for y, value in entries:
        account(db,'FRA',int(y),'calendar_year',y+'-01-01',y+'-12-31','short_and_long','national_visa_receipts','government_visa_fee','EUR',int(value)*1000000,'fr_senate_visa_2024','#toc46; paragraph Cette recette','approximate million EUR' if y=='2024' else 'million EUR')
    text=PdfReader(RAW/'global_asia_me_europe/lka_2025.pdf').pages[44].extract_text(extraction_mode='layout')
    assert 'Extensions of' in text and 'Electronic' in text
    rows=re.findall(r'^\s*(20\d\d)'+r'\s+([\d,]+)'*7+r'\s*$',text,re.M)
    check(db,'Sri Lanka fiscal years',len(rows),7)
    for year,*cols in rows:
        account(db,'LKA',int(year),'calendar_year',year+'-01-01',year+'-12-31','issuance_and_extension','visa_issuance_and_extension','mixed_visa_and_permit','LKR',int(cols[3].replace(',',''))*1000000,'game_lka_report2025','PDF p45, Issuances/Extensions of visa, '+year,'million LKR')


def japan(db):
    for year in (2024,2025):
        w=book(RAW/f'japan/visa-{year}.xlsx')
        totals=[]
        for sheet,basis in [('国籍別','nationality_or_region'),('公館別','consular_post')]:
            rows=list(w[sheet].values)
            assert rows[3][1]=='合計' and rows[2][3]=='うち数次'
            items=[('JPN',r[1],basis,str(year),'calendar_year','all','issued','visas',r[2],f'jp_{year}_workbook',f'{sheet}!C{n}','separate_marginal') for n,r in enumerate(rows[4:],5) if r[1] and isinstance(r[2],int)]
            check(db,f'Japan {year} {sheet}',sum(r[8] for r in items),rows[3][2])
            db.executemany(INSERT,items)
            totals.append(rows[3][2])
        check(db,f'Japan {year} margins',totals[0],totals[1])
        w.close()


def uk(db):
    uk_edition(db,RAW/'uk/entry-clearance-jun2026.xlsx','uk_entry_clearance_jun2026')
    uk_edition(db,NEW/'gb-vis-sep2026.xlsx','gb-vis-sep2026.xlsx')


def uk_edition(db,path,src):
    w=book(path)
    for sheet in ['Data_Vis_D01','Data_Vis_D02']:
        rows=w[sheet].iter_rows(min_row=4,values_only=True)
        head=next(rows)
        assert head[2]=='Nationality' and head[-1] in ('Applications','Decisions')
        items=[]
        quarters=set()
        for n,r in enumerate(rows,5):
            if not r[0] or not str(r[0]).isdigit():
                continue
            assert isinstance(r[-1],int) and str(r[1]).startswith(str(r[0]))
            quarters.add((r[0],r[1]))
            cat=' | '.join(r[4:8])
            items.append(('GBR',r[2],'nationality',r[1],'calendar_quarter',cat,r[8] if head[-1]=='Decisions' else 'Applications','decisions' if head[-1]=='Decisions' else 'applications',r[-1],src,f'{sheet}!{get_column_letter(len(r))}{n}','provisional' if int(r[0])>=2026 else 'published'))
            if len(items)>=5000:
                db.executemany(INSERT,items)
                items.clear()
        db.executemany(INSERT,items)
        check(db,src+sheet+' 2005–2025 quarters',len([x for x in quarters if int(x[0])<=2025]),84)
    w.close()


def canada(db):
    files=[('tr-intake','ca_tr-intake','temporary residents incl extensions','received'),('tr-approved','ca_tr-approved','temporary residents incl extensions','approved'),('tr-processed','ca_tr-processed','temporary residents incl extensions','processed'),('study-processed','ca_study-processed','new study permits','processed'),('ircc-v1','ca_visitor_v1','visitor V-1','approved')]
    for name,sid,cat,event in files:
        w=book(RAW/f'canada/{name}.xlsx')
        rows=list(w['Page'].values)
        year=None
        data=[]
        for j,(y,m) in enumerate(zip(rows[4],rows[5])):
            if isinstance(y,int): year=y
            if not year or m is None: continue
            month=str(m).strip()
            if month=='Total' or month not in calendar.month_name[1:]:continue
            period=f'{year}-{list(calendar.month_name).index(month):02d}'
            for n,row in enumerate(rows[6:],7):
                val=row[j]
                if not row[0] or val is None:continue
                suppressed=str(val).strip() in ('--','–','—')
                if not suppressed and not isinstance(val,int):raise ValueError((name,n,j,val))
                basis='world_total' if row[0]=='Total' else 'source_country_as_published'
                data.append(('CAN',row[0],basis,period,'calendar_month',cat,event,'persons',None if suppressed else val,sid,f'Page!{get_column_letter(j+1)}{n}','suppressed_1_to_4' if suppressed else 'as_published_rounded'))
        db.executemany(INSERT,data)
        w.close()


def australia(db, filename):
    w=book(NEW/filename)
    display=list(w.worksheets[1].values)
    total=next(i for i,r in enumerate(display) if r[0]=='Grand Total')
    header=next(r for r in display[:total] if any(re.fullmatch(r'20\d\d-\d\d',str(v)) for v in r))
    controls={str(h):v for h,v in zip(header,display[total]) if re.match(r'^20\d\d-\d\d',str(h)) and isinstance(v,int)}
    w.close()
    with ZipFile(NEW/filename) as archive:
        root=etree.fromstring(archive.read('xl/pivotCache/pivotCacheDefinition1.xml'))
        fields=root.xpath('//*[local-name()="cacheField"]')
        names=[f.get('name') for f in fields]
        values=[[v.get('v') for v in f[0]] for f in fields]
        group=Counter()
        actual=Counter()
        ns='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
        with archive.open('xl/pivotCache/pivotCacheRecords1.xml') as stream:
            for _,r in etree.iterparse(stream,events=('end',),tag=ns+'r'):
                def read(field):
                    i=indices[field]
                    return values[i][int(r[i].get('v'))] if r[i].tag==ns+'x' else r[i].get('v')
                if not actual: indices={n:i for i,n in enumerate(names)}
                fy=read('Financial Year of Visa Lodged')
                count=int(read('Total'))
                actual[fy]+=count
                month_word=read('Month').split()[-1].title()
                month=list(calendar.month_abbr).index(month_word)
                cy=int(fy[:4])+(month<=6)
                program=read('Sector') if 'Sector' in indices else read('Visa Sub-type')
                location=read('Client Location') if 'Client Location' in indices else 'not identified'
                group[(f'{cy}-{month:02d}',read('Citizenship Country'),program,read('Applicant Type'),location)]+=count
                r.clear()
                while r.getprevious() is not None:del r.getparent()[0]
        check(db,filename+' printed FY totals',dict(actual),controls)
        db.executemany(INSERT,(('AUS',origin,'citizenship',month,'calendar_month',' | '.join([kind,role,location]),'lodged','applicants',value,filename,'pivotCacheRecords1: month, citizenship, sector/stream, applicant type, location','published' if month<'2026-01' else 'incomplete_calendar_year') for (month,origin,kind,role,location),value in sorted(group.items())))
        if filename=='au-student-lodged.xlsx':
            page=PdfReader(NEW/'au-2025.pdf').pages[15].extract_text(extraction_mode='layout')
            assert 'Table 3' in page
            printed=re.search(r'^\s*Total\s+([\d,]+)\s+([\d,]+)',page,re.M)
            for k,v in zip(['2023-24','2024-25'],printed.groups()):
                check(db,'Australia student lodgements two publications '+k,actual[k],int(v.replace(',','')))

