"""Versioned, fail-closed source distribution; no old submission overwrite."""
import sys,json,zipfile,re,hashlib,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.data import ROOT,digest
from skincare.integrity import require,validate_release

def package(output=None):
 from skincare.search import policy_hashes
 frozen=validate_release(policy_hashes());release=frozen['runtime_version']
 target=Path(output or ROOT/'outputs'/('skincare_'+release+'.zip'))
 if target.exists():raise FileExistsError(str(target))
 files=[]
 forbidden={'.env','.venv','__pycache__','.git','.codex','.agents','.aws','node_modules','.test_tmp'}
 for folder in ('skincare','scripts','dataset','docs','assets'):
  files.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and not forbidden.intersection(p.relative_to(ROOT).parts) and p.suffix.lower() not in ('.pyc','.log','.zip','.tmp') and not p.name.startswith('.env'))
 files += [ROOT/f for f in ['README.md','requirements.txt','requirements-dev.txt','requirements-lock.txt','requirements-runtime-lock.txt','.env.example','.gitignore','app.py','serve.py','start_chatbot.ps1','DATA_CLEAN.xlsx','DATA_Q&A.xlsx','artifacts/split.json','artifacts/search.pkl','artifacts/frozen_config.json','artifacts/release_manifest.json']]
 review=ROOT/'reports/remediation_20261115'
 for pattern in ('clinical_*.csv','independent_review_*.csv','adjudication.csv','review_status.json','data_comparison.csv','data_comparison.json'):
  files.extend(review.glob(pattern))
 required={p.relative_to(ROOT).as_posix() for p in (ROOT/'skincare').glob('*.py')}
 required.update(frozen['execution_hashes']);required.update(frozen['data_hashes'])
 require(all(p.is_file() for p in files),'A required distribution file is absent')
 from dotenv import dotenv_values
 secrets=[str(v).encode() for k,v in dotenv_values(ROOT/'.env').items() if v and len(str(v))>=4 and any(t in k.upper() for t in ('PASSWORD','SECRET','TOKEN','API_KEY'))]
 entries={};hashes={}
 for p in sorted(set(files)):
  name=p.relative_to(ROOT).as_posix();raw=p.read_bytes()
  require(not forbidden.intersection(Path(name).parts),'Forbidden archive path: '+name)
  require(not any(secret in raw for secret in secrets),'Known secret found; package aborted: '+name)
  if p.suffix.lower() in ('.py','.md','.txt','.json','.ps1'):
   require(not re.search(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\bsk-[A-Za-z0-9]{24,}|AKIA[0-9A-Z]{16}\b',raw),'Secret-shaped content found: '+name)
  entries[name]=raw;hashes[name]=hashlib.sha256(raw).hexdigest()
 require(required<=entries.keys(),'Missing runtime modules/resources/dependencies')
 manifest=dict(release=release,frozen_config_sha256=digest(ROOT/'artifacts/frozen_config.json'),files=hashes,known_secret_scan=True,heuristic_secret_scan=True)
 entries['PACKAGE_MANIFEST.json']=json.dumps(manifest,ensure_ascii=False,indent=2).encode()
 target.parent.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED) as z:
  for name,raw in sorted(entries.items()):z.writestr(name,raw)
 with zipfile.ZipFile(target) as z:
  require(set(z.namelist())==set(entries),'ZIP entry mismatch')
  require(all(hashlib.sha256(z.read(n)).hexdigest()==sha for n,sha in hashes.items()),'ZIP content mismatch')
 print(str(target));return dict(path=str(target),sha256=digest(target),entries=len(entries),release=release,missing_modules=[])

if __name__=='__main__':package(sys.argv[1] if len(sys.argv)>1 else None)
