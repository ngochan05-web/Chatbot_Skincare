"""Conversation list, persistent active ID, native portal menus and confirmations."""
import copy,uuid
import streamlit as st
from . import db,history_store,routing

LABELS={'rename':'Đổi tên','pin':'Ghim','unpin':'Bỏ ghim','archive':'Lưu trữ','restore':'Khôi phục','delete':'Xóa'}

def close_menus(except_key=None):
    for key in list(st.session_state):
        if key.startswith('history_menu_') and key!=except_key and st.session_state.get(key):st.session_state[key]=False

def menu_changed(key):
    if st.session_state.get(key):close_menus(key)

def request(cid,action):
    close_menus()
    if action not in LABELS:return
    if st.session_state.get('_history_pending'):return
    st.session_state['_history_pending']=dict(id=uuid.uuid4().hex,cid=cid,action=action,owner=st.session_state.get('user_id'))

def lookup(account,cid):
    if account:return history_store.owned(account['id'],cid)
    row=st.session_state.guest_threads.get(cid)
    if row is None:raise PermissionError('Hội thoại không có trong phiên của tab này.')
    return {**row,'id':cid}

def finish_navigation(cid,action):
    if action in ('delete','archive') and cid==(st.session_state.get('conversation_id') or st.session_state.get('guest_active_id')):
        from .ui import new_chat
        new_chat()
    routing.publish()

def show_dialog(account):
    op=st.session_state.get('_history_pending')
    if not op:return
    if op['action'] not in LABELS:
        st.session_state.pop('_history_pending',None);return
    if op['owner']!=(account['id'] if account else None):
        st.session_state.pop('_history_pending',None);return
    try:row=lookup(account,op['cid'])
    except PermissionError as exc:
        st.session_state.pop('_history_pending',None);st.error(str(exc));return
    @st.dialog(LABELS[op['action']]+' cuộc trò chuyện',dismissible=False)
    def dialog():
        st.write('Cuộc trò chuyện: **'+row['title'].replace('*','\\*')+'**')
        if op['action']=='rename':
            value=st.text_input('Tên cuộc trò chuyện',value=row['title'],max_chars=160,key='history_rename_value_'+op['id'])
        else:
            value=None
            if op['action']=='delete':st.warning('Xóa “'+row['title']+'” và toàn bộ tin nhắn của hội thoại này? Thao tác này không thể hoàn tác.')
            else:st.write('Xác nhận '+LABELS[op['action']].lower()+' “'+row['title']+'”?')
        cancel,confirm=st.columns(2)
        if cancel.button('Hủy',key='history_cancel',width='stretch'):
            st.session_state.pop('_history_pending',None);st.rerun()
        if confirm.button('Lưu' if op['action']=='rename' else 'Xóa' if op['action']=='delete' else 'Xác nhận',key='history_confirm',type='primary',width='stretch'):
            try:
                if account:history_store.update(account['id'],op['cid'],op['action'],value)
                else:
                    updated=history_store.guest_update(st.session_state.guest_threads,op['cid'],op['action'],value)
                    st.session_state['_history_guest_rollback']=dict(threads=copy.deepcopy(st.session_state.guest_threads),active=st.session_state.get('guest_active_id'))
                    st.session_state.guest_threads=updated
                st.session_state.pop('_history_pending',None)
                st.session_state['_history_navigation']=(op['cid'],op['action'])
                st.session_state['_history_flash']=LABELS[op['action']]+' cuộc trò chuyện thành công.'
            except (ValueError,PermissionError) as exc:st.error(str(exc));return
            except Exception as exc:st.error(db.safe_error(exc));return
            st.rerun()
    dialog()

def notifications():
    navigation=st.session_state.pop('_history_navigation',None)
    if navigation:finish_navigation(*navigation)
    # Guest changes are displayed as successful only after guest_cache's browser
    # write acknowledgement, which main() completes before reaching this point.
    rollback=st.session_state.pop('_history_guest_rollback',None)
    if rollback and st.session_state.get('_guest_cache_error'):
        st.session_state.guest_threads=rollback['threads'];st.session_state.guest_active_id=rollback['active']
        st.session_state.guest_messages=rollback['threads'].get(rollback['active'],{}).get('messages',[])
        st.session_state.pop('_history_flash',None);routing.publish();st.error('Chưa thể lưu thay đổi vào bộ nhớ của tab. Dữ liệu hội thoại được giữ nguyên.');return
    flash=st.session_state.pop('_history_flash',None)
    if flash:st.success(flash)

def render(account):
    if account:
        rows=db.conversations(account['id']);active=st.session_state.get('conversation_id')
    else:
        rows=[{**row,'id':cid} for cid,row in sorted(st.session_state.guest_threads.items(),key=lambda pair:pair[1]['created_at'],reverse=True)]
        active=st.session_state.get('guest_active_id')
    groups=[('Đã ghim',[r for r in rows if r.get('pinned') and not r.get('archived')]),
            ('Gần đây',[r for r in rows if not r.get('pinned') and not r.get('archived')]),
            ('Đã lưu trữ',[r for r in rows if r.get('archived')])]
    if not rows:st.caption('Chưa có cuộc trò chuyện. Hãy bắt đầu một câu hỏi.')
    for label,items in groups:
        if not items:continue
        st.markdown('<div class="history-group-label">'+label+'</div>',unsafe_allow_html=True)
        for row in items:
            cid=row['id'];selected=cid==active
            with st.container(key=('history_row_active_' if selected else 'history_row_')+cid):
                name,menu=st.columns([1,.17],gap='small',vertical_alignment='center')
                with name:
                    from .ui import select_conversation,select_guest_conversation
                    st.button(row['title'],key=('history_' if account else 'guest_history_')+cid,help=row['title'],type='primary' if selected else 'secondary',wrap=False,width='stretch',on_click=select_conversation if account else select_guest_conversation,args=(cid,))
                with menu:
                    menu_key='history_menu_'+cid
                    with st.popover('⋯',key=menu_key,on_change=menu_changed,args=(menu_key,),width='stretch'):
                        for action in (['restore','rename','delete'] if row.get('archived') else ['rename','unpin' if row.get('pinned') else 'pin','archive','delete']):
                            st.button(LABELS[action],key='history_action_'+cid+'_'+action,on_click=request,args=(cid,action),width='stretch')
