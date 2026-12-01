"""Owner-scoped conversation management. Never mutates the QA knowledge base."""
import copy,re
from . import db

SCHEMA='''CREATE TABLE IF NOT EXISTS skincare660_conversation_preferences (
 user_id BIGINT NOT NULL,conversation_id VARCHAR(36) NOT NULL,title VARCHAR(160) NULL,
 pinned BOOLEAN NOT NULL DEFAULT FALSE,archived BOOLEAN NOT NULL DEFAULT FALSE,
 updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 PRIMARY KEY(user_id,conversation_id)
) CHARACTER SET utf8mb4'''
ACTIONS={'rename','pin','unpin','archive','restore','delete'}

def title_value(value):
    if not isinstance(value,str):raise ValueError('Tên cuộc trò chuyện không hợp lệ.')
    value=re.sub(r'\s+',' ',value).strip()
    if not 1<=len(value)<=160:raise ValueError('Tên cuộc trò chuyện cần từ 1 đến 160 ký tự.')
    return value

def rows(user_id):
    db.profile(user_id)
    with db.mysql() as c,c.cursor(dictionary=True) as cur:
        cur.execute('''SELECT c.id,COALESCE(p.title,c.title) title,c.created_at,
          COALESCE(p.pinned,FALSE) pinned,COALESCE(p.archived,FALSE) archived,COUNT(m.id) message_count
          FROM skincare660_conversations c
          LEFT JOIN skincare660_conversation_preferences p ON p.user_id=c.user_id AND p.conversation_id=c.id
          LEFT JOIN skincare660_messages m ON m.conversation_id=c.id AND m.user_id=c.user_id
          WHERE c.user_id=%s
          GROUP BY c.id,c.title,c.created_at,p.title,p.pinned,p.archived
          ORDER BY c.created_at DESC,c.id DESC''',(user_id,))
        found=list(cur.fetchall())
        cur.execute('SELECT COUNT(*) n FROM skincare660_messages WHERE user_id=%s AND conversation_id IS NULL',(user_id,))
        if cur.fetchone()['n']:
            cur.execute("SELECT title,pinned,archived FROM skincare660_conversation_preferences WHERE user_id=%s AND conversation_id='legacy'",(user_id,));pref=cur.fetchone() or {}
            found.append(dict(id='legacy',title=pref.get('title') or 'Hội thoại trước đây',created_at=None,pinned=pref.get('pinned',False),archived=pref.get('archived',False),message_count=None))
    return found

def owned(user_id,cid):
    row=next((row for row in rows(user_id) if row['id']==cid),None)
    if row is None:raise PermissionError('Cuộc trò chuyện không tồn tại hoặc không thuộc tài khoản của bạn.')
    return row

def update(user_id,cid,action,title=None):
    if action not in ACTIONS:raise ValueError('Thao tác không hợp lệ.')
    if action=='rename':title=title_value(title)
    db.profile(user_id)
    with db.mysql() as c,c.cursor() as cur:
        # Same lock order as message insertion: user first, then conversation.
        cur.execute('SELECT id FROM skincare660_users WHERE id=%s AND is_active=TRUE FOR UPDATE',(user_id,))
        if not cur.fetchone():raise PermissionError('Tài khoản không còn hoạt động.')
        if cid=='legacy':cur.execute('SELECT id FROM skincare660_messages WHERE user_id=%s AND conversation_id IS NULL LIMIT 1 FOR UPDATE',(user_id,))
        else:cur.execute('SELECT id FROM skincare660_conversations WHERE user_id=%s AND id=%s FOR UPDATE',(user_id,cid))
        if not cur.fetchone():raise PermissionError('Cuộc trò chuyện không tồn tại hoặc không thuộc tài khoản của bạn.')
        if action=='delete':
            if cid=='legacy':cur.execute('DELETE FROM skincare660_messages WHERE user_id=%s AND conversation_id IS NULL',(user_id,))
            else:
                cur.execute('DELETE FROM skincare660_messages WHERE user_id=%s AND conversation_id=%s',(user_id,cid))
                cur.execute('DELETE FROM skincare660_conversations WHERE user_id=%s AND id=%s',(user_id,cid))
            cur.execute('DELETE FROM skincare660_conversation_preferences WHERE user_id=%s AND conversation_id=%s',(user_id,cid))
        elif action=='rename':
            if cid!='legacy':cur.execute('UPDATE skincare660_conversations SET title=%s WHERE user_id=%s AND id=%s',(title,user_id,cid))
            cur.execute('INSERT INTO skincare660_conversation_preferences (user_id,conversation_id,title) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE title=%s',(user_id,cid,title,title))
        else:
            column='archived' if action in ('archive','restore') else 'pinned'
            value=action in ('pin','archive')
            cur.execute(f'INSERT INTO skincare660_conversation_preferences (user_id,conversation_id,{column}) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE {column}=%s',(user_id,cid,value,value))
        c.commit()

def guest_update(threads,cid,action,title=None):
    if action not in ACTIONS:raise ValueError('Thao tác không hợp lệ.')
    if cid not in threads:raise PermissionError('Hội thoại không có trong phiên của tab này.')
    result=copy.deepcopy(threads)
    if action=='delete':del result[cid]
    elif action=='rename':result[cid]['title']=title_value(title)
    elif action in ('pin','unpin'):result[cid]['pinned']=action=='pin'
    elif action in ('archive','restore'):result[cid]['archived']=action=='archive'
    return result
