"""Offline failure tests plus live DB integration in a rolled-back transaction."""
import json
import sys
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare import db
from skincare.data import ROOT,FILES,MANIFEST,digest,partitions,search_normalize
import tempfile
temp_root=ROOT/'.test_tmp'
temp_root.mkdir(exist_ok=True)
tempfile.tempdir=str(temp_root)
from skincare.search import Search,fit_model,FALLBACK
from skincare import responses
from langchain_core.runnables import RunnableLambda
from sklearn.metrics.pairwise import cosine_similarity

class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train,cls.test=partitions()
        cls.before={f:digest(ROOT/f) for f in FILES}

    def test_integrity(self):
        baseline=json.loads((ROOT/'reports/session_baseline.json').read_text())
        self.assertEqual(digest(MANIFEST),baseline['manifest'])
        # User may update .env to fix authentication; application never rewrites it.
        self.assertEqual(self.before,baseline['sources'])

    def test_ambiguous_and_empty(self):
        rows=[dict(id='a',question='kiểm tra mơ hồ',answer='A'),dict(id='b',question='kiểm tra mơ hồ',answer='B')]
        e=object.__new__(Search); e.model=fit_model(rows)
        state=e.prepare(dict(question=rows[0]['question']))
        state.update(cosines=cosine_similarity(e.model['vectorizer'].transform([state['normalized']]),e.model['matrix'])[0],graph={})
        pipeline=RunnableLambda(e.rank)|RunnableLambda(e.respond)
        result=pipeline.invoke(state)['result']
        self.assertFalse(result['accepted']); self.assertEqual(result['reason'],'ambiguous')
        # These synthetic values are test fixtures only, never added to the real artifact.
        empty=e.respond(e.prepare(dict(question='   ')))['result']
        self.assertEqual(empty['answer'],FALLBACK); self.assertFalse(empty['accepted'])

    def test_neo4j_failure_is_not_success(self):
        with patch('skincare.db.graph',side_effect=ConnectionError('simulated')):
            with self.assertRaises(ConnectionError): Search()

    def test_missing_configuration(self):
        with patch.dict('os.environ',{},clear=True):
            with self.assertRaisesRegex(RuntimeError,'NEO4J_USERNAME'): db.graph()

    def test_secret_safe_error(self):
        self.assertNotIn('SECRET',db.safe_error(ConnectionError('SECRET')))

    def test_streamlit_login_failure_ui(self):
        from streamlit.testing.v1 import AppTest
        app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
        self.assertFalse(app.exception)
        from scripts.test_ui_flows import button,field
        button(app,'header_login').click().run()
        with patch('skincare.db.login',side_effect=ConnectionError('simulated-secret')):
            field(app,'login_identity').set_value('test_user'); field(app,'login_password').set_value('a-test-password')
            button(app,'submit_login').click().run()
        self.assertFalse(app.exception); self.assertTrue(app.error)
        self.assertNotIn('simulated-secret',str(app.error))

