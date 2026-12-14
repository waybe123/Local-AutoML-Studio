import sys,subprocess,time,os
from pathlib import Path
from playwright.sync_api import sync_playwright
folder=Path(sys.argv[1]).resolve()
p=subprocess.Popen([str(folder/(Path('name.txt').read_text().strip()+'.exe')),'--test'],cwd=folder,stdout=subprocess.PIPE)
url=p.stdout.readline().decode().strip()
assert url.startswith('http://127.0.0.1:')
with sync_playwright() as w:
 b=w.chromium.launch(channel='msedge',headless=True)
 page=b.new_page(viewport={'width':1500,'height':1000})
 page.on('pageerror',lambda e:print(e))
 page.goto(url)
 try:
  page.evaluate("async()=>{data="+repr(Path('sample.json').read_text())+";await preview()}")
  page.click('#start')
  page.wait_for_function("last.status==='Complete' && !last.busy || last.status==='Error'",timeout=120000)
  print(page.evaluate("last.metrics"),flush=True)
  assert page.evaluate("last.status==='Complete' && !!last.metrics")
  assert page.evaluate("document.querySelectorAll('svg circle,svg polyline').length>0")
  assert page.evaluate("async()=> (await api('batch',{id:last.id,csv:"+repr(__import__('pandas').read_json('sample.json').to_csv(index=False))+"})).length===150")
  assert page.evaluate("async()=> (await api('files',{id:last.id})).includes('pipeline.skops')")
  page.screenshot(path='screen.png')
  page.evaluate("""async()=>{let c=cfg();c.epochs=500;c.rounds=100;c.trials=100;await api('start',c);await api('stop')}""")
  page.wait_for_function("async()=>!(await api('state')).busy",timeout=30000)
  assert page.evaluate("async()=>(await api('state')).status")=='Cancelled'
 finally:
  print(page.locator('#err').inner_text())
  page.evaluate("api('quit')")
  b.close()
p.wait(timeout=15)

