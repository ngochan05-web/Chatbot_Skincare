"""Password recovery using registered email and single-use, hashed verification codes."""
import hmac
import os
import re
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from . import db

GENERIC_SENT = 'Nếu email khớp với một tài khoản đang hoạt động, mã xác minh sẽ được gửi đến hộp thư của bạn. Mã có hiệu lực trong 10 phút.'
SCHEMA = '''CREATE TABLE IF NOT EXISTS skincare660_password_resets (
 user_id INT NOT NULL PRIMARY KEY,
 code_hash VARCHAR(256) NOT NULL,
 password_snapshot VARCHAR(256) NOT NULL,
 expires_at DATETIME NOT NULL,
 sent_at DATETIME NOT NULL,
 window_start DATETIME NOT NULL,
 send_count INT NOT NULL DEFAULT 1,
 attempts INT NOT NULL DEFAULT 0,
 consumed BOOLEAN NOT NULL DEFAULT FALSE
) ENGINE=InnoDB'''


def initialize_schema():
    with db.mysql() as c, c.cursor() as cur:
        cur.execute(SCHEMA)
        c.commit()


def validate_new(password, confirmation):
    if len(password) < 10:
        raise ValueError('Mật khẩu mới phải có ít nhất 10 ký tự.')
    if len(password) > 256:
        raise ValueError('Mật khẩu mới không được vượt quá 256 ký tự.')
    if password != confirmation:
        raise ValueError('Xác nhận mật khẩu mới chưa khớp.')


def matches(password, encoded):
    return hmac.compare_digest(encoded, db.password_hash(password, encoded.split(':')[0]))


def change_password(identity, current, password, confirmation):
    validate_new(password, confirmation)
    identity = identity.strip()
    with db.mysql() as c, c.cursor() as cur:
        column = 'email' if '@' in identity else 'username'
        cur.execute(f'SELECT id,password_hash FROM skincare660_users WHERE {column}=%s AND is_active=TRUE FOR UPDATE',
                    (identity.casefold() if column == 'email' else identity,))
        row = cur.fetchone()
        if not row or not matches(current, row[1]):
            raise ValueError('Thông tin tài khoản hoặc mật khẩu hiện tại chưa chính xác.')
        if matches(password, row[1]):
            raise ValueError('Vui lòng chọn mật khẩu mới khác mật khẩu hiện tại.')
        cur.execute('UPDATE skincare660_users SET password_hash=%s WHERE id=%s', (db.password_hash(password), row[0]))
        c.commit()


def mail_settings():
    names = ('SMTP_HOST', 'SMTP_USERNAME', 'SMTP_PASSWORD', 'SMTP_FROM')
    if not all(os.getenv(name) for name in names):
        raise ValueError('Chức năng gửi mã qua email chưa được cấu hình. Vui lòng liên hệ quản trị viên hoặc chọn xác thực bằng mật khẩu hiện tại.')
    mode = os.getenv('SMTP_SECURITY', 'starttls').lower()
    if mode not in ('starttls', 'ssl'):
        raise ValueError('Cấu hình email cần sử dụng kết nối TLS hoặc SSL.')
    return mode


def send_code(email, code):
    mode = mail_settings()
    message = EmailMessage()
    message['Subject'] = 'Skincare AI – Mã xác minh đặt lại mật khẩu'
    message['From'] = os.environ['SMTP_FROM']
    message['To'] = email
    message.set_content(f'Mã xác minh của bạn là: {code}\n\nMã có hiệu lực trong 10 phút và chỉ sử dụng một lần. Không chia sẻ mã này với người khác.\nNếu bạn không yêu cầu đặt lại mật khẩu, vui lòng bỏ qua email này.\n\nSkincare AI')
    port = int(os.getenv('SMTP_PORT', '465' if mode == 'ssl' else '587'))
    client = smtplib.SMTP_SSL if mode == 'ssl' else smtplib.SMTP
    kwargs = {'context': ssl.create_default_context()} if mode == 'ssl' else {}
    with client(os.environ['SMTP_HOST'], port, timeout=15, **kwargs) as smtp:
        if mode == 'starttls':
            smtp.starttls(context=ssl.create_default_context())
        smtp.login(os.environ['SMTP_USERNAME'], os.environ['SMTP_PASSWORD'])
        smtp.send_message(message)


