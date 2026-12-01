"""Freeze existing immutable resources and current code; never rebuild data."""
import json,hashlib,sys,shutil
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.data import ROOT,FILES,MANIFEST,digest,partitions
from skincare.integrity import EXECUTION_FILES,require

def freeze(output=None):
 from skincare.search import policy_hashes,MODEL
 from skincare import db
 from skincare.graph_store import verify
 output=Path(output or ROOT/'reports/remediation_20261115');output.mkdir(parents=True,exist_ok=True)
 before=json.loads((output/'before.json').read_text(encoding='utf-8')) if (output/'before.json').exists() else None
 resources={f:digest(ROOT/f) for f in FILES}
 if before:
  before['files']={k.replace('\\','/'):v for k,v in before['files'].items()}
  for name in [*FILES,'artifacts/split.json','artifacts/search.pkl']:
   require(before['files'][name]==digest(ROOT/name),'Cannot freeze changed immutable resource: '+name)
 partitions()
 import pickle
 model=pickle.loads(MODEL.read_bytes())
 from skincare.admin_service import runtime_config
 active=runtime_config()
 params=active['params'] if active else model['params']
 require(params==model['params'],'Index and runtime parameter mismatch')
 policies=policy_hashes();execution={f:digest(ROOT/f) for f in EXECUTION_FILES}
 assets={p.relative_to(ROOT).as_posix():digest(p) for p in sorted((ROOT/'assets').rglob('*')) if p.is_file()}
 payload=dict(policy_hashes=policies,execution_hashes=execution,data_hashes=resources,model_sha256=digest(MODEL),manifest_sha256=digest(MANIFEST),params=params,assets=assets)
 identity=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest();release='20261115-remediation-'+identity[:12]
 require(not active or active['version']==release,'Active DB configuration must match frozen release; not changed automatically')
 frozen=dict(schema_version=2,strict_release=True,runtime_version=release,release=release,params=params,model_sha256=digest(MODEL),manifest_sha256=digest(MANIFEST),source_sha256=digest(ROOT/FILES[0]),policy_hashes=policies,data_hashes=resources,execution_hashes=execution,semantic_accuracy=None,status='Frozen code; clinical approval and independent semantic grading remain pending')
 path=ROOT/'artifacts/frozen_config.json';history=ROOT/'artifacts/versions';history.mkdir(exist_ok=True)
 for current in [path,ROOT/'artifacts/release_manifest.json']:
  if current.exists():
   archived=history/(current.stem+'_'+digest(current)+'.json')
   if not archived.exists():shutil.copy2(current,archived)
 path.write_text(json.dumps(frozen,ensure_ascii=False,indent=2),encoding='utf-8')
 with db.graph() as driver:graph=verify(driver)
 manifest=dict(**payload,release=release,release_hash=identity,frozen_config_sha256=digest(path),graph=graph,frozen_at_utc=datetime.now(timezone.utc).isoformat())
 text=json.dumps(manifest,ensure_ascii=False,indent=2)
 (ROOT/'artifacts/release_manifest.json').write_text(text,encoding='utf-8')
 (history/('release_'+identity+'.json')).write_text(text,encoding='utf-8')
 (output/'release_manifest.json').write_text(text,encoding='utf-8')
 from skincare.integrity import validate_release
 validate_release(policies)
 print(release);return manifest

if __name__=='__main__':freeze(sys.argv[1] if len(sys.argv)>1 else None)
