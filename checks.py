import os,sys,tempfile
sys.path.insert(0,os.getcwd())
from studio import *
from sklearn.datasets import load_iris,load_diabetes
import skops.io as sio
c=json.loads('{"profile":"Balanced","target":"target","task":"Auto","metric":"Auto","sampler":"TPE","validation":"Auto","group":"","trials":14,"seconds":120,"folds":3,"threads":2,"memoryMB":1800,"seed":42,"families":"Linear,Tree,Forest,Extra,KNN,Boost","balanced":false,"prune":false}')

c.update(prune=True,trials=12,sampler='Random',data=Path('sample.json').read_text())
with tempfile.TemporaryDirectory() as t:
 d=Path(t)
 a=engine.train(c,d,lambda **kw:None)
 print([r['status'] for r in a['board']])
 assert any(r['status']=='Pruned' for r in a['board'])
 try:engine.train(dict(c,memoryMB=1),d,lambda **kw:None)
 except MemoryError:pass
 else:raise AssertionError()
 f=engine.read(c['data']);f['group']=np.arange(len(f))%15;f['color']=np.where(f['group']<5,'a','b')
 f.iloc[1,1]=np.nan
 for mode in ['Time','Group']:
  a=engine.train(dict(c,data=f.to_json(orient='records'),validation=mode,group='group',task='Regression',trials=4),d,lambda **kw:None)
  u,v=a['split']
  if mode=='Group':assert not set(f.group[u])&set(f.group[v])
  else:assert max(u)<min(v)
 print('Budget, time and group checks passed')
from unittest.mock import patch
with tempfile.TemporaryDirectory() as t:
 with patch.object(engine.LogisticRegression,'fit',side_effect=ValueError('deliberate fit failure')):
  result=engine.train(dict(c,prune=False),Path(t),lambda **kw:None)
  assert result['board'][1]['status']=='Failed' and result['metrics']
  print('Failure recovery passed')
