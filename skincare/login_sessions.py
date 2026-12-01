"""Opaque, fixed-expiry login sessions. Only token digests are stored in MySQL."""
import hashlib
import hmac
import re
import secrets
from . import db

COOKIE='skincare_session'
LIFETIME=8*60*60
SCHEMAS=[
'''CREATE TABLE IF NOT EXISTS skincare660_login_sessions (
 token_hash CHAR(64) PRIMARY KEY,user_id BIGINT NOT NULL,password_snapshot VARCHAR(200) NOT NULL,
 expires_at DATETIME NOT NULL,revoked BOOLEAN NOT NULL DEFAULT FALSE,
 INDEX(user_id),INDEX(expires_at)
) ENGINE=InnoDB''',
'''CREATE TABLE IF NOT EXISTS skincare660_login_tickets (
 ticket_hash CHAR(64) PRIMARY KEY,user_id BIGINT NOT NULL,password_snapshot VARCHAR(200) NOT NULL,
 expires_at DATETIME NOT NULL,used BOOLEAN NOT NULL DEFAULT FALSE,INDEX(expires_at)
) ENGINE=InnoDB''']


def digest(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def valid_token(token):
    return isinstance(token,str) and bool(re.fullmatch(r'[A-Za-z0-9_-]{43}',token))


def ticket(user_id):
    value=secrets.token_urlsafe(32)
    with db.mysql() as c,c.cursor() as cur:
        cur.execute('SELECT password_hash FROM skincare660_users WHERE id=%s AND is_active=TRUE',(user_id,))
        user=cur.fetchone()
        if not user:raise PermissionError('Inactive account')
        cur.execute('INSERT INTO skincare660_login_tickets (ticket_hash,user_id,password_snapshot,expires_at) VALUES (%s,%s,%s,DATE_ADD(UTC_TIMESTAMP(),INTERVAL 60 SECOND))',(digest(value),user_id,user[0]))
        c.commit()
    return value


def redeem(value):
    if not valid_token(value):return None
    with db.mysql() as c,c.cursor() as cur:
        cur.execute('SELECT user_id,password_snapshot FROM skincare660_login_tickets WHERE ticket_hash=%s AND used=FALSE AND expires_at>UTC_TIMESTAMP() FOR UPDATE',(digest(value),))
        row=cur.fetchone()
        if not row:return None
        cur.execute('SELECT password_hash FROM skincare660_users WHERE id=%s AND is_active=TRUE',(row[0],))
        user=cur.fetchone()
        if not user or not hmac.compare_digest(user[0],row[1]):return None
        token=secrets.token_urlsafe(32)
        cur.execute('UPDATE skincare660_login_tickets SET used=TRUE WHERE ticket_hash=%s',(digest(value),))
        cur.execute('INSERT INTO skincare660_login_sessions (token_hash,user_id,password_snapshot,expires_at) VALUES (%s,%s,%s,DATE_ADD(UTC_TIMESTAMP(),INTERVAL %s SECOND))',(digest(token),row[0],user[0],LIFETIME))
        c.commit()
    return token


def resolve(token):
    if not valid_token(token):return None
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        cur.execute('''SELECT u.id,u.username,u.full_name,u.email,u.role,u.is_active
            FROM skincare660_login_sessions s JOIN skincare660_users u ON u.id=s.user_id
            WHERE s.token_hash=%s AND s.revoked=FALSE AND s.expires_at>UTC_TIMESTAMP()
            AND u.is_active=TRUE AND BINARY s.password_snapshot=BINARY u.password_hash''',(digest(token),))
        return cur.fetchone()


def revoke(token):
    if not valid_token(token):return
    with db.mysql() as c,c.cursor() as cur:
        cur.execute('UPDATE skincare660_login_sessions SET revoked=TRUE WHERE token_hash=%s',(digest(token),));c.commit()


def require_browser_session(user_id):
    """Protect callbacks too: Streamlit invokes them before the main script."""
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if get_script_run_ctx(suppress_warning=True) is None:return
    import streamlit as st
    if not st.context.headers.get('Host'):return
    account=resolve(st.context.cookies.get(COOKIE))
    if not account or account['id']!=user_id:
        raise PermissionError('Phiên đăng nhập không còn hợp lệ. Vui lòng đăng nhập lại.')
