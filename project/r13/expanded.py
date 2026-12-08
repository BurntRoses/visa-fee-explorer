"""Additional official tables. Keep accounting recognition, cash, fees and visa outcomes distinct."""
import calendar
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
import json
import re
import sys
from zipfile import ZipFile

from bs4 import BeautifulSoup
from lxml import etree
from pypdf import PdfReader
from additional import fiscal
from extract import NEW, RAW, INSERT, book, check

sys.path.insert(0, str(RAW.parent.parent / 'scripts'))
import research_canada_history_v4 as ca


def canada_accounts(db):
    editions = {}
    for yr, page in ca.PAGES.items():
        text = ca.pdf_text(RAW / 'canada_history_v4' / f'pdf{yr}.pdf', page)
        for component, spec in ca.COMPONENTS.items():
            for line in text.splitlines():
                match = re.search(spec['pattern'], line, re.I)
                if not match:
                    continue
                tokens = ca.NUMBER.findall(line[match.end():])
                if len(tokens) != 2:
                    continue
                for offset, token in enumerate(tokens):
                    key = (yr-offset, component)
                    versions = editions.setdefault(key, [])
                    assert all(other[0] != yr for other in versions)
                    versions.append((yr, ca.parse_value(token), page, line[:match.end()].strip(), token))
    for yr in [2023, 2024]:
        doc = BeautifulSoup((RAW/'canada_history_v4'/f'ca_pa_{yr}_ircc.html').read_bytes(),'html.parser')
        for tr in doc.select('tr'):
            cells = tr.select('td')
            if not tr.th or len(cells)!=2: continue
            for c,spec in ca.COMPONENTS.items():
                if not re.search(spec['pattern'],tr.th.get_text(' ',strip=True),re.I):continue
                for i,v in enumerate(cells):
                    for sup in v.select('sup'):sup.decompose()
                    amount=int(re.sub(r'[^\d-]','',v.get_text(strip=True)))
                    orig=next(r[1] for r in editions[yr-i,c] if r[0]==yr)
                    check(db,f'Canada PDF vs HTML {yr}/{i} {c}',orig,amount)
    for (year,component), versions in editions.items():
        yr,val,page,label,token=max(versions)
        scope='ircc_'+component
        fiscal(db,'CAN',year,f'{year-1}-04-01',f'{year}-03-31','CA_fiscal_year',ca.COMPONENTS[component]['group'],scope,'reported_fee_revenue','CAD',val,1,f'ca_hist_pa_{yr}',f'PDF p{page}, {label}, FY ending {year}')
        db.execute("UPDATE account SET method='recognized_revenue',event='revenue_recognition',precision=? WHERE id=?",('printed dash, zero or rounded to zero' if token in ('–','—') else 'reported CAD',f'CAN-{scope}-{year}'))
        for edition,v,page,label,raw in versions:
            db.execute('INSERT INTO account_version VALUES(?,?,?,?,?,?,?)',(f'CAN-{scope}-{year}',f'ca_hist_pa_{edition}',page,raw,v,edition,edition==yr))


def aus_cash(db):
    pdf=PdfReader(RAW/'australia_recent_v6/home-affairs-annual-report-2025-26.pdf')
    def values(page):
        line=next(line for line in pdf.pages[page-1].extract_text(extraction_mode='layout').splitlines() if 'visa application charges' in line.lower())
        return [int(n.replace(',','')) for n in re.findall(r'\d[\d,]+',line)[:2]]
    check(db,'Australia VAC note vs income statement',values(169),values(155))
    for scope,p in [('vac_cash',158),('vac_revenue',169)]:
        for year,val in zip([2026,2025],values(p),strict=True):
            fiscal(db,'AUS',year,f'{year-1}-07-01',f'{year}-06-30','AU_fiscal_year','all_VAC',scope,'mixed_visa_and_migration','AUD',val,1000,'aur6_annual_2026',f'PDF p{p}, Visa Application Charges, FY ending June {year}')
            if scope=='vac_revenue':
                db.execute("UPDATE account SET method='recognized_revenue',event='revenue_recognition' WHERE id=?",(f'AUS-{scope}-{year}',))