class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine=Search(); cls.train,_=partitions()
    @classmethod
    def tearDownClass(cls): cls.engine.close()

    def test_verbatim_and_unaccented(self):
        # Test every training question. Ambiguous duplicate answers may be refused.
        accepted=0; refusals=0
        results=[]
        for row in self.train:
            for mode,q in [('original',row['question']),('unaccented',search_normalize(row['question']))]:
                out=self.engine.ask(q,persist=False)
                if out['accepted']:
                    source=next(r for r in self.train if r['id']==out['source_id'])
                    self.assertEqual(out['answer'],source['answer']); accepted+=1
                    self.assertEqual(search_normalize(source['question']),search_normalize(row['question']))
                else:
                    refusals+=1
                    self.assertIn(out['status'],('refused','clarification'))
                results.append(dict(id=row['id'],mode=mode,accepted=out['accepted'],source_id=out['source_id'],reason=out.get('reason'),score=out['score']))
        (ROOT/'reports/train_regression.json').write_text(json.dumps(dict(accepted=accepted,not_answered=refusals,results=results),ensure_ascii=False,indent=2),encoding='utf-8')
        self.assertGreater(accepted,0)

    def test_outside_and_empty(self):
        for q in ('','   ','zzzxxyyqqq'):
            out=self.engine.ask(q,persist=False)
            self.assertFalse(out['accepted']); self.assertEqual(out['answer'],FALLBACK)
        out=self.engine.ask('Cách sửa động cơ tên lửa trên sao Hỏa',persist=False)
        self.assertFalse(out['accepted']); self.assertEqual(out['answer'],responses.OUT_OF_SCOPE)

    def test_graph_query_failure_during_search(self):
        with patch.object(self.engine,'driver') as d:
            d.session.side_effect=ConnectionError('simulated')
            with self.assertRaises(ConnectionError): self.engine.ask(self.train[0]['question'],persist=False)

    def test_mysql_failure_propagates(self):
        with patch('skincare.db.save',side_effect=ConnectionError('simulated')):
            with self.assertRaises(ConnectionError): self.engine.ask(self.train[0]['question'],user_id=1)

    def test_auth_history_and_streamlit(self):
        # All SQL hits a real MySQL transaction, but commits from application
        # functions are suppressed and rolled back after the test.
        try:
            probe=db.mysql(); connection=probe.__enter__()
        except Exception as exc:
            self.skipTest('MySQL integration blocked: '+db.safe_error(exc))
        try:
            class Transaction:
                def cursor(self,*a,**kw): return connection.cursor(*a,**kw)
                def commit(self): pass
            @contextmanager
            def isolated(): yield Transaction()
            connection.start_transaction()
            try:
                with patch('skincare.db.mysql',isolated):
                    token=uuid.uuid4().hex[:12]; a='test_a_'+token; b='test_b_'+token
                    password='test-password-'+uuid.uuid4().hex
                    db.register(a,password); db.register(b,password)
                    aid=db.login(a,password); bid=db.login(b,password)
                    self.assertIsNotNone(aid); self.assertIsNotNone(bid); self.assertNotEqual(aid,bid)
                    self.assertIsNone(db.login(a,'wrong-password'))
                    self.assertIsNone(db.login("' OR 1=1 --",password))
                    with connection.cursor() as cur:
                        cur.execute('SELECT password_hash FROM skincare660_users WHERE id=%s',(aid,)); self.assertNotEqual(cur.fetchone()[0],password)
                    out=self.engine.ask(self.train[0]['question'],user_id=aid)
                    self.assertTrue(out['accepted'])
                    self.assertEqual(len(db.history(aid)),1); self.assertEqual(db.history(bid),[])
                    db.save(bid,'câu hỏi riêng B',dict(answer=FALLBACK,source_id=None,score=0))
                    self.assertEqual(len(db.history(aid)),1); self.assertEqual(db.history(bid)[0]['question'],'câu hỏi riêng B')
                    from streamlit.testing.v1 import AppTest
                    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
                    self.assertFalse(app.exception)
                    from scripts.test_ui_flows import button,field
                    button(app,'header_register').click().run()
                    values={'register_name':'Kiểm thử','register_username':'test_ui_'+token,'register_email':token+'@example.test','register_password':password,'register_confirm':password}
                    for key,value in values.items(): field(app,key).set_value(value)
                    button(app,'submit_register').click().run(); self.assertFalse(app.exception)
                    self.assertIsNotNone(db.login('test_ui_'+token,password))
                    self.assertEqual(app.session_state['ui_page'],'register_success')
                    button(app,'registration_continue').click().run()
                    field(app,'login_identity').set_value(a); field(app,'login_password').set_value(password)
                    button(app,'submit_login').click().run(); self.assertFalse(app.exception)
                    self.assertEqual(app.session_state['user_id'],aid)
                    app.chat_input[0].set_value(self.train[0]['question']).run()
                    self.assertFalse(app.exception); self.assertEqual(len(db.history(aid)),2)
                    self.assertFalse(any('ID nguồn:' in c.value for c in app.caption))
                    button(app,'logout').click().run(); self.assertFalse(app.exception)
                    self.assertNotIn('user_id',app.session_state)
            finally: connection.rollback()
        finally: probe.__exit__(None,None,None)

if __name__=='__main__':
    suite=unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(Offline))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(Live))
    runner=unittest.TextTestRunner(verbosity=2)
    result=runner.run(suite)
    baseline=json.loads((ROOT/'reports/session_baseline.json').read_text())
    assert baseline['sources']=={f:digest(ROOT/f) for f in FILES}
    assert baseline['manifest']==digest(MANIFEST)
    (ROOT/'reports/system_tests.json').write_text(json.dumps(dict(tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=[dict(test=str(t),reason=reason) for t,reason in result.skipped],success=result.wasSuccessful(),source_hashes_unchanged=True,manifest_unchanged=True),ensure_ascii=False,indent=2),encoding='utf-8')
    sys.exit(0 if result.wasSuccessful() else 1)
