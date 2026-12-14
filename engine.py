import io,base64,time,json,zipfile
import pandas as pd,numpy as np,psutil,optuna,skops.io as sio
from sklearn import metrics as m,model_selection as ms
from sklearn.pipeline import make_pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler,RobustScaler,OneHotEncoder,OrdinalEncoder
from sklearn.feature_selection import VarianceThreshold
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.tree import DecisionTreeClassifier,DecisionTreeRegressor
from sklearn.neighbors import KNeighborsClassifier,KNeighborsRegressor
from sklearn.ensemble import (RandomForestClassifier,RandomForestRegressor,ExtraTreesClassifier,ExtraTreesRegressor,GradientBoostingClassifier,GradientBoostingRegressor,VotingClassifier,VotingRegressor)
from sklearn.dummy import DummyClassifier,DummyRegressor
from threadpoolctl import threadpool_limits
from pathlib import Path
optuna.logging.set_verbosity(optuna.logging.WARNING)
current={}
def read(data):
 if data.startswith('xlsx:'):
  b=io.BytesIO(base64.b64decode(data[5:]))
  if sum(i.file_size for i in zipfile.ZipFile(b).infolist())>30000000:raise ValueError('Oversize spreadsheet')
  return pd.read_excel(b)
 return (pd.read_json if data.strip().startswith(('[','{')) else pd.read_csv)(io.StringIO(data))
def load(c):
 x=read(c.get('data') or Path('sample.json').read_text())
 if not 20<=len(x)<=30000 or not 2<=len(x.columns)<=150:raise ValueError('Use 20–30000 rows and 2–150 columns')
 y=x.pop(c['target'])
 if y.isna().any():raise ValueError('Missing targets')
 cl=(not pd.api.types.is_numeric_dtype(y) or y.nunique()<=15 and (y%1==0).all()) if c['task']=='Auto' else c['task']=='Classification'
 return x,y,cl
def preview(c):
 x,y,cl=load(c)
 return dict(task='Classification' if cl else 'Regression',rows=len(x),duplicates=int(x.duplicated().sum()),missing=x.isna().sum().to_dict(),types=x.dtypes.astype(str).to_dict(),unique=x.nunique().to_dict(),highCardinality=[k for k in x.select_dtypes(exclude='number') if x[k].nunique()>50],target=y.value_counts().head(50).to_dict() if cl else y.describe().to_dict())