def permanent(db):
    # Use newest covering vintage exactly once for each programme year.
    seen=set()
    for i in [0,1,2,3,4]:
        fn=f'permanent-migration-program-skilled-family{i}.xlsx'
        w=book(NEW/fn)
        rows=list(w['Outcome'].values);w.close()
        header=next(r for r in rows if 'Visa Category' in r and any(re.fullmatch(r'20\d\d-\d\d',str(v)) for v in r))
        yearcols={j:str(v) for j,v in enumerate(header) if re.fullmatch(r'20\d\d-\d\d',str(v))}
        keep=set(yearcols.values())-seen
        if not keep:continue
        printed=next((r for r in rows if any(v=='Grand Total' for v in r) and r!=header),None)
        if printed is None:
            cat=header.index('Visa Category')
            leaves=[r for r in rows if r[cat] in ('Family','Skilled','Special Eligibility','Child','Expert Panel Family')]
            assert leaves
            printed=[sum(r[j] or 0 for r in leaves) if j in yearcols else None for j in range(len(header))]
        groups=Counter(); totals=Counter()
        with ZipFile(NEW/fn) as z:
            fields=etree.fromstring(z.read('xl/pivotCache/pivotCacheDefinition1.xml')).xpath('//*[local-name()="cacheField"]')
            columns={f.get('name'):j for j,f in enumerate(fields)}
            shared=[[v.get('v') for v in field[0]] for field in fields]
            ns='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
            with z.open('xl/pivotCache/pivotCacheRecords1.xml') as stream:
                for _,r in etree.iterparse(stream,events=('end',),tag=ns+'r'):
                    def val(name):
                        j=columns[name];v=r[j].get('v')
                        return shared[j][int(v)] if r[j].tag==ns+'x' else v
                    y=val('Programme Year');n=int(val('Outcome'));totals[y]+=n
                    if y in keep:
                        cls=' | '.join(val(k) for k in ('Visa Category','Visa Subclass','Applicant Type','Client Location'))
                        groups[(y,val('Citizenship Country'),cls)]+=n
                    r.clear()
                    while r.getprevious() is not None:del r.getparent()[0]
        for j,y in yearcols.items():
            check(db,fn+' printed FY '+y,totals[y],printed[j])
        db.executemany(INSERT,(('AUS',country,'citizenship',y,'AU_fiscal_year',cls,'migration_program_outcome','program_outcomes',v,fn,'pivotCacheRecords1 / Programme Year, Citizenship Country, Visa Subclass, Applicant Type, Client Location','published_program_outcome') for (y,country,cls),v in groups.items()))
        if i==0:
            summary=PdfReader(NEW/'au-migration-2025.pdf').pages[7].extract_text(extraction_mode='layout')
            assert '185,001' in summary
            check(db,'Australia permanent 2024-25 vs programme report p8',totals['2024-25'],185001)
        seen.update(keep)


def admin(db):
    for y in [2024,2025]:
        doc=BeautifulSoup((RAW/'china'/f'nia-{y}.html').read_bytes(),'html.parser')
        match=re.search(r'签发外国人签证证件([\d.]+)万(本次|证次)',' '.join(doc.stripped_strings))
        db.execute(INSERT,('CHN','全国','national_total',str(y),'calendar_year','外国人签证证件','签发外国人签证证件','证件次',int(Decimal(match[1])*10000),f'cn_nia_{y}',match[0],'includes_immigration_documents_rounded'))
    path=RAW/'americas_expansion_v6'
    def read(name):return json.loads((path/(name+'.json')).read_bytes())
    months=Counter();nations=Counter();cells=[]
    for ix,r in enumerate(read('co_visa_nationality_month_vocation')):
        yr=int(r['anio']);m=int(r['mes']);v=int(r['visas']);nat=r['nacionalidad']
        months[yr,m]+=v;nations[yr,nat]+=v
        cells.append(('COL',nat,'passport_nationality',f'{yr}-{m:02d}','calendar_month',r['tipo_documento'],'issued','visas',v,'amx6_co_nationality_month',f'JSON row {ix+1}','partial_year' if yr>2025 else 'published'))
    check(db,'Colombia all monthly controls',months=={(int(r['anio']),int(r['mes'])):int(r['visas']) for r in read('co_visa_month_controls')},True)
    check(db,'Colombia year and nationality controls',nations=={(int(r['anio']),r['nacionalidad']):int(r['visas']) for r in read('co_visa_nationality_annual')},True)
    check(db,'Colombia independent national control',sum(months.values()),int(read('co_visa_rows_count')[0]['visas']))
    db.executemany(INSERT,cells)


