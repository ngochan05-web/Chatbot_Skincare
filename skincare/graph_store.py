"""Project-isolated graph. No deletion of pre-existing or other-project data."""
from .integrity import require
from .data import partitions, digest, SOURCE, ROOT
from .rules import entities
from . import db

PROJECT='chatbot_skincare_660_v1'
QA='ChatbotSkincare660QA'
ENTITY='ChatbotSkincare660Entity'

def expected_edges(rows):
    return {(str(r['id']),k+':'+v) for r in rows for k,v in entities(r['question']+' '+r['answer'])}

def edge_diff(expected,actual):
    return dict(correct=sorted(expected & actual),missing=sorted(expected-actual),extra=sorted(actual-expected))

def verify(driver):
    train,test=partitions()
    with driver.session(database=db.required('NEO4J_DATABASE')) as s:
        ids=s.run('MATCH (q:ChatbotSkincare660QA {project:$project}) RETURN q.id AS id',project=PROJECT).value()
        counts=s.run('MATCH (q:ChatbotSkincare660QA {project:$project}) OPTIONAL MATCH (q)-[r:MENTIONS]->(e:ChatbotSkincare660Entity {project:$project}) RETURN count(DISTINCT q) AS qa_count,count(r) AS mention_count,count(DISTINCT e) AS entity_count',project=PROJECT).single().data()
        edges=s.run('MATCH (q:ChatbotSkincare660QA {project:$project})-[:MENTIONS]->(e:ChatbotSkincare660Entity {project:$project}) RETURN q.id AS id,e.key AS key',project=PROJECT).data()
        foreign=s.run('MATCH (q:ChatbotSkincare660QA {project:$project})-[r:MENTIONS]->(e) WHERE NOT e:ChatbotSkincare660Entity OR e.project IS NULL OR e.project <> $project RETURN q.id AS id,e.key AS key,e.project AS endpoint_project,labels(e) AS labels',project=PROJECT).data()
    comparison=edge_diff(expected_edges(train),{(r['id'],r['key']) for r in edges})
    require(not comparison['missing'] and (not comparison['extra']), 'Graph MENTIONS stale: ' + str({k: len(v) for k, v in comparison.items()}))
    require(len(edges) == len(comparison['correct']), 'Duplicate MENTIONS')
    expected={str(r['id']) for r in train}; heldout={str(r['id']) for r in test}
    require(len(ids) == 520 and set(ids) == expected, 'Graph IDs không khớp train')
    require(not set(ids) & heldout, 'Test IDs xuất hiện trong graph')
    return dict(count=len(ids),ids=sorted(ids),test_overlap=[],source_sha256=digest(SOURCE),edges=comparison,out_of_scope_mentions=foreign,out_of_scope_policy='Read-only warning; never delete foreign endpoints automatically',**counts)

def load(dry_run=False):
    train,_=partitions()
    payload=[dict(id=str(r['id']),entities=[dict(key=k+':'+v,kind=k,term=v) for k,v in entities(r['question']+' '+r['answer'])]) for r in train]
    with db.graph() as driver,driver.session(database=db.required('NEO4J_DATABASE')) as s:
        require(s.run('RETURN 1 AS ok').single()['ok'] == 1, 'Integrity check failed in skincare/graph_store.py')
        # Refuse stale IDs rather than deleting anything implicitly.
        old=s.run('MATCH (q:ChatbotSkincare660QA {project:$project}) RETURN q.id AS id',project=PROJECT).value()
        require(set(old) <= {r['id'] for r in payload}, 'Graph có ID cũ ngoài manifest; cần kiểm tra thủ công')
        actual=s.run('MATCH (q:ChatbotSkincare660QA {project:$project})-[:MENTIONS]->(e:ChatbotSkincare660Entity {project:$project}) RETURN q.id AS id,e.key AS key',project=PROJECT).data()
        diff=edge_diff(expected_edges(train),{(r['id'],r['key']) for r in actual})
        if dry_run:return dict(dry_run=True,**diff)
        s.run('CREATE CONSTRAINT chatbot_skincare660_qa IF NOT EXISTS FOR (q:ChatbotSkincare660QA) REQUIRE (q.project,q.id) IS UNIQUE').consume()
        s.run('CREATE CONSTRAINT chatbot_skincare660_entity IF NOT EXISTS FOR (e:ChatbotSkincare660Entity) REQUIRE (e.project,e.key) IS UNIQUE').consume()
        def write(tx):
            # Only project-labelled endpoints, expected QA IDs, and MENTIONS.
            # No nodes, foreign projects or other relation types are deleted.
            tx.run('UNWIND $rows AS row MATCH (q:ChatbotSkincare660QA {project:$project,id:row.id})-[r:MENTIONS]->(e:ChatbotSkincare660Entity {project:$project}) WHERE NOT e.key IN [item IN row.entities | item.key] DELETE r',project=PROJECT,rows=payload).consume()
            tx.run('MATCH (q:ChatbotSkincare660QA {project:$project})-[r:MENTIONS]->(e:ChatbotSkincare660Entity {project:$project}) WHERE q.id IN $ids WITH q,e,collect(r) AS rels FOREACH (duplicate IN tail(rels) | DELETE duplicate)',project=PROJECT,ids=[r['id'] for r in payload]).consume()
            tx.run('UNWIND $rows AS row MERGE (q:ChatbotSkincare660QA {project:$project,id:row.id}) SET q.source_sha256=$hash WITH q,row UNWIND row.entities AS item MERGE (e:ChatbotSkincare660Entity {project:$project,key:item.key}) SET e.kind=item.kind,e.term=item.term MERGE (q)-[:MENTIONS]->(e)',rows=payload,project=PROJECT,hash=digest(SOURCE)).consume()
        s.execute_write(write)
        result=verify(driver)
    import json
    (ROOT/'reports/graph_verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result
