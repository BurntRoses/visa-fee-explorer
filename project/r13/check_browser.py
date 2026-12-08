"""Drive the packaged online and single-file workbenches through their public controls."""
import csv
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
from threading import Thread
from playwright.sync_api import sync_playwright
from build import OUT,ROOT

APP=ROOT/'project/app'
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass


def run():
    folder=OUT/'浏览器验收';folder.mkdir(exist_ok=True)
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=APP))
    Thread(target=server.serve_forever,daemon=True).start()
    items=[]
    def verify(name,x):
        items.append({'check':name,'pass':bool(x)})
        if not x:raise AssertionError(name)
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
            for kind,url,width in [('静态网页',f'http://127.0.0.1:{server.server_port}/index.html',1160),('离线手机',(APP/'签证这笔钱-离线版.html').as_uri(),390)]:
                context=browser.new_context(viewport={'width':width,'height':830},accept_downloads=True)
                if kind=='离线手机':context.set_offline(True)
                page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url)
                def check(n,x):verify(kind+' '+n,x)
                def btn(s):return page.get_by_role('button',name=s,exact=True)
                page.get_by_text('全球双边费用暂不可比较').wait_for(timeout=45000)
                check('默认严格模式',page.get_by_text('同口径比较',exact=True).is_visible())
                page.get_by_label('比较范围',exact=True).select_option('short')
                check('两地短访零值',page.get_by_text('0 SGD',exact=True).is_visible() and page.get_by_text('0 THB',exact=True).is_visible())
                with page.expect_download() as ev:btn('导出当前范围').click()
                check('短访导出',len(list(csv.DictReader(open(ev.value.path(),encoding='utf-8-sig'))))==2)
                page.get_by_label('自然年',exact=True).select_option('2023')
                check('缺年',page.get_by_text('该国籍与年份没有已核实的完整短访比较样本。').is_visible())
                btn('固定账户历年实收').click()
                check('法国固定账户',page.get_by_text('261,000,000 EUR',exact=False).count()>0)
                page.get_by_label('年份',exact=True).select_option('2022');check('缺失账户',page.get_by_text('该年没有通过核验的同口径金额。').is_visible())
                btn('数据质量审计').click()
                check('保留完整分母',page.get_by_text('42.7%',exact=True).is_visible())
                page.screenshot(path=folder/(kind+'-归属.png'))
                page.get_by_placeholder('国家、地区或代码').fill('AUS')
                check('澳洲未归属',page.get_by_text('89.9%',exact=True).is_visible())
                page.get_by_text('原表与测算',exact=True).scroll_into_view_if_needed()
                check('韩国签发原表',page.get_by_text('2,317,200 份',exact=True).is_visible())
                btn('标准费情景').click()
                check('澳洲标准费',page.get_by_text('108,878,000 AUD',exact=True).is_visible())
                with page.expect_download() as ev:btn('导出本表').click()
                table=list(csv.DictReader(open(ev.value.path(),encoding='utf-8-sig')))
                check('情景导出溯源',any(r['quantity']=='60960' and r['currency']=='AUD' and r['quantity_url'] for r in table))
                btn('财政确认收入').click()
                check('澳洲确认收入',page.get_by_text('4,154,314,000 AUD',exact=True).is_visible())
                page.screenshot(path=folder/(kind+'-财政.png'))
                check('页面宽度',page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
                btn('全部已知数据').click()
                page.locator('[data-testid="chart-stage"] svg').first.wait_for(timeout=45000)
                check('历史图形可见',page.locator('[data-testid="chart-stage"] svg').count()>0)
                btn('严格可比分析').click()
                check('浏览器脚本错误',not errors);context.close()
            browser.close()
    finally:
        server.shutdown()
        (folder/'结果.json').write_text(json.dumps(items,ensure_ascii=False,indent=2))
    print(sum(r['pass'] for r in items),sum(not r['pass'] for r in items))
if __name__=='__main__':run()
