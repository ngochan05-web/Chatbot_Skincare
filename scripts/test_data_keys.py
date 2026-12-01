"""Reproduce and guard data-page keys; SQL fixture is rolled back."""
import sys,uuid,tempfile,traceback,json
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));tempfile.tempdir=str(ROOT/'.test_tmp')
from skincare import db
from skincare.admin_ui import PAGES
from streamlit.testing.v1 import AppTest
traces=[];original=db.safe_error

def diagnostic(exc):
 traces.append(''.join(traceback.format_exception(type(exc),exc,exc.__traceback__)))
 return original(exc)

with db.mysql() as c:
 c.start_transaction()
 class Transaction:
  def cursor(self,*a,**kw):return c.cursor(*a,**kw)
  def commit(self):pass
 @contextmanager
 def isolated():yield Transaction()
 try:
  with patch('skincare.db.mysql',isolated),patch('skincare.db.safe_error',side_effect=diagnostic):
   username='qa_keys_'+uuid.uuid4().hex[:10];password=uuid.uuid4().hex
   db.register(username,password,'Kiểm thử key',username+'@example.test');uid=db.login(username,password)
   with c.cursor() as cur:cur.execute("UPDATE skincare660_users SET role='admin' WHERE id=%s",(uid,))
   app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=45)
   app.session_state['user_id']=uid;app.session_state['ui_page']='admin';app.session_state['admin_page']=PAGES[2]
   app.run()
   if '--reproduce' in sys.argv:
    assert any('StreamlitDuplicateElementKey' in t for t in traces),traces
    (ROOT/'reports/data_keys_traceback_before.txt').write_text('\n'.join(traces),encoding='utf-8')
    print(traces[0]);sys.exit(0)
   def clean():
    assert not app.exception,str(app.exception)
    assert not app.error,str(app.error)
    keys=[e.key for e in app.button if e.key]
    assert len(keys)==len(set(keys)),keys
   clean()
   detail=app.selectbox(key='qa_detail')
   for index in [1,2,0,3,0]:
    app.selectbox(key='qa_detail').select_index(index).run();clean()
    expected=app.selectbox(key='qa_detail').value
    app.run();clean();assert app.selectbox(key='qa_detail').value==expected
    app.button(key='admin_data_source_integrity').click().run();clean()
    assert app.success
   assert not traces,traces
   (ROOT/'reports/data_keys_regression.json').write_text(json.dumps(dict(passed=True,record_changes=5,integrity_clicks=5,reruns=5,sql_rolled_back=True),indent=2),encoding='utf-8')
   print('PASS: unique keys, five record switches, repeated reruns and five real integrity checks')
 finally:c.rollback()
