"""Mandatory release checks. These guards remain active under python -O."""
import json
from pathlib import Path

class IntegrityError(RuntimeError):
    """Source, model, graph or executable bytes differ from their contract."""

class ConfigurationError(ValueError):
    """Malformed or incompatible frozen configuration."""

def require(condition,message='Integrity check failed'):
    if not condition:raise IntegrityError(str(message))

EXECUTION_FILES=('app.py','serve.py','scripts/manage.py','scripts/calibrate.py',
                 'scripts/review_release.py','scripts/freeze_release.py',
                 'scripts/package_release.py','requirements.txt','requirements-dev.txt','requirements-lock.txt','requirements-runtime-lock.txt')

def read_json(path):
    try:return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError,ValueError) as exc:raise ConfigurationError('Cannot read release configuration: '+Path(path).name) from exc

def validate_release(current_policy,frozen_path=None):
    from .data import ROOT,FILES,MANIFEST,digest
    active_path=ROOT/'artifacts/frozen_config.json'
    active=read_json(active_path);anchor=read_json(ROOT/'artifacts/release_manifest.json')
    if not isinstance(active,dict) or not isinstance(anchor,dict):raise ConfigurationError('Invalid active release object')
    require(anchor.get('frozen_config_sha256')==digest(active_path),'Frozen configuration differs from release manifest')
    frozen=read_json(frozen_path or active_path)
    required={'params','runtime_version','model_sha256','manifest_sha256','policy_hashes','data_hashes','execution_hashes','strict_release','schema_version'}
    if not isinstance(frozen,dict) or not required<=frozen.keys():raise ConfigurationError('Incomplete frozen configuration')
    if frozen['schema_version']!=2 or frozen['strict_release'] is not True:raise ConfigurationError('Unsupported or non-strict release')
    for field in ('policy_hashes','data_hashes','execution_hashes','params'):
        if not isinstance(frozen[field],dict):raise ConfigurationError('Invalid mapping: '+field)
    from .admin_service import validate_params
    try:validate_params(frozen['params'])
    except (ValueError,TypeError,KeyError) as exc:raise ConfigurationError('Invalid frozen parameters') from exc
    if not isinstance(frozen['runtime_version'],str) or not frozen['runtime_version']:raise ConfigurationError('Missing runtime version')
    require(frozen==active,'Evaluation configuration is not the active anchored release')
    require(frozen['runtime_version']==anchor.get('release'),'Release version mismatch')
    require(frozen['model_sha256']==digest(ROOT/'artifacts/search.pkl'),'Model hash mismatch')
    require(frozen['manifest_sha256']==digest(MANIFEST),'Manifest hash mismatch')
    require(frozen['policy_hashes']==current_policy,'Policy hash mismatch')
    require(frozen['data_hashes']=={f:digest(ROOT/f) for f in FILES},'Source data hash mismatch')
    require(set(frozen['execution_hashes'])==set(EXECUTION_FILES),'Incomplete execution hash coverage')
    require(all(digest(ROOT/f)==sha for f,sha in frozen['execution_hashes'].items()),'Execution hash mismatch')
    require(anchor.get('policy_hashes')==current_policy,'Release policy mismatch')
    require(anchor.get('model_sha256')==frozen['model_sha256'] and anchor.get('manifest_sha256')==frozen['manifest_sha256'],'Release resource mismatch')
    return frozen
