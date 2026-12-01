"""Local-only provisioning. Never grant admin via public registration."""
import argparse
import getpass
import warnings
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare import db
from skincare.admin import audit

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['create','promote']); p.add_argument('--username')
    p.add_argument('--show-password',action='store_true',help='Hiện ký tự mật khẩu đang nhập trong terminal')
    a=p.parse_args()
    a.username=(a.username or input('Tên đăng nhập admin: ')).strip()
    if not db.re_username(a.username): raise ValueError('Tên tài khoản cần 3–64 ký tự chữ/số/_.')
    if a.action=='create':
        with warnings.catch_warnings():
            # Never fall back to visible password input if the terminal lacks echo control.
            warnings.simplefilter('error',getpass.GetPassWarning)
            reader=input if a.show_password else getpass.getpass
            password=reader('Mật khẩu admin'+(' (hiển thị)' if a.show_password else ' (không hiển thị)')+': ')
            if password!=reader('Nhập lại mật khẩu: '): raise ValueError('Mật khẩu không khớp')
        db.register(a.username,password)
    with db.mysql() as c,c.cursor() as cur:
        cur.execute('SELECT id FROM skincare660_users WHERE username=%s',(a.username,)); row=cur.fetchone()
        if not row: raise ValueError('Tài khoản chưa tồn tại; dùng create hoặc đăng ký trước.')
        cur.execute('UPDATE skincare660_users SET role=%s,is_active=TRUE WHERE id=%s',('admin',row[0]))
        audit(cur,None,'local_cli_promote',row[0]); c.commit()
    print('Đã cấp quyền admin cho tài khoản được chỉ định. Không tạo hoặc sửa dữ liệu QA.')

if __name__=='__main__':
    try: main()
    except getpass.GetPassWarning: print('Terminal này không hỗ trợ nhập ẩn. Hãy chạy lệnh trong cửa sổ PowerShell tương tác.',file=sys.stderr); sys.exit(1)
    except ValueError as exc: print(str(exc),file=sys.stderr); sys.exit(1)
    except Exception as exc: print(db.safe_error(exc),file=sys.stderr); sys.exit(1)
