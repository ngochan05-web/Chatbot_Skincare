"""Offline data/build commands and explicit local database setup."""
import argparse
import csv
import json
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.integrity import require
from skincare.data import ROOT, FILES, digest, records, split, partitions

def write_json(path,value):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')

def integrity():
    from collections import Counter
    import zipfile
    import xml.etree.ElementTree as ET
    baseline=ROOT/'reports/source_hashes.json'
    hashes={f:digest(ROOT/f) for f in FILES}
    if baseline.exists(): require(json.loads(baseline.read_text()) == hashes, 'SHA-256 nguồn đã thay đổi')
    else: write_json(baseline,hashes)
    rows=records(); pairs={(r['question'],r['answer']) for r in rows}
    excel=[]
    for filename in FILES[2:]:
        # XLSX is ZIP/XML. Audit with the standard library even before pip setup.
        ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        with zipfile.ZipFile(ROOT/filename) as book:
          strings=[''.join(n.itertext()) for n in ET.fromstring(book.read('xl/sharedStrings.xml'))] if 'xl/sharedStrings.xml' in book.namelist() else []
          for sheet_name in [n for n in book.namelist() if n.startswith('xl/worksheets/sheet') and n.endswith('.xml')]:
            xml=ET.fromstring(book.read(sheet_name)); values=[]; width=0
            numbered=[]
            for node in xml.findall('.//m:row',ns):
                row={}
                for cell in node.findall('m:c',ns):
                    letters=''.join(c for c in cell.attrib['r'] if c.isalpha()); col=0
                    for c in letters: col=col*26+ord(c)-64
                    width=max(width,col); value=cell.find('m:v',ns)
                    text=value.text if value is not None else None
                    if cell.get('t')=='s' and text is not None: text=strings[int(text)]
                    elif cell.get('t')=='inlineStr': text=''.join(cell.find('m:is',ns).itertext())
                    row[col-1]=text
                numbered.append((int(node.attrib['r']),row))
            values=[tuple(row.get(i) for i in range(width)) for _,row in numbered]
            headers=[{'row':i+1,'values':[str(v) if v is not None else '' for v in row]} for i,row in enumerate(values[:5])]
            # Report exact cell matches without assuming column names or silently merging.
            hits=[]
            for qi in range(width):
                for ai in range(width):
                    if qi==ai: continue
                    candidate=[(r[qi],r[ai]) for r in values if len(r)>max(qi,ai) and isinstance(r[qi],str) and isinstance(r[ai],str)]
                    count=sum(pair in pairs for pair in candidate)
                    if count: hits.append(dict(question_column=qi+1,answer_column=ai+1,matching_rows=count,candidate_rows=len(candidate),unmatched_examples=[list(p) for p in candidate if p not in pairs][:3]))
            qi,ai=(2,5) if filename=='DATA_CLEAN.xlsx' else (2,3)
            aligned=[]
            extracted=[]
            for (rownum,_),row in zip(numbered,values):
                if rownum>=4 and isinstance(row[qi],str) and isinstance(row[ai],str) and row[qi] and row[ai]:
                    extracted.append((row[qi],row[ai])); aligned.append(rownum)
            canonical=Counter((r['question'],r['answer']) for r in rows)
            actual=Counter(extracted)
            excel.append(dict(file=filename,sheet=sheet_name,rows=max(n for n,_ in numbered),columns=width,headers=headers,pair_comparisons=hits,selected_columns=[qi+1,ai+1],selected_pair_count=len(extracted),exact_sequence_match=extracted==[(r['question'],r['answer']) for r in rows],missing_pairs=[dict(question=q,answer=a,count=n) for (q,a),n in (canonical-actual).items()],extra_or_different_pairs=[dict(question=q,answer=a,count=n) for (q,a),n in (actual-canonical).items()]))
    validation=json.loads((ROOT/FILES[1]).read_text(encoding='utf-8-sig'))
    report=dict(records=len(rows),unique_ids=len({r['id'] for r in rows}),hashes=hashes,validation_json_hash_matches=validation.get('json_sha256')==hashes[FILES[0]],excel=excel)
    write_json(ROOT/'reports/integrity.json',report)
    require(hashes == {f: digest(ROOT / f) for f in FILES}, 'Integrity check failed in scripts/manage.py')
    print('660 records; nguồn không đổi. Xem reports/integrity.json')

def init_mysql():
    from skincare.schema import migrate
    migrate()


def init_neo4j():
    from skincare.graph_store import load
    result=load()
    print('Verified graph count:',result['count'],'test overlap:',len(result['test_overlap']))


