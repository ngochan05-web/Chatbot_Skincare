"""URL navigation stores locations only; identity/roles/ownership stay server-side."""
import uuid
import streamlit as st
from . import db

ADMIN_SECTIONS={
 'overview':'Tổng quan','users':'Quản lý người dùng','data':'Quản lý dữ liệu',
 'chatbot':'Quản lý chatbot','history':'Lịch sử trò chuyện',
 'reports':'Thống kê & Báo cáo','settings':'Cài đặt hệ thống',
}
PUBLIC_PAGES={'chat':'chat','login':'login','register':'register','password-recovery':'password_recovery'}
TRANSIENT=('pending_request','admin_pending','admin_flash','auth_flash')

def validate(params,account,owns=None,guest_exists=None):
    """Navigation decision; account is resolved from the server session first."""
    owns=owns or db.conversation_owned
    if any(len(v)!=1 for v in params.values()):params={}
    values={k:v[0] for k,v in params.items()}
    page=values.get('page','chat');section='overview';cid=None;gid=None;notice=None
    if page=='admin':
        if not account:page='login'
        elif account['role']!='admin':page='chat'
        else:section=values.get('section','overview')
        if section not in ADMIN_SECTIONS:section='overview'
    elif page not in PUBLIC_PAGES:page='chat'
    if page=='chat' and values.get('conversation'):
        raw=values['conversation']
        if not account:page='login'
        else:
            if raw=='legacy':candidate=raw
            else:
                try:candidate=str(uuid.UUID(raw)) if len(raw)==36 else None
                except (ValueError,AttributeError):candidate=None
            if candidate and owns(account['id'],candidate):cid=candidate
            else:notice='Cuộc trò chuyện không còn tồn tại hoặc bạn không có quyền truy cập.'
    if page=='chat' and not account and values.get('guest') and not values.get('conversation'):
        raw=values['guest']
        try:candidate=str(uuid.UUID(raw)) if len(raw)==36 else None
        except (ValueError,AttributeError):candidate=None
        if candidate and guest_exists and guest_exists(candidate):gid=candidate
        else:notice='Hội thoại khách không còn trong bộ nhớ của tab này. Vui lòng bắt đầu cuộc trò chuyện mới.'
    canonical={'page':page}
    if page=='admin':canonical['section']=section
    if cid:canonical['conversation']=cid
    if gid:canonical['guest']=gid
    return dict(ui_page='admin' if page=='admin' else PUBLIC_PAGES[page],admin_page=ADMIN_SECTIONS[section],conversation_id=cid,guest_active_id=gid,notice=notice,canonical=canonical)

def _read():return {key:st.query_params.get_all(key) for key in st.query_params}
def _fingerprint(params):return tuple(sorted((key,tuple(value)) for key,value in params.items()))

def publish():
    """Write location only, never questions, operations or credentials."""
    page=st.session_state.get('ui_page','chat')
    if page=='admin':
        section=next((slug for slug,name in ADMIN_SECTIONS.items() if name==st.session_state.get('admin_page')),'overview')
        params=dict(page='admin',section=section)
    else:
        # A completed operation is not a permanent, replayable route.
        slug={'register_success':'login','password_recovery':'password-recovery'}.get(page,page)
        params={'page':slug if slug in PUBLIC_PAGES else 'chat'}
        cid=st.session_state.get('conversation_id')
        if page=='chat' and st.session_state.get('user_id') and cid:params['conversation']=cid
        elif page=='chat' and not st.session_state.get('user_id') and st.session_state.get('guest_active_id'):params['guest']=st.session_state.guest_active_id
    if _read()!={k:[v] for k,v in params.items()}:st.query_params.from_dict(params)
    st.session_state['_route_seen']=_fingerprint({k:[v] for k,v in params.items()})

def clear():st.query_params.from_dict({'page':'chat'})

def restore(account):
    raw=_read()
    if not raw:
        publish()
        raw=_read()
    changed=st.session_state.get('_route_seen')!=_fingerprint(raw)
    if changed:
        route=validate(raw,account,guest_exists=lambda gid:gid in st.session_state.get('guest_threads',{}))
        for key in TRANSIENT:st.session_state.pop(key,None)
        for key in ('ui_page','admin_page','conversation_id','guest_active_id'):st.session_state[key]=route[key]
        if route['notice']:st.session_state['_route_notice']=route['notice']
    else:
        # Callbacks run before main; validate the current account on each run.
        if st.session_state.get('ui_page')=='admin' and (not account or account['role']!='admin'):
            st.session_state.ui_page='login' if not account else 'chat'
            st.session_state.pop('admin_pending',None)
        cid=st.session_state.get('conversation_id')
        if cid and (not account or not db.conversation_owned(account['id'],cid)):
            st.session_state.conversation_id=None
            st.session_state.pop('pending_request',None)
            st.session_state['_route_notice']='Cuộc trò chuyện không còn tồn tại hoặc bạn không có quyền truy cập.'
    if not account:
        gid=st.session_state.get('guest_active_id')
        st.session_state.guest_messages=st.session_state.get('guest_threads',{}).get(gid,{}).get('messages',[])
    publish()
