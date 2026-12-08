"""Retrieve annually reconciled tables; retain HTTP failures as failures, not empty tables."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,subprocess
root=Path(__file__).resolve().parent/'sources'
base='https://travel.state.gov/content/dam/visas/Statistics/Non-Immigrant-Statistics/NIVDetailTables/'
def get(year):
 name=f'FY{year%100:02d}NIVDetailTable.pdf'
 dest=root/name
 for host in ['travel.state.gov','adoption.state.gov']:
  url=(base+name).replace('travel.state.gov',host)
  r=subprocess.run(['curl','--proxy','http://127.0.0.1:7898','--max-time','23','-L','-sS','-o',str(dest)+'.tmp','-w','%{http_code}',url],capture_output=True,text=True)
  tmp=Path(str(dest)+'.tmp')
  if tmp.exists() and r.stdout=='200' and tmp.open('rb').read(5)==b'%PDF-':
   tmp.replace(dest)
   return dict(year=year,file=name,url=url,status='downloaded',sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
  tmp.unlink(missing_ok=True)
 return dict(year=year,url=base+name,status='download_failed',last_status=r.stdout)
with ThreadPoolExecutor(max_workers=6) as ex: data=list(ex.map(get,range(2011,2025)))
(root/'us-annual-files.json').write_text(json.dumps(data,indent=2))
print([(r['year'],r['status']) for r in data])
