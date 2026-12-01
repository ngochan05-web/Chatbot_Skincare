import hashlib
import hmac
import os
import secrets
import logging
from contextlib import contextmanager
from contextvars import ContextVar
import re
import uuid
import json
from dotenv import load_dotenv
from .data import ROOT

load_dotenv(ROOT / '.env', override=False)
logging.getLogger('neo4j').setLevel(logging.CRITICAL)

def required(name):
    value = os.getenv(name)
    if not value: raise RuntimeError('Thiếu biến cấu hình ' + name)
    return value

def loopback_host(host):
    if host not in ('127.0.0.1', 'localhost', '::1'):
        raise RuntimeError('Local Ollama build requires loopback database connections.')
    return '127.0.0.1' if host == 'localhost' else host

@contextmanager
def mysql():
    import pymysql
    c = pymysql.connect(host=loopback_host(required('MYSQL_HOST')), port=int(os.getenv('MYSQL_PORT','3306')), user=required('MYSQL_USER'), password=required('MYSQL_PASSWORD'), database=required('MYSQL_DATABASE'), connect_timeout=5,read_timeout=8,write_timeout=8,charset='utf8mb4',autocommit=False)
    # TIMESTAMP reads and filter bounds use the same Vietnam calendar dates.
    with c.cursor() as timezone_cursor: timezone_cursor.execute("SET time_zone = '+07:00'")
    class Connection:
        def cursor(self,dictionary=False): return c.cursor(pymysql.cursors.DictCursor if dictionary else pymysql.cursors.Cursor)
        def commit(self): c.commit()
        def rollback(self): c.rollback()
        def start_transaction(self): c.begin()
    try: yield Connection()
    finally: c.close()

def graph():
    from neo4j import GraphDatabase
    username = os.getenv('NEO4J_USERNAME') or os.getenv('NEO4J_USER')
    if not username: raise RuntimeError('Thiếu biến cấu hình NEO4J_USERNAME (hoặc NEO4J_USER)')
    required('NEO4J_DATABASE')
    from urllib.parse import urlsplit
    uri = urlsplit(required('NEO4J_URI'))
    host = loopback_host(uri.hostname)
    if uri.scheme not in ('bolt', 'neo4j') or uri.username is not None or uri.query or uri.path not in ('', '/'):
        raise RuntimeError('Use direct local Bolt for Neo4j.')
    address = '[::1]' if host == '::1' else host
    d = GraphDatabase.driver(f'bolt://{address}:{uri.port or 7687}', auth=(username, required('NEO4J_PASSWORD')), connection_timeout=5, connection_acquisition_timeout=8, max_transaction_retry_time=5)
    try: d.verify_connectivity()
    except Exception:
        d.close()
        raise
    return d

def safe_error(exc):
    """Diagnostic without echoing a driver message, URI or credentials."""
    if isinstance(exc, RuntimeError) and str(exc).startswith('Thiếu biến cấu hình '): return str(exc)
    code = getattr(exc, 'code', '') or ''
    errno = getattr(exc, 'errno', None)
    if errno is None and exc.args and isinstance(exc.args[0],int): errno=exc.args[0]
    if 'Unauthorized' in code or errno == 1045: return 'Xác thực thất bại: kiểm tra tên đăng nhập và mật khẩu trong .env.'
    if 'DatabaseNotFound' in code or errno == 1049: return 'Database cấu hình không tồn tại: kiểm tra tên database và tạo/bật database đúng project.'
    if 'Forbidden' in code or errno in (1044,1142): return 'Tài khoản chưa có quyền truy cập/thực hiện thao tác trong database.'
    if type(exc).__name__ in ('ServiceUnavailable','SessionExpired') or errno in (2003,2005): return 'Không kết nối được dịch vụ: bật database trong Neo4j Desktop/MySQL, kiểm tra cổng, URI và firewall cục bộ.'
    if isinstance(exc,ModuleNotFoundError): return 'Thiếu thư viện Python; cài requirements.txt vào đúng môi trường.'
    if isinstance(exc,FileNotFoundError): return 'Thiếu manifest hoặc chỉ mục; chạy split/build theo README.'
    if isinstance(exc,AssertionError): return 'Kiểm tra toàn vẹn/ID không đạt. Xem báo cáo và chạy kiểm tra dữ liệu trước khi nạp lại.'
    if errno == 1062: return 'Tên tài khoản đã tồn tại.'
    if isinstance(exc,PermissionError): return 'Bạn không có quyền thực hiện thao tác này hoặc tài khoản đã bị vô hiệu hóa.'
    return 'Thao tác thất bại ('+type(exc).__name__+'); kiểm tra cấu hình và các bước README. Chi tiết chứa dữ liệu kết nối đã được ẩn.'

