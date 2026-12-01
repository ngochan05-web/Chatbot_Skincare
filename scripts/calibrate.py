"""Four grouped folds within train520, using the complete serving pipeline."""
import csv,json,random,sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.integrity import require
from skincare.data import ROOT,partitions,normalize,digest,MANIFEST

def main(candidates=None,output_prefix='internal_validation',equivalent_forms=True):
    from skincare.search import Search,PARAMS,policy_hashes
    from skincare import question_forms,grounded
    train,_=partitions();groups=defaultdict(list)
    for row in train:
        key=question_forms.signature(row['question']) or ('literal',normalize(row['question']))
        groups[key].append(row)
    shuffled=list(groups.values());random.Random(20261107).shuffle(shuffled)
    folds=[[] for _ in range(4)]
    for group in shuffled:min(folds,key=len).extend(group)
    candidates=candidates or [dict(PARAMS)]
    prefix=ROOT/'reports'/output_prefix;prefix.parent.mkdir(parents=True,exist_ok=True)
    records=[];manifests=[];policies=policy_hashes()
    for fold,validation in enumerate(folds):
        held={r['id'] for r in validation};fitting=[r for r in train if r['id'] not in held];fit_ids={r['id'] for r in fitting}
        require(not fit_ids & held, 'Integrity check failed in scripts/calibrate.py')
        manifests.append(dict(fold=fold,fit_ids=sorted(fit_ids),validation_ids=sorted(held),fit_count=len(fitting),validation_count=len(validation)))
        engine=Search(rows=fitting,equivalent_forms=equivalent_forms)
        try:
            require(set(engine.allowed_graph_ids) == fit_ids, 'Integrity check failed in scripts/calibrate.py')
            require(not {x['row']['id'] for x in engine.passage_rows} & held, 'Integrity check failed in scripts/calibrate.py')
            require(set(engine.excel_language['rows']) == fit_ids, 'Integrity check failed in scripts/calibrate.py')
            require(all((set(item['source_ids']) <= fit_ids for item in engine.model['product_mentions'].values())), 'Integrity check failed in scripts/calibrate.py')
            from skincare.graph_store import expected_edges
            require({sid for sid, _ in expected_edges(fitting)} <= fit_ids, 'Integrity check failed in scripts/calibrate.py')
            for configuration,params in enumerate(candidates):
                engine.model['params']=dict(params)
                for row in validation:
                    result=engine.ask(row['question'],persist=False,history=[])
                    require(set(result.get('source_ids', [])) <= fit_ids, 'Integrity check failed in scripts/calibrate.py')
                    require(grounded.verify_claims(result, fitting), 'Integrity check failed in scripts/calibrate.py')
                    records.append(dict(fold=fold,configuration=configuration,validation_id=row['id'],question=row['question'],reference_answer=row['answer'],actual_answer=result['answer'],source_ids=json.dumps(result.get('source_ids',[]),ensure_ascii=False),score=result['score'],accepted=result['accepted'],status=result['status'],reason=result['reason'],grade='Cần duyệt thủ công',manual_notes=''))
        finally:engine.close()
        print('PASS internal fold '+str(fold+1)+'/4; held-out '+str(len(validation)),flush=True)
    require(len(records) == 520 * len(candidates) and policies == policy_hashes(), 'Integrity check failed in scripts/calibrate.py')
    with prefix.with_suffix('.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    summary=dict(seed=20261107,folds=manifests,manifest_sha256=digest(MANIFEST),policy_hashes=policies,candidates=candidates,equivalent_forms=equivalent_forms,
        coverage=[dict(configuration=i,answered=sum(r['status']=='answered' for r in records if r['configuration']==i),total=520) for i in range(len(candidates))],
        source_isolation_verified=True,full_serving_pipeline=True,semantic_accuracy=None,selection='No threshold optimization from unlabeled coverage; human content review required.',independent_test=False)
    prefix.with_suffix('.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    return summary

if __name__=='__main__':main()
