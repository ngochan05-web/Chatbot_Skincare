"""All administrative methods enforce roles from the database on each call."""
import json
from . import db
from .data import partitions

DEFAULT_SETTINGS={'chat_title':'Tra cứu chăm sóc da','show_scores':True,'history_page_size':50}

def require_admin(cur,actor_id):
    from .login_sessions import require_browser_session
    require_browser_session(actor_id)
    cur.execute('SELECT id FROM skincare660_users WHERE id=%s AND role=%s AND is_active=TRUE',(actor_id,'admin'))
    if not cur.fetchone(): raise PermissionError('Admin required')

def audit(cur,actor_id,action,target_id=None,detail=None):
    cur.execute('INSERT INTO skincare660_admin_audit (actor_id,action,target_id,detail) VALUES (%s,%s,%s,%s)',(actor_id,action,target_id,json.dumps(detail or {},ensure_ascii=False)))

def users(actor_id):
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        require_admin(cur,actor_id)
        cur.execute('SELECT u.id,u.username,u.role,u.is_active,COUNT(m.id) AS messages FROM skincare660_users u LEFT JOIN skincare660_messages m ON m.user_id=u.id GROUP BY u.id,u.username,u.role,u.is_active ORDER BY u.id')
        return list(cur.fetchall())

def update_user(actor_id,target_id,role,active):
    if role not in ('user','admin'): raise ValueError('Role không hợp lệ')
    if actor_id==target_id and (role!='admin' or not active): raise ValueError('Không tự hạ quyền hoặc vô hiệu hóa tài khoản quản trị đang dùng.')
    with db.mysql() as c,c.cursor() as cur:
        # Serialize role changes to prevent concurrent removal of every admin.
        cur.execute('SELECT id FROM skincare660_users WHERE role=%s AND is_active=TRUE FOR UPDATE',('admin',))
        admins=[r[0] for r in cur.fetchall()]
        require_admin(cur,actor_id)
        if target_id in admins and len(admins)==1 and (role!='admin' or not active): raise ValueError('Phải giữ ít nhất một admin hoạt động.')
        cur.execute('SELECT id FROM skincare660_users WHERE id=%s FOR UPDATE',(target_id,))
        if not cur.fetchone(): raise ValueError('Không tìm thấy tài khoản')
        cur.execute('UPDATE skincare660_users SET role=%s,is_active=%s WHERE id=%s',(role,bool(active),target_id))
        audit(cur,actor_id,'update_user',target_id,dict(role=role,is_active=bool(active))); c.commit()

def statistics(actor_id):
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        require_admin(cur,actor_id)
        cur.execute("SELECT COUNT(*) AS total_users,COALESCE(SUM(is_active),0) AS active_users,COALESCE(SUM(role='admin' AND is_active),0) AS admins FROM skincare660_users")
        out=dict(cur.fetchone())
        cur.execute('SELECT COUNT(*) AS total_messages,COUNT(DISTINCT user_id) AS chatting_users,AVG(score) AS average_ranking_score FROM skincare660_messages')
        out.update(cur.fetchone())
        cur.execute('SELECT status,COUNT(*) AS count FROM skincare660_messages GROUP BY status'); out['by_status']=list(cur.fetchall())
        cur.execute('SELECT reason,COUNT(*) AS count FROM skincare660_messages GROUP BY reason ORDER BY count DESC'); out['by_reason']=list(cur.fetchall())
        cur.execute('SELECT DATE(created_at) AS day,COUNT(*) AS count FROM skincare660_messages WHERE created_at>=CURRENT_DATE-INTERVAL 30 DAY GROUP BY DATE(created_at) ORDER BY day'); out['daily']=list(cur.fetchall())
        cur.execute('SELECT source_id,COUNT(*) AS count FROM skincare660_messages WHERE source_id IS NOT NULL GROUP BY source_id ORDER BY count DESC LIMIT 20'); out['sources']=list(cur.fetchall())
        return out

