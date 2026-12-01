"""Live MySQL authorization and Streamlit admin tests; all DML rolled back."""
import json
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare import db,admin
from skincare.data import ROOT,FILES,MANIFEST,digest,partitions
from skincare.responses import OUT_OF_SCOPE
temp_root=ROOT/'.test_tmp'; temp_root.mkdir(exist_ok=True); tempfile.tempdir=str(temp_root)

class AdminTests(unittest.TestCase):
    def setUp(self):
        self.probe=db.mysql(); self.connection=self.probe.__enter__(); self.connection.start_transaction()
        connection=self.connection
        class Transaction:
            def cursor(self,*a,**kw): return connection.cursor(*a,**kw)
            def commit(self): pass
        @contextmanager
        def isolated(): yield Transaction()
        self.patcher=patch('skincare.db.mysql',isolated); self.patcher.start()
        self.token=uuid.uuid4().hex[:12]; self.password='test-pass-'+uuid.uuid4().hex
        self.names=['test_admin_'+self.token,'test_user_'+self.token]
        for name in self.names: db.register(name,self.password)
        self.aid=db.login(self.names[0],self.password); self.uid=db.login(self.names[1],self.password)
        with connection.cursor() as cur: cur.execute('UPDATE skincare660_users SET role=%s WHERE id=%s',('admin',self.aid))

    def tearDown(self):
        self.patcher.stop(); self.connection.rollback(); self.probe.__exit__(None,None,None)

    def test_authorization_and_history(self):
        self.assertEqual(db.profile(self.uid)['role'],'user')
        for fn in (lambda:admin.users(self.uid),lambda:admin.statistics(self.uid),lambda:admin.conversations(self.uid),lambda:admin.update_user(self.uid,self.uid,'admin',True),lambda:admin.save_setting(self.uid,'presentation',admin.DEFAULT_SETTINGS)):
            with self.assertRaises(PermissionError): fn()
        db.save(self.uid,'Viết code Python',dict(answer=OUT_OF_SCOPE,source_id=None,score=0,status='refused',reason='out_of_scope'))
        self.assertEqual(db.history(self.aid),[])
        self.assertEqual(db.history(self.uid)[0]['status'],'refused')
        self.assertEqual(db.history(self.uid)[0]['reason'],'out_of_scope')
        rows=admin.conversations(self.aid,self.uid,'refused')['rows']; self.assertEqual(len(rows),1)
        self.assertNotIn('password_hash',admin.users(self.aid)[0])
        admin.update_user(self.aid,self.uid,'admin',True); self.assertEqual(db.profile(self.uid)['role'],'admin')
        admin.update_user(self.aid,self.uid,'user',False)
        self.assertIsNone(db.login(self.names[1],self.password))
        with self.assertRaises(PermissionError): db.history(self.uid)
        with self.assertRaises(PermissionError): db.save(self.uid,'x',dict(answer='x',source_id=None,score=0))
        with self.assertRaises(ValueError): admin.update_user(self.aid,self.aid,'user',True)

    def test_real_statistics_settings_and_notes(self):
        before=admin.statistics(self.aid)
        for status,reason in [('answered','matched'),('refused','no_match'),('clarification','ambiguous')]:
            db.save(self.uid,'fixture',dict(answer='fixture only',source_id=None,score=.1,status=status,reason=reason))
        after=admin.statistics(self.aid); self.assertEqual(after['total_messages'],before['total_messages']+3)
        self.assertEqual(sum(r['count'] for r in after['by_status']),after['total_messages'])
        admin.save_setting(self.aid,'presentation',dict(chat_title='Kiểm thử quản trị',show_scores=False,history_page_size=20))
        self.assertEqual(admin.settings(self.uid)['chat_title'],'Kiểm thử quản trị')
        train,test=partitions(); admin.save_note(self.aid,train[0]['id'],'Ghi chú riêng, không phải tri thức')
        with self.assertRaises(ValueError): admin.save_note(self.aid,test[0]['id'],'Không được đưa test vào dẫn xuất train')
        self.assertTrue(any(r['source_id']==train[0]['id'] for r in admin.notes(self.aid)))
        self.assertTrue(admin.audit_log(self.aid))

    def test_local_admin_provisioning(self):
        from scripts.admin_account import main
        name='test_cli_'+self.token
        with patch('sys.argv',['admin_account.py','create']),patch('builtins.input',return_value=name),patch('getpass.getpass',return_value=self.password): main()
        uid=db.login(name,self.password)
        self.assertEqual(db.profile(uid)['role'],'admin')

    def test_visible_password_provisioning(self):
        from scripts.admin_account import main
        name='test_visible_'+self.token
        with patch('sys.argv',['admin_account.py','create','--show-password']),patch('builtins.input',side_effect=[name,self.password,self.password]),patch('getpass.getpass',side_effect=AssertionError('Visible mode must use input')):
            main()
        uid=db.login(name,self.password)
        self.assertEqual(db.profile(uid)['role'],'admin')

    def test_pipeline_history_statuses(self):
        from skincare.search import Search
        engine=Search()
        try:
            cases=[('Viết code Python','refused','out_of_scope'),('Bạn giúp mình với','clarification','unclear_scope'),('Thành phần zzzxxyyq trong mỹ phẩm là gì?','refused','no_match'),('Kê đơn trị mụn cho tôi','refused','professional_required'),('Tôi khó thở sau khi dùng kem','refused','emergency_signs')]
            for question,status,reason in cases:
                out=engine.ask(question,user_id=self.uid)
                self.assertEqual((out['status'],out['reason']),(status,reason))
                row=db.history(self.uid)[-1]
                self.assertEqual((row['status'],row['reason'],row['answer']),(status,reason,out['answer']))
            self.assertEqual(admin.conversations(self.aid,self.uid)['total'],len(cases))
        finally: engine.close()

    def test_admin_ui_all_sections(self):
        from streamlit.testing.v1 import AppTest
        from skincare.admin_ui import PAGES
        from scripts.test_ui_flows import button,field
        app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=40).run()
        button(app,'header_login').click().run()
        field(app,'login_identity').set_value(self.names[0]); field(app,'login_password').set_value(self.password)
        button(app,'submit_login').click().run(); self.assertFalse(app.exception)
        self.assertEqual(app.session_state['user_id'],self.aid)
        button(app,'open_admin').click().run()
        button(app,'admin_confirm').click().run()
        for i,page in enumerate(PAGES):
            button(app,'admin_nav_'+str(i)).click().run()
            self.assertFalse(app.exception,msg=page)
            self.assertFalse(app.error,msg=page)
        button(app,'logout').click().run();button(app,'admin_confirm').click().run();self.assertNotIn('user_id',app.session_state)

if __name__=='__main__':
    before={f:digest(ROOT/f) for f in FILES}; split_hash=digest(MANIFEST)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(AdminTests))
    assert before=={f:digest(ROOT/f) for f in FILES} and split_hash==digest(MANIFEST)
    (ROOT/'reports/admin_tests.json').write_text(json.dumps(dict(run=result.testsRun,failures=len(result.failures),errors=len(result.errors),success=result.wasSuccessful(),all_test_data_rolled_back=True,source_hashes_unchanged=True,manifest_unchanged=True),indent=2),encoding='utf-8')
    sys.exit(0 if result.wasSuccessful() else 1)
