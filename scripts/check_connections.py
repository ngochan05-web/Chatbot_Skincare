import sys
import json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare import db
from skincare.data import ROOT

def check():
    results={}
    for name in ('neo4j','mysql'):
        try:
            if name=='neo4j':
                with db.graph() as driver,driver.session(database=db.required('NEO4J_DATABASE')) as s:
                    assert s.run('RETURN 1 AS ok').single()['ok']==1
            else:
                with db.mysql() as c,c.cursor() as cur:
                    cur.execute('SELECT 1'); assert cur.fetchone()[0]==1
            results[name]=dict(ok=True,detail='Connectivity and query verified in configured database')
        except Exception as exc: results[name]=dict(ok=False,error_type=type(exc).__name__,detail=db.safe_error(exc))
    (ROOT/'reports/connections.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(results,ensure_ascii=False,indent=2))
    return results

if __name__=='__main__':
    sys.exit(0 if all(r['ok'] for r in check().values()) else 1)
