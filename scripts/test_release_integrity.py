"""Real evaluate preflight in normal/-O modes, plus isolated byte tampering."""
import sys,subprocess,json,copy,shutil,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.data import ROOT,FILES,digest
from skincare.integrity import require
OUT=ROOT/'reports/remediation_20261115'

CHILD='''import sys,json
from pathlib import Path
from skincare.integrity import IntegrityError,ConfigurationError
from skincare import search
from scripts.manage import evaluate
class EvaluationStarted(RuntimeError):pass
def forbidden(*a,**kw):raise EvaluationStarted('runtime constructor reached')
search.Search.__init__=forbidden
try:evaluate(sys.argv[1],sys.argv[2])
except (IntegrityError,ConfigurationError) as e:
 print(json.dumps(dict(blocked=True,type=type(e).__name__,message=str(e),optimized=bool(sys.flags.optimize),output_created=Path(sys.argv[2]).exists())));sys.exit(0)
except Exception as e:
 print(json.dumps(dict(blocked=False,type=type(e).__name__,optimized=bool(sys.flags.optimize),output_created=Path(sys.argv[2]).exists())));sys.exit(2)
sys.exit(3)
'''

def main():
 fixtures=OUT/'hash_fixtures';fixtures.mkdir(exist_ok=False)
 frozen=json.loads((ROOT/'artifacts/frozen_config.json').read_text(encoding='utf-8'));results=[]
 mutations={
 'model':lambda f:f.update(model_sha256='0'*64),'manifest':lambda f:f.update(manifest_sha256='0'*64),
 'context':lambda f:f['policy_hashes'].update({'context.py':'0'*64}),
 'scope':lambda f:f['policy_hashes'].update({'scope.py':'0'*64}),
 'integrity':lambda f:f['policy_hashes'].update({'integrity.py':'0'*64}),
 'missing_policy':lambda f:f['policy_hashes'].pop('context.py'),
 'app':lambda f:f['execution_hashes'].update({'app.py':'0'*64}),
 'serve':lambda f:f['execution_hashes'].update({'serve.py':'0'*64}),
 'missing_execution':lambda f:f.update(execution_hashes={}),
 'params':lambda f:f['params'].update(threshold=.31),
 'version':lambda f:f.update(runtime_version='wrong-version'),
 'schema':lambda f:f.pop('schema_version'),'strict':lambda f:f.update(strict_release=False),
 'data':lambda f:f['data_hashes'].update({FILES[0]:'0'*64})}
 jobs=[]
 for mode in [False,True]:
  for name,change in mutations.items():
   f=copy.deepcopy(frozen);change(f);p=fixtures/(name+('_O' if mode else '')+'.json');p.write_text(json.dumps(f),encoding='utf-8')
   jobs.append((name,mode,p,ROOT))
 def run(job):
  name,mode,p,cwd=job;target=fixtures/('rejected_'+name+('_O' if mode else ''))
  proc=subprocess.run([sys.executable,'-B',*(['-O'] if mode else []),'-c',CHILD,str(p),str(target)],cwd=cwd,capture_output=True,text=True)
  data=json.loads(proc.stdout.strip().splitlines()[-1]) if proc.stdout.strip() else dict(blocked=False,stderr=proc.stderr[-1000:])
  require(proc.returncode==0 and data.get('blocked') and not target.exists(),'Hash tamper was not stopped before evaluation: '+name)
  return dict(case=name,mode='optimized' if mode else 'normal',**data)
 with ThreadPoolExecutor(max_workers=4) as pool:results.extend(pool.map(run,jobs))
 clone=fixtures/'clone';clone.mkdir()
 for folder in ('skincare','scripts'):
  shutil.copytree(ROOT/folder,clone/folder,ignore=shutil.ignore_patterns('__pycache__'))
 for name in set([*FILES,*frozen['execution_hashes'],'artifacts/search.pkl','artifacts/split.json','artifacts/frozen_config.json','artifacts/release_manifest.json']):
  destination=clone/name;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,destination)
 # Positive preflight in the isolated clone, with no credentials or service.
 for mode in [False,True]:
  proc=subprocess.run([sys.executable,'-B',*(['-O'] if mode else []),'-c','from skincare.search import policy_hashes; from skincare.integrity import validate_release; validate_release(policy_hashes()); print("allowed")'],cwd=clone,capture_output=True,text=True)
  require(proc.returncode==0 and 'allowed' in proc.stdout,'Correct clone was not allowed: '+proc.stderr[-1000:])
  results.append(dict(case='valid_clone_preflight',mode='optimized' if mode else 'normal',allowed=True))
 for name in ['artifacts/search.pkl','artifacts/split.json','artifacts/frozen_config.json','skincare/context.py','skincare/scope.py','skincare/integrity.py','app.py','serve.py','requirements-runtime-lock.txt',*FILES]:
  path=clone/name;raw=path.read_bytes()
  try:
   path.write_bytes(raw+b'\n ' if path.suffix!='.pkl' else b'bad pickle: must never be loaded')
   for mode in [False,True]:results.append(run(('bytes_'+name.replace('/','_'),mode,clone/'artifacts/frozen_config.json',clone)))
  finally:path.write_bytes(raw)
 # Correct hashes must permit the actual 140-record evaluator in both modes.
 for mode in [False,True]:
  target=OUT/('evaluation_optimized' if mode else 'evaluation_normal');log=OUT/('evaluation_O.log' if mode else 'evaluation_normal.log')
  code='from scripts.manage import evaluate; import sys; evaluate(output_dir=sys.argv[1])'
  with log.open('w',encoding='utf-8') as stream:
   proc=subprocess.run([sys.executable,'-B',*(['-O'] if mode else []),'-c',code,str(target)],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
  require(proc.returncode==0,'Valid evaluation failed: '+str(log))
  summary=json.loads((target/'evaluation_summary.json').read_text(encoding='utf-8'))
  require(summary['total']==140 and summary['frozen_config']['policy_hashes']==summary['runtime_config']['policy_hashes'],'Invalid evaluation provenance')
  results.append(dict(case='valid_actual_evaluation',mode='optimized' if mode else 'normal',allowed=True,total=140,version=summary['runtime_config']['version']))
 (OUT/'hash_checks.json').write_text(json.dumps(dict(passed=True,results=results),ensure_ascii=False,indent=2),encoding='utf-8')
 print('Hash checks passed:',len(results))

if __name__=='__main__':main()
