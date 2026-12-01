"""Admin data and mutations. All admin entry points check the active DB role.

No credentials/hashes are returned by this module. Historical unknown values
remain NULL, rather than inventing dates or response times during migration.
"""
import hashlib,json,hmac,re,uuid
from datetime import datetime,timedelta,time,timezone
from . import db,admin

def authorize(actor):
    with db.mysql() as c,c.cursor() as cur: admin.require_admin(cur,actor)

def user_rows(actor):
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        admin.require_admin(cur,actor)
        cur.execute('SELECT u.id,u.username,u.full_name,u.email,u.role,u.is_active,u.created_at,COUNT(m.id) AS messages FROM skincare660_users u LEFT JOIN skincare660_messages m ON m.user_id=u.id GROUP BY u.id,u.username,u.full_name,u.email,u.role,u.is_active,u.created_at ORDER BY u.id')
        return list(cur.fetchall())

def update_profile(actor,target,name,email,role,active):
    if not name.strip() or len(name)>120: raise ValueError('Họ tên cần từ 1 đến 120 ký tự.')
    email=email.strip().casefold() or None
    if email and (len(email)>254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email)): raise ValueError('Email không hợp lệ.')
    if role not in ('admin','user'): raise ValueError('Vai trò không hợp lệ.')
    with db.mysql() as c,c.cursor() as cur:
        cur.execute('SELECT id FROM skincare660_users WHERE role=%s AND is_active=TRUE FOR UPDATE',('admin',)); admins=[r[0] for r in cur.fetchall()]
        admin.require_admin(cur,actor)
        if actor==target and (role!='admin' or not active): raise ValueError('Không tự khóa hoặc hạ quyền tài khoản đang dùng.')
        if target in admins and len(admins)==1 and (role!='admin' or not active): raise ValueError('Phải giữ ít nhất một admin hoạt động.')
        cur.execute('SELECT id FROM skincare660_users WHERE id=%s FOR UPDATE',(target,))
        if not cur.fetchone(): raise ValueError('Không tìm thấy tài khoản.')
        if email:
            cur.execute('SELECT id FROM skincare660_users WHERE email=%s AND id<>%s',(email,target))
            if cur.fetchone(): raise ValueError('Email đã được sử dụng.')
        cur.execute('UPDATE skincare660_users SET full_name=%s,email=%s,role=%s,is_active=%s WHERE id=%s',(name.strip(),email,role,bool(active),target))
        admin.audit(cur,actor,'update_profile',target,dict(full_name=name.strip(),email=email,role=role,is_active=bool(active))); c.commit()

def change_password(actor,current,new,confirmation):
    if new!=confirmation: raise ValueError('Mật khẩu xác nhận không khớp.')
    if len(new)<10: raise ValueError('Mật khẩu mới ít nhất 10 ký tự.')
    with db.mysql() as c,c.cursor() as cur:
        admin.require_admin(cur,actor)
        cur.execute('SELECT password_hash FROM skincare660_users WHERE id=%s FOR UPDATE',(actor,)); old=cur.fetchone()[0]
        if not hmac.compare_digest(old,db.password_hash(current,old.split(':')[0])): raise ValueError('Mật khẩu hiện tại không đúng.')
        cur.execute('UPDATE skincare660_users SET password_hash=%s WHERE id=%s',(db.password_hash(new),actor))
        admin.audit(cur,actor,'change_password',actor); c.commit()

def runtime_config():
    # Shared by the real search engine, not just the settings page.
    with db.mysql() as c,c.cursor() as cur:
        cur.execute('SELECT value_json FROM skincare660_settings WHERE setting_key=%s',('retrieval_active',)); row=cur.fetchone()
    return json.loads(row[0]) if row else None

def validate_params(params):
    from .search import PARAMS
    if set(params)!=set(PARAMS) or any(type(v) not in (float,int) or not 0<=v<=1 for v in params.values()): raise ValueError('Tham số không hợp lệ.')
    if abs(sum(params[k] for k in ('tfidf_weight','keyword_weight','graph_weight'))-1)>1e-6: raise ValueError('Tổng ba trọng số phải bằng 1.')
    if params['threshold']<=0 or params['min_cosine']<=0 or params['min_margin']<=0: raise ValueError('Không được vô hiệu hóa ngưỡng từ chối hoặc kiểm tra mơ hồ.')