def uk_fees(db):
    for doc in ['apr2024','oct2024','apr2025','apr2026']:
        s=BeautifulSoup((RAW/'uk'/f'uk_fees_{doc}.html').read_bytes(),'html.parser')
        for tix,t in enumerate(s.select('table'),1):
            section=t.find_previous(['h2','h3'])
            rows=t.select('tr')
            header=[c.get_text(' ',strip=True) for c in rows[0].select('th,td')]
            if len(header)<3:continue
            md=re.search(r'(\d{1,2} [A-Za-z]+ 20\d\d)',header[2])
            if not md:continue
            start=datetime.strptime(md[1],'%d %B %Y').date().isoformat()
            for n,tr in enumerate(rows[1:],2):
                cells=[c.get_text(' ',strip=True) for c in tr.select('th,td')]
                if len(cells)<3 or not re.fullmatch(r'£[\d,]+(?:\.\d{2})?',cells[2]):continue
                db.execute('INSERT INTO fee_schedule VALUES(?,?,?,?,?,?,?,?,?)',('GBR',start,section.get_text(' ',strip=True),cells[0],cells[1],float(cells[2][1:].replace(',','')),'GBP','uk_fees_'+doc,f'table {tix} row {n}'))
    check(db,'UK short visit 9 Apr 2025',db.execute("select amount from fee_schedule where effective='2025-04-09' and raw_class like 'Visit visa%short up to 6 months'").fetchone()[0],127)


def collect(db):
    canada_accounts(db);aus_cash(db);admin(db);uk_fees(db);permanent(db)


