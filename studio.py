import os,sys,json,time,secrets,threading,webbrowser,platform,hashlib,html,traceback
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
os.chdir(Path(__file__).resolve().parent)
sys.path.insert(0,os.getcwd())
import psutil, numpy as np, engine
root=Path('runs')
root.mkdir(exist_ok=True)
stop=threading.Event()
state={}
lock=threading.Lock()
def encode(x):
 return json.dumps(x,default=lambda a:a.tolist(),allow_nan=False,ensure_ascii=False).encode()
def run(c):
 global state
 d=root/(time.strftime('%Y%m%d-%H%M%S-')+secrets.token_hex(3))
 d.mkdir()
 start=time.monotonic()
 def log(**kw):
  state.update(kw)
  if stop.is_set():raise InterruptedError()
  if time.monotonic()-start>float(c.get('seconds',600)):raise ValueError('Time budget exhausted')
 state=dict(status='Running',id=d.name,started=time.time(),config=c,runtime=sys.version.split()[0],cpu=platform.processor(),sha256=hashlib.sha256(encode(c.get('data',''))).hexdigest())
 try:
  result=engine.train(c,d,log)
  encode(result)
  state.update(result,status='Complete')
 except InterruptedError:state.update(status='Cancelled')
 except Exception as e:
  traceback.print_exc()
  state.update(status='Error',error=str(e) or type(e).__name__)
 finally:
  state.update(duration=time.monotonic()-start)
  try:
   b=encode(state)
   (d/'results.json').write_bytes(b)
   (d/'report.html').write_text('<meta charset=utf-8><style>pre{white-space:pre-wrap}</style><h1>Experiment '+d.name+'</h1><pre>'+html.escape(json.dumps(json.loads(b),indent=2))+'</pre>',encoding='utf8')
  finally:lock.release()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  if self.headers.get('Host')!=host or self.path!='/'+token:return self.send_error(403)
  self.send_response(200)
  self.send_header('Content-Type','text/html;charset=utf-8')
  self.send_header('Referrer-Policy','no-referrer')
  self.send_header('X-Frame-Options','DENY')
  self.end_headers()
  self.wfile.write(Path('index.html').read_bytes())
 def do_POST(self):
  if self.path!='/'+token or self.headers.get('Host')!=host or self.headers.get('X-Studio')!='1' or self.headers.get('Origin')!='http://'+host:return self.send_error(403)
  try:
   n=int(self.headers['Content-Length'])
   if not 0<n<12000000:raise ValueError('Request exceeds limit')
   action,c=json.loads(self.rfile.read(n))
   if action=='start':
    if not lock.acquire(False):raise ValueError('Already running')
    stop.clear()
    threading.Thread(target=run,args=(c,)).start()
    r=True
   elif action=='stop':stop.set();r=True
   elif action=='state':r=dict(state,busy=lock.locked(),ram=round(psutil.Process().memory_info().rss/1048576),cpuUsage=psutil.cpu_percent())
   elif action=='history':r=sorted([p.parent.name for p in root.glob('*/results.json')],reverse=True)
   elif action=='preview':r=engine.preview(c)
   elif action=='quit' and not lock.locked():threading.Thread(target=server.shutdown).start();r=True
   else:
    d=root/c['id']
    if d.resolve().parent!=root.resolve() or not (d/'results.json').exists():raise ValueError('Unknown experiment')
    if action=='files':r=[p.name for p in d.iterdir() if p.is_file()]
    elif action=='download':
     p=d/c['file']
     if p.resolve().parent!=d.resolve():raise ValueError()
     self.send_response(200);self.end_headers();self.wfile.write(p.read_bytes());return
    else:r=engine.extra(action,c,d)
   b=encode(r)
  except Exception as e:b=encode(dict(problem=str(e) or 'Invalid request'))
  self.send_response(200);self.end_headers();self.wfile.write(b)
if __name__=='__main__':
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
 host='127.0.0.1:'+str(server.server_port)
 token=secrets.token_urlsafe()
 url='http://'+host+'/'+token
 print(url,flush=True)
 if '--test' not in sys.argv:webbrowser.open(url)
 server.serve_forever()
 server.server_close()
