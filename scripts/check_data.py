"""Validate existing manifest and immutable sources without third-party imports."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.data import ROOT,FILES,MANIFEST,digest,partitions,split

def main():
    baseline=json.loads((ROOT/'reports/source_hashes.json').read_text())
    assert baseline=={f:digest(ROOT/f) for f in FILES}, 'Source SHA-256 mismatch'
    before=digest(MANIFEST) if MANIFEST.exists() else None
    split()  # Valid existing manifest is reused, never rewritten.
    train,test=partitions()
    assert before is None or before==digest(MANIFEST)
    assert not {r['id'] for r in train}&{r['id'] for r in test}
    out=dict(train_count=len(train),test_count=len(test),id_overlap=[],source_hashes_unchanged=True,manifest_reused=before is not None,manifest_sha256=digest(MANIFEST))
    (ROOT/'reports/data_verification.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
    print(json.dumps(out,indent=2))

if __name__=='__main__': main()