def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + ':' + hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()

def register(username, password, full_name=None, email=None):
    if not re_username(username) or len(password)<10: raise ValueError('Tên tài khoản 3–64 ký tự chữ/số/_; mật khẩu ít nhất 10 ký tự.')
    if full_name is not None and (not full_name.strip() or len(full_name.strip())>120): raise ValueError('Họ tên cần từ 1 đến 120 ký tự.')
    if email is not None:
        email=email.strip().casefold()
        if len(email)>254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email): raise ValueError('Email không hợp lệ.')
    with mysql() as c:
        with c.cursor() as cur:
            cur.execute('SELECT id FROM skincare660_users WHERE username=%s',(username,))
            if cur.fetchone(): raise ValueError('Tên đăng nhập đã được sử dụng.')
            if email:
                cur.execute('SELECT id FROM skincare660_users WHERE email=%s',(email,))
                if cur.fetchone(): raise ValueError('Email đã được sử dụng.')
            cur.execute('INSERT INTO skincare660_users (username,password_hash,full_name,email,created_at) VALUES (%s,%s,%s,%s,CURRENT_TIMESTAMP)', (username,password_hash(password),full_name.strip() if full_name else None,email))
        c.commit()

def re_username(value):
    import re
    return re.fullmatch(r'\w{3,64}',value)

def login(username,password):
    username=username.strip()
    with mysql() as c:
        with c.cursor() as cur:
            if '@' in username: cur.execute('SELECT id,password_hash FROM skincare660_users WHERE email=%s AND is_active=TRUE',(username.casefold(),))
            else: cur.execute('SELECT id,password_hash FROM skincare660_users WHERE username=%s AND is_active=TRUE',(username,))
            row=cur.fetchone()
    if row and hmac.compare_digest(row[1],password_hash(password,row[1].split(':')[0])): return row[0]
    return None

_conversation=ContextVar('skincare_conversation',default=None)

@contextmanager
def in_conversation(conversation_id):
    token=_conversation.set(conversation_id)
    try: yield
    finally: _conversation.reset(token)

