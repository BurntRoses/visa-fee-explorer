"""Restore omitted R12 input indexes in a reproduction checkout from the published register."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

def restore(root):
    records=json.loads((root/'data/processed/sources.json').read_bytes())
    packages=defaultdict(list)
    for r in records:
        packages[r.get('package')].append(r)
    def put(path,data):
        if path.exists():return
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    for pkg,rows in packages.items():
        if not pkg:continue
        folder=root/'data/research'/pkg
        put(folder/'sources.json',rows)
        files={}
        for row in records:
            if Path(row.get('local_path') or '').parent.name!=pkg:continue
            p=root/(row.get('local_path') or 'unarchived')
            if not p.is_file() or not row.get('url') or not row.get('sha256'):continue
            if hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:continue
            if p.parent.name==pkg:
                files[p.name]=row['url']
        raw=root/'data/raw'/pkg
        if pkg=='china_seasia':
            put(folder/'download-manifest.json',[r for r in rows if r['source_id']!='root_fee_web'])
        if pkg=='global_americas_africa':put(folder/'download_urls_registry.json',files)
        if pkg in ('china_visa_context_v4','asia_expansion_v6'):put(raw/'acquisition_urls.json',files)
        if pkg=='time_space':put(raw/'download_urls.json',files)
        if pkg=='history_expansion':
            put(raw/'download_manifest.json',[dict(name=n,url=u,year=int(re.search(r'20\d\d',n)[0])) for n,u in sorted(files.items()) if n.endswith('.xlsx') and re.search(r'20\d\d',n)])
        if pkg=='canada_history_v4':
            put(raw/'pdf_download_manifest.json',[dict(year=int(n[3:7]),url=u) for n,u in files.items() if re.fullmatch(r'pdf20\d\d.pdf',n)])
        if pkg=='temporal_expansion_v2':
            put(raw/'download_manifest.json',[dict(name=n,url=u,archived=True) for n,u in files.items()])
        if pkg=='americas_expansion_v6':
            put(raw/'co_query_manifest.json',[dict(name=n,url=u) for n,u in files.items() if n.startswith('co_')])
            dominican=[]
            for r in rows:
                m=re.fullmatch(r'amx6_do_(\d+)',r['source_id'])
                if m:
                    path=root/r['local_path']
                    if hashlib.sha256(path.read_bytes()).hexdigest()!=r['sha256']:raise ValueError(path)
                    dominican.append(dict(id=int(m[1]),name=str(path.relative_to(raw)),url=r['url'],title=r['title']))
            put(raw/'do_download_manifest.json',dominican)
        if pkg=='europe_expansion_v4':
            put(raw/'downloads_germany.json',[dict(filename=n,url=u) for n,u in files.items() if re.fullmatch(r'deu_national\d{4}.pdf',n)])
            put(raw/'downloads_accounts.json',[dict(filename=n,url=u) for n,u in files.items() if 'account' in n])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('project',type=Path)
    restore(p.parse_args().project.resolve())