def historical_and_revised(db):
    from research_r12_public_statistics import ORIGINALS,ca_rows
    alias=json.loads((RAW.parent/'entity_aliases.json').read_bytes())
    for kind, prior in [('received','ca_tr-intake'),('processed','ca_tr-processed')]:
        entry=next(e for e in ORIGINALS if e[0]==f'r12_ircc_{kind}_sep2026')
        items, missing, *_=ca_rows(entry,alias,kind)
        w=book(RAW/'r12_public_statistics'/entry[1]);src=list(w.active.values);w.close()
        start=db.execute('select count(*) from observation where source=?',(prior,)).fetchone()[0]
        assert start>0
        out=[]
        for v in items:
            label=src[int(re.search(r'(\d+)$',v['source_locator'])[1])-1][0]
            out.append(('CAN',label,'world_total' if label=='Total' else 'source_country_as_published',v['period_start'][:7],'calendar_month','temporary residents incl extensions',kind,'persons',v['value'],entry[0],v['source_locator'],'revised_rounded'))
        for v in missing:
            out.append(('CAN',v['origin'],'source_country_as_published',f"{v['year']}-{v['month']:02d}",'calendar_month','temporary residents incl extensions',kind,'persons',None,entry[0],v['cell'],'missing' if v['mark'] is None else 'suppressed_1_to_4'))
        db.executemany(INSERT,out)
        check(db,'Canada revised world months '+kind,len([r for r in out if r[2]=='world_total']),45)
    text=(RAW/'us_history_v4/gao_full_report.web.txt').read_text()
    row=next(r for r in text.splitlines() if '@P97:' in r and ': Machine readable visa fee ' in r)
    vals=row.split('Machine readable visa fee ')[1].split()
    for year,v in zip(range(2013,2020),vals,strict=True):
        n=int(v.replace(',',''));fig=next(l for l in text.splitlines() if '@P28:' in l and f': {year} ' in l)
        check(db,'US GAO FY repeated chart '+str(year),n,round(float(fig.split(f': {year} ')[1].split()[0])*1000))
        fiscal(db,'USA',year,f'{year-1}-10-01',f'{year}-09-30','US_fiscal_year','nonimmigrant_including_BCC','mrv_retained','government_application_fee','USD',n,1000000,'uh4_gao_22_104424',row.split(':')[0]+' Table 7, retained collections only')
    from research_us_recent_v6 import FIGURE3,FIGURE4,PINNED
    import hashlib
    for event,vals,source,filename in [('estimated_applicants_from_fee_collections',FIGURE3,'usr6_gao_figure3_applications','gao_26_107902_figure3_niv_applications.jpg'),('adjudicated',FIGURE4,'usr6_gao_figure4_adjudications','gao_26_107902_figure4_niv_adjudications.jpg')]:
        check(db,source+' original graphic',hashlib.sha256((RAW/'us_recent_v6'/filename).read_bytes()).hexdigest(),PINNED[filename])
        for year,num in vals.items():
            db.execute(INSERT,('USA','World','world_total',f'FY{year}','US_fiscal_year','all_nonimmigrant',event,'applicants_estimated' if event.startswith('estimated') else 'adjudications',int(Decimal(str(num))*1000000),source,f'world bar FY{year}, {num} million','derived_from_fees' if event.startswith('estimated') else 'rounded_to_10000'))
    p=RAW/'south_asia_expansion_v7/npl_fcgo_cfs2025.pdf'
    check(db,'Nepal FY2025 visually read originals',hashlib.sha256(p.read_bytes()).hexdigest(),'682d6e6d81ec7f2658266796256218b7782f112854ad881db85d8de437bc2ec7')
    db.execute("INSERT INTO account VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",('NPL-14228-2025','NPL','UNK',2025,'2024-07-16','2025-07-16','NP_fiscal_year','all_visas','federal_14228','government_visa_fee','account_receipt','NPR',4725958738.12,'official_receipts','sv7_npl_cfs2025','PDF p180 / printed 171, row 90 account 14228. Counterpart p184 / printed 175.','4,725,958,738.12 × 1','NPR 0.01'))


def korea_turkey(db):
    import pypdfium2 as pdf
    def page(filename,index):
        book=pdf.PdfDocument(NEW/filename);pg=book[index-1];txt=pg.get_textpage();result=txt.get_text_range();txt.close();pg.close();book.close();return result
    text=page('kr-nabo-2026.pdf',632)
    line=next(line for line in text.splitlines() if line.startswith('재외공관 사증발급 ') and re.search(r'\d,\d{3}',line))
    counts=[int(v.replace(',','')) for v in line.split()[2:]]
    for y,n in zip(range(2020,2026),counts,strict=True):
        db.execute(INSERT,('KOR','World','world_total',str(y),'calendar_year','all_overseas_post_visas','issued_at_overseas_posts','visas',n,'kr-nabo-2026.pdf',f'PDF p632, printed 614, 재외공관 사증발급 {y}','published_world_no_payer'))
    check(db,'Korea overseas posts 2025 narrative vs table',f'{counts[-1]:,}건을 발급' in text,True)
    text=page('tr-gib-2025.pdf',6)
    section=text.split('III-')[0]
    assert 'mütekabiliyet' in section
    for raw,amt in re.findall(r'^[ab]\) (Tek giriş|Müteaddit giriş|Tek transit|Çift transit) ([\d.,]+)',section,re.M):
        # The PDF is a 2025 tariff snapshot; an effective start day is not specified here.
        db.execute('INSERT INTO fee_schedule VALUES(?,?,?,?,?,?,?,?,?)',('TUR',None,'2025 tariff snapshot; reciprocity provisions apply',raw,None,float(amt.replace('.','').replace(',','.')),'TRY','tr-gib-2025.pdf','p6 II '+raw))
    check(db,'Türkiye entry and transit schedule rows',db.execute("select count(*) from fee_schedule where receiver='TUR'").fetchone()[0],4)