def evaluate(frozen_path=None,output_dir=None):
    import numpy as np
    from skincare.search import Search
    _,test=partitions(); results=[]
    from skincare.search import MODEL
    from skincare.search import policy_hashes
    from skincare.integrity import validate_release
    frozen=validate_release(policy_hashes(),frozen_path)
    require(frozen['model_sha256'] == digest(MODEL), 'Integrity check failed in scripts/manage.py')
    require(frozen['manifest_sha256'] == digest(ROOT / 'artifacts/split.json'), 'Integrity check failed in scripts/manage.py')
    require(frozen['policy_hashes'] == policy_hashes(), 'Chính sách/pipeline đã đổi; cần cố định lại trước đánh giá')
    require(frozen['data_hashes'] == {f: digest(ROOT / f) for f in FILES}, 'Dữ liệu đóng băng không khớp')
    require(all((digest(ROOT / f) == sha for f, sha in frozen.get('execution_hashes', {}).items())), 'Execution code differs from freeze')
    target=Path(output_dir or ROOT/'reports'/('evaluation_'+time.strftime('%Y%m%d_%H%M%S')))
    if target.exists():raise FileExistsError(str(target))
    before={f:digest(ROOT/f) for f in FILES}
    engine=Search()
    try:
        require(engine.model['params'] == frozen['params'], 'Runtime parameters differ from freeze')
        require(engine.config_version == frozen.get('runtime_version', engine.config_version), 'Runtime version differs from freeze')
        for r in test:
            start=time.perf_counter(); out=engine.ask(r['question'],persist=False)
            results.append(dict(test_id=r['id'],question=r['question'],reference_answer=r['answer'],retrieved_id=out['source_id'],candidate_id=out.get('candidate_id'),actual_answer=out['answer'],accepted=out['accepted'],status=out['status'],reason=out.get('reason','template'),score=out['score'],margin=out.get('margin',0),exact_answer_match=out['accepted'] and out['answer']==r['answer'],latency_ms=(time.perf_counter()-start)*1000,manual_relevance='',manual_notes=''))
    finally: engine.close()
    validate_release(policy_hashes(),frozen_path)
    target.mkdir(parents=True,exist_ok=False)
    path=target/'evaluation.csv'
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(results[0])); writer.writeheader(); writer.writerows(results)
    accepted=sum(r['accepted'] for r in results)
    summary=dict(total=140,answered=accepted,rejected=140-accepted,exact_answer_match_count=sum(r['exact_answer_match'] for r in results),exact_answer_match_rate=sum(r['exact_answer_match'] for r in results)/140,limitations='Exact string equality is not semantic accuracy. Held-out answers may not exist in the 520-record knowledge base. No Recall@k, MRR or source-ID accuracy is computed. Manual relevance columns require human review.')
    summary['frozen_config']=frozen
    summary['runtime_config']=dict(version=engine.config_version,params=engine.model['params'],policy_hashes=policy_hashes())
    summary['independent_test']=False
    summary['protocol']='Repeated measurement on the previously evaluated 140-record holdout. New scope rules follow user requirements and separate fixtures, not holdout content. No tuning on these 140 records; this is not a new independent test set.'
    from collections import Counter
    summary['by_status']=dict(Counter(r['status'] for r in results))
    summary['by_reason']=dict(Counter(r['reason'] for r in results))
    require(before == {f: digest(ROOT / f) for f in FILES}, 'Integrity check failed in scripts/manage.py')
    for name in ('score','latency_ms'):
        vals=[r[name] for r in results]; summary[name]={k:float(v) for k,v in zip(['min','p25','median','p75','p95','max'],np.percentile(vals,[0,25,50,75,95,100]))}
    summary['semantic_accuracy']=None
    summary['historical_holdout_exposure']='These 140 questions have been inspected during earlier development; this is not an independent test.'
    write_json(target/'evaluation_summary.json',summary)
    print(json.dumps(summary,ensure_ascii=False,indent=2))

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('command',choices=['integrity','split','build','init-mysql','init-neo4j','evaluate']); args=parser.parse_args()
    if args.command=='integrity': integrity()
    elif args.command=='split':
        result=split(); partitions(); print('520/140; seed:',result['seed'],'duplicate groups:',len(result['duplicate_groups']))
    elif args.command=='build':
        from skincare.search import build
        build(); print('Built exclusively from 520 records')
    elif args.command=='init-mysql': init_mysql(); print('MySQL schema initialized')
    elif args.command=='init-neo4j': init_neo4j(); print('Neo4j: 520 record IDs loaded')
    else: evaluate()

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        from skincare.db import safe_error
        print('THẤT BẠI: '+safe_error(exc),file=sys.stderr)
        sys.exit(1)
