"""Single confirmation dispatcher; pending operations run once after consent."""
import uuid
import streamlit as st
from . import db,admin
from . import admin_service as service

def track(key,initial):
    st.session_state.setdefault('admin_edit_initial',{})[key]=initial

def dirty():
    return any(st.session_state.get(k,v)!=v for k,v in st.session_state.get('admin_edit_initial',{}).items())

def clear_password_form():
    for k in list(st.session_state):
        if k.startswith('admin_pw_'):st.session_state.pop(k,None)
    st.session_state.pop('admin_password_drafts',None)
    # A new form ID also clears Streamlit's client-side form buffer.
    st.session_state.admin_password_epoch=st.session_state.get('admin_password_epoch',0)+1

def request(action,payload,description):
    if action=='admin_page':
        execute(dict(action=action,payload=payload))
        st.session_state.pop('admin_pending',None)
        return
    if st.session_state.get('admin_pending'):return
    st.session_state.admin_pending=dict(id=uuid.uuid4().hex,action=action,payload=payload,description=description,dirty=dirty(),password_form=st.session_state.get('ui_page')=='admin' and st.session_state.get('admin_page')=='Cài đặt hệ thống')

def execute(op):
    actor=st.session_state.get('user_id');service.authorize(actor)
    action=op['action'];p=op['payload']
    if action=='admin_page':
        from .admin_ui import PAGES
        if p['page'] not in PAGES:raise ValueError('Trang không hợp lệ.')
        st.session_state.admin_page=p['page'];st.session_state.ui_page='admin'
    elif action=='mode': st.session_state.ui_page=p['page']
    elif action=='logout':
        from .ui import reset_session
        reset_session();return 'Đã đăng xuất.'
    elif action=='profile':service.update_profile(actor,**p)
    elif action=='params':service.apply_params(actor,p)
    elif action=='presentation':admin.save_setting(actor,'presentation',p)
    elif action=='note':admin.save_note(actor,p['source_id'],p['note'])
    elif action=='password':service.change_password(actor,**p)
    elif action=='new_chat':
        from .ui import new_chat
        new_chat()
    else:raise ValueError('Thao tác không hợp lệ.')
    st.session_state.pop('admin_edit_initial',None)
    if action in ('admin_page','mode'):
        clear_password_form()
        from .routing import publish
        publish()
    return 'Đã chuyển trang.' if action in ('admin_page','mode') else 'Đã hoàn tất và lưu thay đổi.'

def show():
    op=st.session_state.get('admin_pending')
    if not op:return
    @st.dialog('Xác nhận thao tác',dismissible=False)
    def dialog():
        st.write(op['description'])
        if op['dirty'] and op['action'] in ('admin_page','mode','logout','new_chat'):
            st.warning('Bạn có thay đổi chưa lưu trong biểu mẫu. Chuyển trang sẽ bỏ các thay đổi chưa lưu. Chọn Hủy để ở lại.')
        elif op.get('password_form') and op['action'] in ('admin_page','mode','logout'):
            st.warning('Nếu bạn đang nhập trong biểu mẫu đổi mật khẩu nhưng chưa bấm “Đổi mật khẩu”, phần đang nhập sẽ không được lưu khi rời trang. Chọn Hủy để ở lại.')
        cancel,confirm=st.columns(2)
        if cancel.button('Hủy',key='admin_cancel',width='stretch'):
            st.session_state.pop('admin_pending',None)
            if op['action']=='password':
                clear_password_form()
            st.rerun()
        if confirm.button('Đăng xuất' if op['action']=='logout' else 'Xác nhận',key='admin_confirm',type='primary',width='stretch'):
            st.session_state.pop('admin_pending',None)
            try:
                with st.spinner('Đang thực hiện; cấu hình tìm kiếm được kiểm tra trên các tập chia nội bộ 520 trước khi lưu...'):
                    st.session_state.admin_flash=('success',execute(op))
            except Exception as exc:st.session_state.admin_flash=('error',str(exc) if isinstance(exc,ValueError) else db.safe_error(exc))
            finally:
                if op['action']=='password':
                    clear_password_form()
            st.rerun()
    dialog()
