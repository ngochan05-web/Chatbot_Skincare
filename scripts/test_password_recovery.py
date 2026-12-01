"""Recovery integration checks; temporary account changes are rolled back."""
import os
import sys
import tempfile
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from skincare import db, password_recovery as recovery
from streamlit.testing.v1 import AppTest

tempfile.tempdir = str(Path(__file__).resolve().parents[1] / '.test_tmp')

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.scope = db.mysql()
        self.c = self.scope.__enter__()
        self.c.start_transaction()
        connection = self.c
        class Transaction:
            def cursor(self, *args, **kwargs): return connection.cursor(*args, **kwargs)
            def commit(self): pass
            def rollback(self): connection.rollback()
        @contextmanager
        def isolated(): yield Transaction()
        self.patcher = patch('skincare.db.mysql', isolated)
        self.patcher.start()
        self.username = 'recovery_' + uuid.uuid4().hex[:12]
        self.email = self.username + '@example.test'
        self.old, self.new = 'original-password-123', 'replacement-password-456'
        db.register(self.username, self.old, email=self.email)
        self.config = patch.dict(os.environ, {'SMTP_HOST':'smtp.example.test', 'SMTP_USERNAME':'sender', 'SMTP_PASSWORD':'test', 'SMTP_FROM':'sender@example.test'})
        self.config.start()
        self.mail = patch('skincare.password_recovery.send_code')
        self.sender = self.mail.start()

    def tearDown(self):
        self.mail.stop(); self.config.stop(); self.patcher.stop()
        self.c.rollback(); self.scope.__exit__(None,None,None)

    def request(self):
        recovery.request_code(self.email)
        return self.sender.call_args.args[1]

    def test_change_requires_current_password(self):
        with self.assertRaises(ValueError): recovery.change_password(self.username, 'wrong', self.new, self.new)
        self.assertIsNotNone(db.login(self.username, self.old))
        recovery.change_password(self.email, self.old, self.new, self.new)
        self.assertIsNone(db.login(self.username, self.old))
        self.assertIsNotNone(db.login(self.username, self.new))

    def test_email_single_use_and_throttling(self):
        code = self.request()
        recovery.request_code(self.email)
        self.assertEqual(self.sender.call_count, 1)
        with self.c.cursor() as cur:
            cur.execute('SELECT code_hash FROM skincare660_password_resets WHERE user_id=%s',(db.login(self.username,self.old),))
            self.assertNotEqual(cur.fetchone()[0], code)
        recovery.reset_password(self.email, code, self.new, self.new)
        self.assertIsNotNone(db.login(self.username, self.new))
        with self.assertRaises(ValueError): recovery.reset_password(self.email, code, self.old, self.old)

    def test_attempt_limit(self):
        code = self.request()
        wrong = '000000' if code != '000000' else '111111'
        for _ in range(5):
            with self.assertRaises(ValueError): recovery.reset_password(self.email, wrong, self.new, self.new)
        with self.assertRaises(ValueError): recovery.reset_password(self.email, code, self.new, self.new)
        self.assertIsNotNone(db.login(self.username, self.old))

    def test_expiry(self):
        code = self.request()
        with self.c.cursor() as cur: cur.execute('UPDATE skincare660_password_resets SET expires_at=DATE_SUB(NOW(),INTERVAL 1 MINUTE) WHERE user_id=%s',(db.login(self.username,self.old),))
        with self.assertRaises(ValueError): recovery.reset_password(self.email, code, self.new, self.new)

    def test_change_invalidates_old_code(self):
        code = self.request()
        recovery.change_password(self.username, self.old, self.new, self.new)
        with self.assertRaises(ValueError): recovery.reset_password(self.email, code, self.old, self.old)

    def test_unknown_email(self):
        self.assertEqual(recovery.request_code('unknown@example.test'), recovery.GENERIC_SENT)
        self.sender.assert_not_called()

    def test_validation(self):
        self.request()
        for password, confirm in [('short','short'),(self.new,'mismatch')]:
            with self.assertRaises(ValueError): recovery.reset_password(self.email,'123456',password,confirm)

    def test_unconfigured_email(self):
        with patch.dict(os.environ, {'SMTP_PASSWORD':''}):
            with self.assertRaisesRegex(ValueError, 'chưa được cấu hình'):
                recovery.request_code(self.email)
        self.sender.assert_not_called()

    def test_code_is_bound_to_email(self):
        code=self.request()
        with self.assertRaises(ValueError):
            recovery.reset_password('other@example.test',code,self.new,self.new)
        self.assertIsNotNone(db.login(self.username,self.old))

    def test_delivery_failure_is_not_success(self):
        self.sender.side_effect=RuntimeError('provider private diagnostic')
        with self.assertRaisesRegex(ValueError, 'Chưa thể gửi email xác minh'):
            recovery.request_code(self.email)

    def test_ui_navigation_and_change(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=45).run()
        app.button(key='header_login').click().run()
        app.button(key='forgot_password').click().run()
        self.assertEqual(app.session_state['ui_page'],'password_recovery')
        app.text_input(key='recover_identity').set_value(self.username)
        app.text_input(key='recover_current').set_value(self.old)
        app.text_input(key='recover_new_current').set_value(self.new)
        app.text_input(key='recover_confirm_current').set_value(self.new)
        app.button(key='recover_change_submit').click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(app.session_state['ui_page'],'login')
        self.assertTrue(app.success)
        self.assertNotIn('recover_current',app.session_state)
        app.button(key='forgot_password').click().run()
        app.radio(key='recover_method').set_value('Email đã đăng ký').run()
        app.text_input(key='recover_email').set_value(self.email)
        app.button(key='recover_send').click().run()
        code=self.sender.call_args.args[1]
        app.text_input(key='recover_code').set_value(code)
        app.text_input(key='recover_new_email').set_value(self.old)
        app.text_input(key='recover_confirm_email').set_value(self.old)
        app.button(key='recover_reset').click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(app.session_state['ui_page'],'login')
        self.assertIsNotNone(db.login(self.username,self.old))

if __name__ == '__main__': unittest.main()
