import os,sys,tempfile
sys.path.insert(0,os.getcwd())
from studio import *
from sklearn.datasets import load_iris,load_diabetes
import skops.io as sio
c=json.loads('{"profile":"Balanced","target":"target","task":"Auto","metric":"Auto","sampler":"TPE","validation":"Auto","group":"","trials":14,"seconds":120,"folds":3,"threads":2,"memoryMB":1800,"seed":42,"families":"Linear,Tree,Forest,Extra,KNN,Boost","balanced":false,"prune":false}')
out=[]
for dataset in (load_iris,load_diabetes):
 df=dataset(as_frame=True).frame
 c['data']=df.to_json(orient='records',double_precision=15)
 if not out:Path('sample.json').write_text(c['data'])
 print(engine.preview(c)['task'],flush=True)
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp)
  res=engine.train(c,d,lambda **kw:None)
  a,b=res.pop('split');assert not set(a)&set(b)
  assert len(set(r['f'] for r in res['board'] if r['status']=='Complete'))>=4
  csv=df.head().to_csv(index=False)
  pred=engine.extra('batch',dict(csv=csv),d)
  p=sio.load(d/'pipeline.skops',trusted=['numpy.dtype'])
  assert np.allclose(pred,p.predict(engine.read(csv)))
  print(res['winner'],{k:v for k,v in res['metrics'].items() if k!='residuals'},flush=True)
  out.append(res)
Path('benchmark.json').write_bytes(encode(out))
