"""Run with the Windows embeddable Python distribution after installing requirements."""
import sys,zipfile,importlib.metadata as meta
from pathlib import Path
runtime=Path(sys.executable).parent
app=Path('name.txt').read_text().strip()
site=runtime/'Lib/site-packages'
with zipfile.ZipFile('../'+app+'.zip','w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
 for f in zipfile.ZipFile(runtime/'py.zip').namelist():
  if f not in ['pythonw.exe']:z.write(runtime/f,'runtime/'+f)
 for line in Path('requirements.txt').read_text().splitlines():
  if not line or line.startswith('--'):continue
  dist=meta.distribution(line.split('==')[0])
  assert dist.version==line.split('==')[1]
  for p in dist.files:
   if '..' in p.parts or p.suffix=='.pyc' or p.name=='direct_url.json':continue
   z.write(site/p,'runtime/Lib/site-packages/'+str(p))
 for f in ['studio.py','engine.py','index.html','LICENSE','THIRD_PARTY.md','README.md','sample.json','icon.ico']:
  z.write(f,f)
 z.write(app+'.exe')