def apply_params(actor,params):
    authorize(actor)
    validate_params(params)
    from .search import policy_hashes
    from .data import ROOT,MANIFEST,digest
    identity=dict(params=params,policy_hashes=policy_hashes(),manifest=digest(MANIFEST))
    key=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:20]
    prefix='internal_config_'+key
    path=ROOT/'reports'/f'{prefix}.json'
    if not path.exists():
        from scripts.calibrate import main
        main(candidates=[params],output_prefix=prefix)
    value=dict(version=uuid.uuid4().hex,params=params,policy_hashes=policy_hashes(),internal_report=prefix+'.json',evaluation_status='Đã chia nội bộ 520; chưa có nhãn chấm độ phù hợp. Chưa đánh giá tập giữ ngoài cho phiên bản này.')
    with db.mysql() as c,c.cursor() as cur:
        admin.require_admin(cur,actor)
        encoded=json.dumps(value,ensure_ascii=False)
        cur.execute('INSERT INTO skincare660_settings (setting_key,value_json,updated_by) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE value_json=%s,updated_by=%s',('retrieval_active',encoded,actor,encoded,actor))
        admin.audit(cur,actor,'apply_retrieval_config',detail=value); c.commit()
    return value

def today_vietnam():
    return datetime.now(timezone(timedelta(hours=7))).date()

def period(days,start=None,end=None):
    today=today_vietnam()
    start=start or today-timedelta(days=days-1);end=end or today
    if start>end: raise ValueError('Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.')
    return datetime.combine(start,time.min),datetime.combine(end+timedelta(days=1),time.min)

def filtered_messages(actor,start,end,status=None,query='',user_id=None):
    where=['m.created_at>=%s','m.created_at<%s'];args=[start,end]
    if status: where.append('m.status=%s');args.append(status)
    if query: where.append('(m.question LIKE %s OR m.answer LIKE %s OR u.username LIKE %s)');args.extend(['%'+query+'%']*3)
    if user_id is not None:where.append('m.user_id=%s');args.append(int(user_id))
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        admin.require_admin(cur,actor)
        cur.execute('SELECT m.id,m.user_id,u.username,m.conversation_id,m.created_at,m.question,m.answer,m.source_id,m.score,m.status,m.reason,m.latency_ms,m.config_version FROM skincare660_messages m JOIN skincare660_users u ON u.id=m.user_id WHERE '+' AND '.join(where)+' ORDER BY m.created_at DESC,m.id DESC',tuple(args))
        return list(cur.fetchall())

def full_conversation(actor,conversation_id,user_id):
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        admin.require_admin(cur,actor)
        if conversation_id:
            cur.execute('SELECT id,question,answer,evidence_json,source_id,score,status,reason,created_at,latency_ms,config_version FROM skincare660_messages WHERE conversation_id=%s AND user_id=%s ORDER BY id',(conversation_id,user_id))
        else:cur.execute('SELECT id,question,answer,evidence_json,source_id,score,status,reason,created_at,latency_ms,config_version FROM skincare660_messages WHERE conversation_id IS NULL AND user_id=%s ORDER BY id',(user_id,))
        return list(cur.fetchall())

def conversation_count(actor,start,end):
    with db.mysql() as c,c.cursor() as cur:
        admin.require_admin(cur,actor)
        cur.execute('SELECT COUNT(*) FROM skincare660_conversations WHERE created_at>=%s AND created_at<%s',(start,end));return cur.fetchone()[0]

def overview(actor,start,end):
    rows=filtered_messages(actor,start,end)
    previous=filtered_messages(actor,start-(end-start),start)
    accounts=user_rows(actor)
    return dict(rows=rows,previous=previous,accounts=accounts,conversations=conversation_count(actor,start,end))

def graph_status(actor):
    authorize(actor)
    from .graph_store import verify
    with db.graph() as driver:return verify(driver)

def integrity(actor):
    authorize(actor)
    from .data import ROOT,FILES,digest,partitions
    expected=json.loads((ROOT/'reports/source_hashes.json').read_text())
    actual={f:digest(ROOT/f) for f in FILES}
    if expected!=actual:raise ValueError('SHA-256 nguồn không khớp.')
    train,test=partitions()
    return dict(source_count=len(train)+len(test),train_count=len(train),test_count=len(test),source_hashes=actual)

def note(actor,source_id):
    with db.mysql() as c,c.cursor() as cur:
        admin.require_admin(cur,actor)
        cur.execute('SELECT note FROM skincare660_qa_notes WHERE source_id=%s',(source_id,));row=cur.fetchone()
        return row[0] if row else ''