def conversations(actor_id,user_id=None,status=None,query='',limit=100,offset=0):
    conditions=['1=1']; params=[]
    if user_id is not None: conditions.append('m.user_id=%s'); params.append(int(user_id))
    if status:
        if status not in ('answered','refused','clarification','legacy'): raise ValueError('Trạng thái không hợp lệ')
        conditions.append('m.status=%s'); params.append(status)
    if query: conditions.append('(m.question LIKE %s OR m.answer LIKE %s)'); params.extend(['%'+query+'%']*2)
    limit=max(1,min(int(limit),200)); offset=max(0,int(offset))
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        require_admin(cur,actor_id)
        where=' AND '.join(conditions)
        cur.execute('SELECT COUNT(*) AS total FROM skincare660_messages m WHERE '+where,tuple(params)); total=cur.fetchone()['total']
        cur.execute('SELECT m.id,u.username,m.question,m.answer,m.source_id,m.score,m.status,m.reason,m.created_at FROM skincare660_messages m JOIN skincare660_users u ON u.id=m.user_id WHERE '+where+' ORDER BY m.id DESC LIMIT %s OFFSET %s',tuple(params+[limit,offset]))
        return dict(total=total,rows=list(cur.fetchall()))

def settings(user_id):
    db.profile(user_id)
    with db.mysql() as c,c.cursor() as cur:
        cur.execute('SELECT value_json FROM skincare660_settings WHERE setting_key=%s',('presentation',)); row=cur.fetchone()
    return {**DEFAULT_SETTINGS,**(json.loads(row[0]) if row else {})}

def save_setting(actor_id,key,value):
    if key=='presentation':
        if set(value)!=set(DEFAULT_SETTINGS) or not isinstance(value['chat_title'],str) or not 1<=len(value['chat_title'])<=100 or type(value['show_scores']) is not bool or type(value['history_page_size']) is not int or not 10<=value['history_page_size']<=200: raise ValueError('Cài đặt hiển thị không hợp lệ')
    elif key=='retrieval_draft':
        from .search import PARAMS
        if set(value)!=set(PARAMS) or any(type(v) not in (int,float) or not 0<=v<=1 for v in value.values()): raise ValueError('Bản nháp không hợp lệ')
        if abs(sum(value[k] for k in ('tfidf_weight','keyword_weight','graph_weight'))-1)>1e-6: raise ValueError('Tổng trọng số phải bằng 1')
    else: raise ValueError('Không cho phép cài đặt này')
    with db.mysql() as c,c.cursor() as cur:
        require_admin(cur,actor_id)
        cur.execute('INSERT INTO skincare660_settings (setting_key,value_json,updated_by) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE value_json=%s,updated_by=%s',(key,json.dumps(value,ensure_ascii=False),actor_id,json.dumps(value,ensure_ascii=False),actor_id))
        audit(cur,actor_id,'save_setting',detail=dict(key=key,value=value)); c.commit()

def draft(actor_id):
    with db.mysql() as c,c.cursor() as cur:
        require_admin(cur,actor_id)
        cur.execute('SELECT value_json FROM skincare660_settings WHERE setting_key=%s',('retrieval_draft',)); row=cur.fetchone()
    return json.loads(row[0]) if row else None

def save_note(actor_id,source_id,note):
    train,_=partitions()
    if source_id not in {r['id'] for r in train}: raise ValueError('Chỉ ghi chú dẫn xuất cho ID thuộc 520 train')
    if not isinstance(note,str) or len(note)>2000: raise ValueError('Ghi chú tối đa 2000 ký tự')
    with db.mysql() as c,c.cursor() as cur:
        require_admin(cur,actor_id)
        cur.execute('INSERT INTO skincare660_qa_notes (source_id,note,updated_by) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE note=%s,updated_by=%s',(source_id,note,actor_id,note,actor_id))
        audit(cur,actor_id,'save_derived_note',detail=dict(source_id=source_id)); c.commit()

def notes(actor_id):
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        require_admin(cur,actor_id); cur.execute('SELECT source_id,note,updated_at FROM skincare660_qa_notes ORDER BY updated_at DESC LIMIT 200')
        return list(cur.fetchall())

def audit_log(actor_id):
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        require_admin(cur,actor_id); cur.execute('SELECT id,actor_id,action,target_id,detail,created_at FROM skincare660_admin_audit ORDER BY id DESC LIMIT 100')
        return list(cur.fetchall())