def train(c,d,log):
 seed=int(c['seed']);folds=int(c['folds']);limit=int(c['trials']);threads=int(c['threads'])
 if not (2<=folds<=10 and 3<=limit<=100 and 1<=threads<=8 and 1<=c['seconds']<=3600):raise ValueError('Check folds, trials, threads and time budget')
 x,y,cl=load(c);idx=np.arange(len(x));mode=c['validation']
 metric=c['metric'] if c['metric']!='Auto' else ('f1_macro' if cl else 'neg_root_mean_squared_error')
 if metric not in (['accuracy','balanced_accuracy','f1_macro'] if cl else ['neg_root_mean_squared_error','r2']):raise ValueError('Metric does not match task')
 scorer=m.get_scorer(metric)
 if mode=='Group':
  groups=x.pop(c['group'])
  tr,te=next(ms.GroupShuffleSplit(1,test_size=.2,random_state=seed).split(x,y,groups))
  cv=list(ms.GroupKFold(folds).split(x.iloc[tr],y.iloc[tr],groups.iloc[tr]))
 elif mode=='Time':
  tr,te=np.split(idx,[int(.8*len(x))]);cv=list(ms.TimeSeriesSplit(folds).split(tr))
 else:
  tr,te=ms.train_test_split(idx,test_size=.2,random_state=seed,stratify=y if cl and mode=='Auto' else None)
  cv=list((ms.StratifiedKFold if cl and mode=='Auto' else ms.KFold)(folds,shuffle=True,random_state=seed).split(tr,y.iloc[tr]))
 X,Y=x.iloc[tr],y.iloc[tr]
 num=list(X.select_dtypes(include='number'));cat=[i for i in X if i not in num]
 if cl and Y.nunique()>100:raise ValueError('Too many classes')
 def guard(**kw):
  log(**kw)
  if psutil.Process().memory_info().rss>c['memoryMB']*1048576:raise MemoryError('RAM budget exceeded')
 def build(f,h,sc,enc,imp):
  weight={'class_weight':'balanced'} if cl and c['balanced'] else {}
  kw=dict(random_state=seed)
  models={'Dummy':DummyClassifier() if cl else DummyRegressor(),
   'Linear':LogisticRegression(C=h,max_iter=700,**weight) if cl else Ridge(alpha=h),
   'Tree':(DecisionTreeClassifier if cl else DecisionTreeRegressor)(max_depth=2*h,**kw,**weight),
   'Forest':(RandomForestClassifier if cl else RandomForestRegressor)(n_estimators=40,max_depth=3*h,**kw,**weight),
   'Extra':(ExtraTreesClassifier if cl else ExtraTreesRegressor)(n_estimators=40,max_depth=3*h,**kw,**weight),
   'KNN':(KNeighborsClassifier if cl else KNeighborsRegressor)(n_neighbors=h+2),
   'Boost':(GradientBoostingClassifier if cl else GradientBoostingRegressor)(n_estimators=20*h,**kw)}
  pre=ColumnTransformer([('num',make_pipeline(SimpleImputer(strategy=imp),StandardScaler() if sc=='standard' else RobustScaler()),num),('cat',make_pipeline(SimpleImputer(strategy='most_frequent'),OneHotEncoder(handle_unknown='ignore',max_categories=32,sparse_output=False) if enc=='onehot' else OrdinalEncoder(handle_unknown='use_encoded_value',unknown_value=-1)),cat)])
  return make_pipeline(pre,VarianceThreshold(),models[f])
 families=[s.strip() for s in c['families'].split(',')]
 if not set(families)<=set('Linear Tree Forest Extra KNN Boost'.split()):raise ValueError('Unknown model family')
 space=dict(f= families,h=[1,2,3,5],sc=['standard','robust'],enc=['onehot','ordinal'],imp=['median','mean'])
 sampler={'Grid':optuna.samplers.GridSampler(space,seed=seed),'Random':optuna.samplers.RandomSampler(seed=seed),'TPE':optuna.samplers.TPESampler(seed=seed,n_startup_trials=4)}[c['sampler']]
 study=optuna.create_study(direction='maximize',sampler=sampler,pruner=optuna.pruners.MedianPruner(n_startup_trials=3))
 board=[];valid=[]
 def objective(t):
  i=len(board);params={k:t.suggest_categorical(k,v) for k,v in space.items()}
  if i<2:params=dict(f='Dummy' if i==0 else families[0],h=1,sc='standard',enc='onehot',imp='median')
  row=dict(trial=i,**params,status='Running');board.append(row);start=time.monotonic()
  try:
   pipe=build(**params);scores=[]
   for j,(a,b) in enumerate(cv):
    guard(board=board.copy(),family=params['f'])
    pipe.fit(X.iloc[a],Y.iloc[a]);scores.append(scorer(pipe,X.iloc[b],Y.iloc[b]))
    if not np.isfinite(scores[-1]):raise ValueError('Undefined metric')
    t.report(float(np.mean(scores)),j)
    if i>=2 and c['prune'] and t.should_prune():raise optuna.TrialPruned()
   t0=time.perf_counter();pipe.predict(X.iloc[b]);lat=(time.perf_counter()-t0)*1000
   row.update(status='Complete',score=np.mean(scores),std=np.std(scores),ms=lat,size=len(sio.dumps(pipe)))
   valid.append((row['score'],i,pipe));return row['score']
  except optuna.TrialPruned:row.update(status='Pruned');raise
  except (ValueError,TypeError) as e:row.update(status='Failed',error=str(e));return None
  finally:row['seconds']=time.monotonic()-start
 with threadpool_limits(threads):
  for _ in range(2):objective(optuna.trial.FixedTrial({k:v[0] for k,v in space.items()}))
  study.optimize(objective,n_trials=limit-2)
  guard()
  if not valid:raise ValueError('No successful pipeline')
  valid.sort(key=lambda v:-v[0]);best=valid[0][2]
  ensemble=None
  if len(valid)>1:
   ensemble=(VotingClassifier if cl else VotingRegressor)([(str(i),p) for _,i,p in valid[:3]],**({'voting':'soft'} if cl else {}))
  def evaluate(pipe):
   guard();pipe.fit(X,Y);pred=pipe.predict(x.iloc[te]);truth=y.iloc[te]
   if cl:
    res=dict(accuracy=m.accuracy_score(truth,pred),balanced=m.balanced_accuracy_score(truth,pred),F1=m.f1_score(truth,pred,average='macro'),precision=m.precision_score(truth,pred,average='macro',zero_division=0),recall=m.recall_score(truth,pred,average='macro',zero_division=0),confusion=m.confusion_matrix(truth,pred))
    if len(pipe.classes_)==2 and truth.nunique()==2:
     prob=pipe.predict_proba(x.iloc[te])[:,1];res.update(AUC=m.roc_auc_score(truth,prob),AP=m.average_precision_score(truth==pipe.classes_[1],prob))
   else:res=dict(RMSE=m.root_mean_squared_error(truth,pred),MAE=m.mean_absolute_error(truth,pred),R2=m.r2_score(truth,pred),residuals=(truth-pred).tolist())
   return res
  metrics=evaluate(best);ens=evaluate(ensemble) if ensemble else None
  baseline={str(i):evaluate(p) for _,i,p in valid if i<2}
  sio.dump(best,d/'pipeline.skops')
  current.clear();current[d.name]=best
  (d/'predict.py').write_text("import pandas as pd,skops.io as s,sys\np=s.load('pipeline.skops',trusted=['numpy.dtype'])\npd.DataFrame({'prediction':p.predict(pd.read_csv(sys.argv[1]))}).to_csv('predictions.csv',index=False)")
  (d/'pipeline.json').write_text(json.dumps(board[valid[0][1]]))
  try:importance=optuna.importance.get_param_importances(study)
  except (ValueError,RuntimeError):importance={}
  return dict(metrics=metrics,ensemble=ens,baseline=baseline,importance=importance,winner=valid[0][1],metric=metric,split=[tr,te],space=space,board=board)
def extra(action,c,d):
 if d.name not in current:raise ValueError('Re-run to activate this pipeline')
 pred=current[d.name].predict(read(c['csv']))
 pd.DataFrame(dict(prediction=pred)).to_csv(d/'predictions.csv',index=False)
 return pred.tolist()
