"""Verify the deployed preview and its manifest against the locally rendered workbench."""
import json
from playwright.sync_api import sync_playwright
from build import OUT,ROOT

def run(url):
    local=json.loads((ROOT/'project/app/build-manifest.json').read_bytes());checks={}
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
        page=b.new_page(viewport={'width':1080,'height':820});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        response=page.goto(url,wait_until='domcontentloaded',timeout=60000)
        checks['preview document']=response.status==200
        page.get_by_text('全球双边费用暂不可比较',exact=True).wait_for(timeout=60000)
        checks['strict default']=page.get_by_text('同口径比较',exact=True).is_visible()
        m=page.evaluate("async ()=>(await fetch('./build-manifest.json',{cache:'reload'})).json()")
        checks['active artifact']=m['sha256']==local['sha256'] and m['release_status']=='research_preview'
        page.get_by_role('button',name='数据质量审计',exact=True).click()
        checks['audit denominator']=page.get_by_text('42.7%',exact=True).is_visible()
        checks['new overseas issuance evidence']=page.get_by_text('2,317,200 份',exact=True).is_visible()
        checks['page errors']=not errors
        page.screenshot(path=OUT/'浏览器验收/在线预览.png')
        b.close()
    (OUT/'浏览器验收/在线验收.json').write_text(json.dumps({'url':url,'sha256':local['sha256'],'checks':checks},indent=2))
    if not all(checks.values()):raise AssertionError(checks)
    print(len(checks),0)
if __name__=='__main__':
    import sys
    run(sys.argv[1])