def request_code(email):
    email = email.strip().casefold()
    if len(email) > 254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        raise ValueError('Vui lòng nhập địa chỉ email hợp lệ.')
    mail_settings()
    with db.mysql() as c, c.cursor() as cur:
        # Always lock the account first, including when no reset row exists yet.
        cur.execute('SELECT id,password_hash FROM skincare660_users WHERE email=%s AND is_active=TRUE FOR UPDATE', (email,))
        user = cur.fetchone()
        if not user:
            return GENERIC_SENT
        cur.execute('SELECT TIMESTAMPDIFF(SECOND,sent_at,NOW()),TIMESTAMPDIFF(SECOND,window_start,NOW()),send_count FROM skincare660_password_resets WHERE user_id=%s FOR UPDATE', (user[0],))
        previous = cur.fetchone()
        if previous and (previous[0] < 60 or (previous[1] < 3600 and previous[2] >= 5)):
            return GENERIC_SENT
        code = f'{secrets.randbelow(1000000):06d}'
        cur.execute('''INSERT INTO skincare660_password_resets
            (user_id,code_hash,password_snapshot,expires_at,sent_at,window_start,send_count,attempts,consumed)
            VALUES (%s,%s,%s,DATE_ADD(NOW(),INTERVAL 10 MINUTE),NOW(),NOW(),1,0,FALSE)
            ON DUPLICATE KEY UPDATE code_hash=VALUES(code_hash),password_snapshot=VALUES(password_snapshot),
            expires_at=VALUES(expires_at),sent_at=NOW(),
            send_count=IF(TIMESTAMPDIFF(SECOND,window_start,NOW())>=3600,1,send_count+1),
            window_start=IF(TIMESTAMPDIFF(SECOND,window_start,NOW())>=3600,NOW(),window_start),attempts=0,consumed=FALSE''',
            (user[0], db.password_hash(code), user[1]))
        try:
            send_code(email, code)
        except Exception:
            c.rollback()
            raise ValueError('Chưa thể gửi email xác minh. Vui lòng thử lại sau hoặc liên hệ quản trị viên.') from None
        c.commit()
    return GENERIC_SENT


def reset_password(email, code, password, confirmation):
    validate_new(password, confirmation)
    email, code = email.strip().casefold(), code.strip()
    invalid = 'Mã xác minh không hợp lệ, đã hết hạn hoặc đã được sử dụng. Vui lòng yêu cầu mã mới.'
    with db.mysql() as c, c.cursor() as cur:
        cur.execute('SELECT id,password_hash FROM skincare660_users WHERE email=%s AND is_active=TRUE FOR UPDATE', (email,))
        user = cur.fetchone()
        if not user:
            raise ValueError(invalid)
        cur.execute('SELECT code_hash,password_snapshot,expires_at>NOW(),attempts,consumed FROM skincare660_password_resets WHERE user_id=%s FOR UPDATE', (user[0],))
        row = cur.fetchone()
        if not row or not row[2] or row[3] >= 5 or row[4] or not hmac.compare_digest(row[1], user[1]):
            raise ValueError(invalid)
        if not re.fullmatch(r'\d{6}', code) or not matches(code, row[0]):
            cur.execute('UPDATE skincare660_password_resets SET attempts=attempts+1 WHERE user_id=%s', (user[0],))
            c.commit()
            raise ValueError('Mã xác minh chưa chính xác. Bạn có tối đa 5 lần nhập cho mỗi mã.')
        if matches(password, user[1]):
            raise ValueError('Vui lòng chọn mật khẩu mới khác mật khẩu hiện tại.')
        cur.execute('UPDATE skincare660_users SET password_hash=%s WHERE id=%s', (db.password_hash(password), user[0]))
        cur.execute('UPDATE skincare660_password_resets SET consumed=TRUE WHERE user_id=%s', (user[0],))
        c.commit()