def save(user_id,question,result):
    from .login_sessions import require_browser_session
    require_browser_session(user_id)
    with mysql() as c:
        with c.cursor() as cur:
            cur.execute('SELECT id,full_name FROM skincare660_users WHERE id=%s AND is_active=TRUE FOR UPDATE',(user_id,))
            owner=cur.fetchone()
            if not owner: raise PermissionError('Inactive user')
            cid=_conversation.get()
            greeting=None
            if cid:
                cur.execute('SELECT id FROM skincare660_conversations WHERE id=%s AND user_id=%s FOR UPDATE',(cid,user_id))
                if not cur.fetchone(): raise PermissionError('Conversation does not belong to user')
                cur.execute('SELECT id FROM skincare660_messages WHERE user_id=%s AND conversation_id=%s LIMIT 1',(user_id,cid))
                if not cur.fetchone():
                    from .social import greeting as make_greeting
                    greeting=make_greeting(owner[1])
            evidence={key:result[key] for key in ('answer_mode','source_ids','source_links','source_answers','claims','requested_facets','supported_facets','missing_facets','policy_hashes','presentation','answer_before_presentation','accepted','duplicate_candidate_ids','duplicate_conditions','output_revision','context_used','context_reason','effective_query','supplement_plan','source_edits','contract_plan','direct_presentation','selection_proof','runtime_trace','selection_audit','safety_blocked_sources','reference_update','original_source_ids','local_presentation','partial_reference','storage_identity_render','subject_confirmation','reaction_anchor') if key in result}
            cur.execute('INSERT INTO skincare660_messages (user_id,question,answer,source_id,score,status,reason,conversation_id,latency_ms,config_version,greeting,evidence_json) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(user_id,question,result['answer'],str(result['source_id']) if result['source_id'] is not None else None,result['score'],result.get('status','answered' if result.get('source_id') else 'refused'),result.get('reason','unspecified'),cid,result.get('latency_ms'),result.get('config_version'),greeting,json.dumps(evidence,ensure_ascii=False) if evidence else None))
        c.commit()
        result['greeting']=greeting

def history(user_id):
    profile(user_id)
    with mysql() as c:
        with c.cursor(dictionary=True) as cur:
            cur.execute('SELECT question,answer,source_id,score,status,reason,created_at,conversation_id FROM skincare660_messages WHERE user_id=%s ORDER BY id',(user_id,))
            return list(cur.fetchall())

def profile(user_id):
    from .login_sessions import require_browser_session
    require_browser_session(user_id)
    with mysql() as c,c.cursor(dictionary=True) as cur:
        cur.execute('SELECT id,username,full_name,email,role,is_active FROM skincare660_users WHERE id=%s AND is_active=TRUE',(user_id,))
        row=cur.fetchone()
    if not row: raise PermissionError('Inactive account')
    return row

def new_conversation(user_id,title='Cuộc trò chuyện mới'):
    profile(user_id); cid=str(uuid.uuid4())
    with mysql() as c,c.cursor() as cur:
        cur.execute('INSERT INTO skincare660_conversations (id,user_id,title) VALUES (%s,%s,%s)',(cid,user_id,title[:160]))
        c.commit()
    return cid

def conversations(user_id):
    from .history_store import rows
    return rows(user_id)

def conversation_owned(user_id,conversation_id):
    """Authorize a URL without loading any conversation content."""
    profile(user_id)
    with mysql() as c,c.cursor() as cur:
        if conversation_id=='legacy':
            cur.execute('SELECT 1 FROM skincare660_messages WHERE user_id=%s AND conversation_id IS NULL LIMIT 1',(user_id,))
        else:
            cur.execute('SELECT 1 FROM skincare660_conversations WHERE id=%s AND user_id=%s',(conversation_id,user_id))
        return cur.fetchone() is not None


def conversation_history(user_id,conversation_id):
    profile(user_id)
    with mysql() as c,c.cursor(dictionary=True) as cur:
        if conversation_id=='legacy':
            cur.execute('SELECT question,answer,greeting,evidence_json,source_id,score,status,reason,created_at FROM skincare660_messages WHERE user_id=%s AND conversation_id IS NULL ORDER BY id',(user_id,))
        else:
            cur.execute('SELECT id FROM skincare660_conversations WHERE id=%s AND user_id=%s',(conversation_id,user_id))
            if not cur.fetchone(): raise PermissionError('Conversation does not belong to user')
            cur.execute('SELECT question,answer,greeting,evidence_json,source_id,score,status,reason,created_at FROM skincare660_messages WHERE user_id=%s AND conversation_id=%s ORDER BY id',(user_id,conversation_id))
        rows=list(cur.fetchall())
        for row in rows:
            if row.get('evidence_json'):
                evidence=json.loads(row['evidence_json'])
                for key in ('answer_mode','source_ids','source_links','claims','source_answers','presentation','answer_before_presentation','requested_facets','supported_facets','missing_facets','policy_hashes','accepted','duplicate_candidate_ids','duplicate_conditions','output_revision','context_used','context_reason','effective_query','supplement_plan','source_edits','contract_plan','direct_presentation','selection_proof','selection_audit','safety_blocked_sources','reference_update','original_source_ids','local_presentation','partial_reference','storage_identity_render','subject_confirmation','reaction_anchor'):
                    if key in evidence:row[key]=evidence[key]
        return rows
