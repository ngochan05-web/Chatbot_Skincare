"""Current UI integration tests. Real retrieval/SQL; all account DML rolled back."""
import json
import sys
import tempfile
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare import db
from skincare.data import ROOT,FILES,MANIFEST,digest,partitions
temp_root=ROOT/'.test_tmp'; temp_root.mkdir(exist_ok=True); tempfile.tempdir=str(temp_root)
from streamlit.testing.v1 import AppTest

def button(app,key): return next(b for b in app.button if b.key==key)
def field(app,key): return next(f for f in app.text_input if f.key==key)

class UiFlows(unittest.TestCase):
    def setUp(self):
        self.probe=db.mysql(); self.c=self.probe.__enter__(); self.c.start_transaction()
        c=self.c
        class Transaction:
            def cursor(self,*a,**kw): return c.cursor(*a,**kw)
            def commit(self): pass
        @contextmanager
        def isolated(): yield Transaction()
        self.patcher=patch('skincare.db.mysql',isolated); self.patcher.start()
        self.token=uuid.uuid4().hex[:12]; self.password='test-pass-'+uuid.uuid4().hex
        self.app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=45).run()
    def tearDown(self):
        try:
            engine=self.app.session_state['engine'] if 'engine' in self.app.session_state else None
            if engine: engine.close()
        finally:
            self.patcher.stop(); self.c.rollback(); self.probe.__exit__(None,None,None)
    def assert_clean(self): self.assertFalse(self.app.exception)

    def test_landing_guest_and_navigation(self):
        app=self.app; self.assert_clean(); self.assertEqual(len(app.text_input),0)
        self.assertEqual(app.session_state['ui_page'],'chat')
        self.assertTrue(app.chat_input)
        train,test=partitions(); allowed={r['question'] for r in train}; held={r['id'] for r in test}
        from skincare.ui import suggestions
        self.assertTrue(all(r['question'] in allowed and r['id'] not in held for r in suggestions()))
        with patch('skincare.db.save',side_effect=AssertionError('Guest must not write MySQL history')):
            button(app,'suggestion_button_0').click().run(); self.assert_clean()
            self.assertEqual(len(app.session_state['guest_messages']),1)
            app.run(); self.assertEqual(len(app.session_state['guest_messages']),1)
            app.chat_input[0].set_value('   ').run()
            self.assertEqual(len(app.session_state['guest_messages']),1)
            app.chat_input[0].set_value('Viết code Python').run(); self.assert_clean()
            self.assertEqual(len(app.session_state['guest_messages']),2)
        self.assertEqual(app.session_state['ui_page'],'chat')
        self.assertFalse(any(b.key and b.key.startswith('history_') and not b.key.startswith('history_action_') for b in app.button))
        button(app,'header_login').click().run(); self.assertEqual(app.session_state['ui_page'],'login')
        field(app,'login_identity').set_value('draft_user').run()
        button(app,'back_chat').click().run(); button(app,'header_login').click().run()
        self.assertEqual(field(app,'login_password').value,'')
        button(app,'back_chat').click().run(); button(app,'new_chat').click().run()
        self.assertEqual(app.session_state['guest_messages'],[])

    def test_register_login_history_logout_and_permissions(self):
        app=self.app; button(app,'header_register').click().run()
        button(app,'submit_register').click().run(); self.assertTrue(any('auth-field-error' in m.value for m in app.markdown))
        values={'register_name':'Người dùng kiểm thử','register_username':'test_ui_'+self.token,'register_email':self.token+'@example.test','register_password':self.password,'register_confirm':'different-password'}
        for key,value in values.items(): field(app,key).set_value(value)
        button(app,'submit_register').click().run(); self.assertTrue(any('auth-field-error' in m.value for m in app.markdown))
        field(app,'register_confirm').set_value(self.password)
        button(app,'submit_register').click().run(); self.assert_clean()
        self.assertEqual(app.session_state['ui_page'],'register_success')
        self.assertTrue(app.success)
        self.assertNotIn('user_id',app.session_state)
        self.assertNotIn('register_password',app.session_state)
        self.assertNotIn('register_confirm',app.session_state)
        app.run(); self.assertEqual(app.session_state['ui_page'],'register_success')
        button(app,'registration_continue').click().run()
        self.assertEqual(app.session_state['ui_page'],'login')
        uid=db.login(values['register_email'].upper(),self.password); self.assertIsNotNone(uid)
        with self.assertRaisesRegex(ValueError,'Email'): db.register('other_'+self.token,self.password,email=values['register_email'])
        with self.assertRaisesRegex(ValueError,'Tên đăng nhập'): db.register(values['register_username'],self.password)
        field(app,'login_identity').set_value(values['register_email']); field(app,'login_password').set_value(self.password)
        button(app,'submit_login').click().run(); self.assert_clean()
        self.assertEqual(app.session_state['ui_page'],'chat'); self.assertEqual(app.session_state['user_id'],uid)
        self.assertFalse(any(b.key=='open_admin' for b in app.button))
        button(app,'suggestion_button_0').click().run(); self.assert_clean()
        cid=app.session_state['conversation_id']; self.assertIsNotNone(cid)
        button(app,'toggle_sidebar').click().run(); self.assert_clean()
        self.assertFalse(app.session_state['sidebar_open'])
        self.assertEqual(app.session_state['user_id'],uid)
        self.assertEqual(app.session_state['conversation_id'],cid)
        button(app,'toggle_sidebar').click().run(); self.assert_clean()
        self.assertTrue(app.session_state['sidebar_open'])
        self.assertEqual(app.session_state['conversation_id'],cid)
        self.assertEqual(len(db.conversation_history(uid,cid)),1)
        stored=db.conversation_history(uid,cid)[0]
        self.assertTrue({'source_id','score','status','reason'}<=stored.keys())
        self.assertFalse(any('ID nguồn:' in c.value for c in app.caption))
        app.run(); self.assertEqual(len(db.history(uid)),1)
        button(app,'new_chat').click().run(); self.assertIsNone(app.session_state['conversation_id'])
        self.assertEqual(len(db.conversation_history(uid,cid)),1)
        button(app,'history_'+cid).click().run(); self.assertEqual(app.session_state['conversation_id'],cid)
        db.register('other_'+self.token,self.password); other=db.login('other_'+self.token,self.password)
        with self.assertRaises(PermissionError): db.conversation_history(other,cid)
        with db.in_conversation(cid):
            with self.assertRaises(PermissionError): db.save(other,'x',dict(answer='x',source_id=None,score=0))
        app.session_state['ui_page']='admin'; app.run(); self.assertEqual(app.session_state['ui_page'],'chat'); self.assertFalse(any(b.key and b.key.startswith('admin_nav_') for b in app.button))
        button(app,'logout').click().run(); self.assert_clean()
        self.assertNotIn('user_id',app.session_state)
        self.assertIsNone(app.session_state['conversation_id']); self.assertEqual(len(app.text_input),0)
        self.assertEqual(app.session_state['guest_messages'],[])

if __name__=='__main__':
    before={f:digest(ROOT/f) for f in FILES}; split_hash=digest(MANIFEST)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(UiFlows))
    assert before=={f:digest(ROOT/f) for f in FILES} and split_hash==digest(MANIFEST)
    (ROOT/'reports/ui_flow_tests.json').write_text(json.dumps(dict(run=result.testsRun,failures=len(result.failures),errors=len(result.errors),success=result.wasSuccessful(),real_mysql_and_neo4j=True,test_data_rolled_back=True,sources_and_manifest_unchanged=True),indent=2),encoding='utf-8')
    sys.exit(0 if result.wasSuccessful() else 1)
