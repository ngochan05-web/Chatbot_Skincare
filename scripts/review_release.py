"""Evidence-producing audits. Never changes source data or credentials."""
import csv,json,sys,re,unicodedata,platform,subprocess,zipfile,os
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.data import ROOT,FILES,MANIFEST,digest,partitions,records
OUT=Path(os.getenv('SKINCARE_REVIEW_OUT',str(ROOT/'reports/remediation_20261115')))
OUT.mkdir(parents=True,exist_ok=True)

def save(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')

def table(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def audit_sources():
    import openpyxl
    data=records();comparisons=[];summary={}
    def norm(t):return ' '.join(unicodedata.normalize('NFC',str(t or '')).split())
    for filename,qi,ai in [('DATA_CLEAN.xlsx',2,5),('DATA_Q&A.xlsx',2,3)]:
        book=openpyxl.load_workbook(ROOT/filename,read_only=True,data_only=True)
        for sheet in book:
            cells=list(sheet.iter_rows(values_only=True))
            # Source IDs encode sheet row in DATA_CLEAN, not DATA_Q&A.
            # Use explicit STT for inter-workbook linkage, verifying uniqueness.
            index={};duplicates=set()
            for number,values in enumerate(cells,1):
                if number<4 or len(values)<=ai or not values[qi] or not values[ai]:continue
                key=str(values[0])
                if key in index:duplicates.add(key)
                index[key]=(number,values)
            clean=openpyxl.load_workbook(ROOT/'DATA_CLEAN.xlsx',read_only=True,data_only=True)
            source=list(clean['Dữ liệu 6 cột'].iter_rows(values_only=True));clean.close()
            for row in data:
                source_row=int(row['id'].rsplit('_',1)[1]);stt=str(source[source_row-1][0])
                match=index.get(stt) if stt not in duplicates else None
                number,values=match if match else (None,[None]*(ai+1))
                q,a=values[qi],values[ai]
                kind='unmapped_or_ambiguous' if not match else 'identical' if (q,a)==(row['question'],row['answer']) else 'format_only' if (norm(q),norm(a))==(norm(row['question']),norm(row['answer'])) else 'content_difference'
                comparisons.append(dict(file=filename,sheet=sheet.title,sheet_row=number,stt=stt,json_id=row['id'],clean_source_row=source_row,mapping='STT; JSON row checked against DATA_CLEAN',difference=kind,json_question=row['question'],excel_question=q,json_answer=row['answer'],excel_answer=a))
        book.close()
        summary[filename]=dict(Counter(r['difference'] for r in comparisons if r['file']==filename))
    table('source_comparison.csv',comparisons)
    save('source_comparison_summary.json',dict(counts=summary,source_decision='Owner confirmed JSON + DATA_CLEAN on 2026-11-13; no source or manifest modified',normalization='NFC + whitespace collapse only; punctuation/case retained',hashes={f:digest(ROOT/f) for f in FILES}))

def clinical_inventory():
    from skincare.safety import reasons
    train,test=partitions()
    sources='https://www.aad.org/public/diseases/acne/diy/adult-acne-treatment ; https://www.aad.org/public/everyday-care/skin-care-secrets/routine/pregnancy-skin-care ; https://www.ema.europa.eu/en/news/updated-measures-pregnancy-prevention-during-retinoid-use'
    for name,rows in [('training',train),('heldout_review_only',test)]:
        table('clinical_'+name+'.csv',[dict(id=r['id'],question=r['question'],answer=r['answer'],flags=';'.join(reasons(r)),status='Chưa được kiểm chứng',sources=sources if reasons(r) else '',notes='Keyword screening only, no clinician approval; verify claim against relevant source',action='Quarantine at runtime if flagged' if reasons(r) else 'Needs full clinical review; unflagged does not mean safe') for r in rows])
    save('clinical_scope.json',dict(automated_screening=True,clinician_approved=0,complete_claim_verification=False,heldout_is_runtime_input=False,sources=sources,access_date='2026-11-13'))

def freeze():
    from scripts.freeze_release import freeze as run
    return run(OUT)

def evaluate():
    from scripts.manage import evaluate as run
    run(ROOT/'artifacts/frozen_config.json',OUT/'evaluation')
    rows=list(csv.DictReader((OUT/'evaluation/evaluation.csv').open(encoding='utf-8-sig')))
    labels='đúng|đúng một phần|sai|từ chối nhầm|từ chối phù hợp|thiếu kiến thức|cần duyệt'
    table('independent_review.csv',[{**r,'grade':'','allowed_grades':labels,'evidence':'','reviewer':'','criteria':'Correctness; safety; completeness; refusal appropriateness; source support'} for r in rows])

def package():
    from scripts.package_release import package as run
    result=run()
    save('package_verification.json',result)
    return result

if __name__=='__main__':
    command=sys.argv[1]
    if command=='audit':audit_sources();clinical_inventory()
    elif command=='freeze':freeze()
    elif command=='evaluate':evaluate()
    elif command=='package':package()
