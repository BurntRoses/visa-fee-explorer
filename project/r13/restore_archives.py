"""Restore the exact public R12 originals into the checkout from verified release packs."""
import hashlib,json,sys,zipfile
from pathlib import Path
from shutil import copyfileobj

project=Path(__file__).resolve().parents[1]
packs=Path(sys.argv[1]).resolve()
index=json.loads((packs/'source-archives.json').read_text())
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
manifest={r['path']:r for r in index['files']}
seen=set()
for pack in index['packs']:
 source=packs/pack['name']
 if digest(source)!=pack['sha256']:raise ValueError(pack['name'])
 with zipfile.ZipFile(source) as z:
  for name in z.namelist():
   if name not in manifest or name in seen:raise ValueError(name)
   dst=(project/name).resolve()
   if not dst.is_relative_to(project/'data/raw'):raise ValueError(name)
   dst.parent.mkdir(parents=True,exist_ok=True)
   if not dst.exists():
    tmp=dst.with_name(dst.name+'.restore')
    with z.open(name) as f,tmp.open('wb') as g:copyfileobj(f,g)
    if digest(tmp)!=manifest[name]['sha256']:raise ValueError(name)
    tmp.replace(dst)
   elif digest(dst)!=manifest[name]['sha256']:raise ValueError(name)
   seen.add(name)
if seen!=set(manifest):raise ValueError('missing files')
print(len(seen),'originals verified')
