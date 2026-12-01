"""Single Streamlit presentation and routing layer; knowledge remains in Search."""
import base64
import html
import uuid
import json
import time
import streamlit as st
from . import db,admin
from .data import ROOT,partitions,search_normalize
from .search import Search,engine_revision
from . import confirmation
from . import mode_switch
from . import routing,guest_cache,history_ui,presentation

CHAT_ICON='<svg viewBox="0 0 64 64" fill="none" aria-hidden="true"><path d="M52 30c0 13-12 23-27 23l-13 6 3-13C8 42 5 36 5 30 5 17 16 7 30 7s22 10 22 23Z" stroke="currentColor" stroke-width="3"/><circle cx="20" cy="30" r="2.5" fill="currentColor"/><circle cx="30" cy="30" r="2.5" fill="currentColor"/><circle cx="40" cy="30" r="2.5" fill="currentColor"/></svg>'
AUTH_FOLIAGE='<svg viewBox="0 0 110 125" aria-hidden="true"><path d="M108 4Q58 30 20 120" fill="none" stroke="#f39ac8" stroke-width="2"/><g fill="#f5aad0"><path d="M90 18Q48-3 32 22 64 39 90 18ZM77 36Q84 5 104 7 110 32 77 36ZM64 54Q24 33 12 56 45 74 64 54ZM48 77Q58 42 81 43 80 76 48 77ZM31 102Q1 81 2 107 17 119 31 102Z"/></g></svg>'

@st.cache_data
def _asset_data(name,modified):
    return base64.b64encode((ROOT/'assets'/name).read_bytes()).decode()

def background(name):
    return _asset_data(name,(ROOT/'assets'/name).stat().st_mtime_ns)

def initialize():
    defaults={'ui_page':'chat','guest_messages':[],'guest_threads':{},'guest_active_id':None,'conversation_id':None,'handled_requests':[],'auth_drafts':{},'history_prompt':False,'sidebar_open':True}
    for key,value in defaults.items():
        if key not in st.session_state: st.session_state[key]=value
    if st.session_state.ui_page not in ('chat','login','register','register_success','password_recovery','admin'):
        st.session_state.ui_page='chat'

def navigate(page):
    st.session_state.ui_page=page
    routing.publish()

def toggle_sidebar():
    st.session_state.sidebar_open=not st.session_state.sidebar_open

def reset_session(user_id=None,preserve_route=False):
    from . import login_sessions
    cookie=st.context.cookies.get(login_sessions.COOKIE)
    browser=bool(st.context.headers.get('Host'))
    if user_id is None and cookie and browser:
        login_sessions.revoke(cookie)
    engine=st.session_state.get('engine')
    if engine: engine.close()
    st.session_state.clear()
    if user_id is not None: st.session_state.user_id=user_id
    initialize()
    if not preserve_route:
        routing.clear()
        routing.publish()
    if user_id is None and cookie and browser:
        st.session_state['_auth_logout_pending']=True
        st.session_state['_auth_logout_expected']=login_sessions.digest(cookie)


def begin_login(user_id):
    from . import login_sessions
    browser=bool(st.context.headers.get('Host'))
    ticket=login_sessions.ticket(user_id) if browser else None
    reset_session(user_id)
    if ticket:st.session_state['_auth_issue_pending']=ticket


def session_transport():
    ticket=st.session_state.get('_auth_issue_pending')
    logout=st.session_state.get('_auth_logout_pending')
    if not ticket and not logout:return False
    path='/_skincare/session' if ticket else '/_skincare/logout'
    payload=json.dumps({'ticket':ticket} if ticket else {'expected_session':st.session_state.get('_auth_logout_expected')})
    st.info('Đang thiết lập phiên đăng nhập…' if ticket else 'Đang kết thúc phiên đăng nhập…')
    st.html('<div id="session-status" role="status"></div><script>try{sessionStorage.removeItem('+json.dumps(guest_cache.STORAGE_KEY)+')}catch(e){};fetch('+json.dumps(path)+', {method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify('+payload+')}).then(r=>{if(!r.ok)throw Error();location.reload()}).catch(()=>{document.getElementById("session-status").textContent="Chưa thể hoàn tất phiên đăng nhập. Vui lòng tải lại trang và thử lại."})</script>',unsafe_allow_javascript=True)
    return True


def restore_login():
    if not st.context.headers.get('Host'):return
    from . import login_sessions
    cookie=st.context.cookies.get(login_sessions.COOKIE)
    account=login_sessions.resolve(cookie)
    current=st.session_state.get('user_id')
    if account:
        if current!=account['id']:reset_session(account['id'],preserve_route=current is None)
    elif current or cookie:
        reset_session()
        navigate('login')

def queue_question(question=None):
    question=question if question is not None else st.session_state.get('chat_draft','')
    if question and question.strip() and not st.session_state.get('pending_request'):
        st.session_state.pending_request={'id':str(uuid.uuid4()),'question':question}

def new_chat():
    st.session_state.conversation_id=None
    st.session_state.guest_active_id=None
    st.session_state.guest_messages=[]
    st.session_state.pop('pending_request',None)
    st.session_state.history_prompt=False
    st.session_state.ui_page='chat'
    history_ui.close_menus()
    routing.publish()

def select_conversation(cid):
    st.session_state.conversation_id=cid; st.session_state.ui_page='chat'
    st.session_state.pop('pending_request',None)
    history_ui.close_menus()
    routing.publish()

def select_guest_conversation(cid):
    st.session_state.guest_active_id=cid if cid in st.session_state.guest_threads else None
    st.session_state.guest_messages=st.session_state.guest_threads.get(cid,{}).get('messages',[])
    st.session_state.ui_page='chat'
    st.session_state.pop('pending_request',None)
    history_ui.close_menus()
    routing.publish()

def show_error(exc):
    st.error(str(exc) if isinstance(exc,ValueError) else db.safe_error(exc))

def apply_style(auth=False):
    css=(ROOT/'assets/ui.css').read_text(encoding='utf-8')+'\n'+mode_switch.stylesheet()
    image='url("data:image/png;base64,'+background('pastel_page_background.png')+'")'
    mask='url("data:image/svg+xml;base64,'+background('robot_design_mask.svg')+'")'
    send_icon='url("data:image/svg+xml;base64,'+background('send.svg')+'")'
    if auth:
        image='url("data:image/webp;base64,'+background('auth_background.webp')+'")'
        css+='\n'+(ROOT/'assets/auth.css').read_text(encoding='utf-8')
        foliage='url("data:image/svg+xml;base64,'+base64.b64encode(AUTH_FOLIAGE.replace('<svg ','<svg xmlns="http://www.w3.org/2000/svg" ').encode()).decode()+'")'
        page_css='[data-testid="stApp"]{--page-art:'+image+';--auth-foliage:'+foliage+'}#stMain{top:0!important;height:100dvh!important;margin-left:0!important;width:100%!important;max-width:100%!important}[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none!important}'
    else:
        page_css='[data-testid="stApp"]{--page-art:'+image+'}'
        if not st.session_state.sidebar_open:
            page_css+='@media(min-width:901px){[data-testid="stApp"]{--main-left:20px}}[data-testid="stSidebar"]{display:none!important}'
    st.markdown('<style>'+css+page_css+'[data-testid="stApp"]{--robot-mask:'+mask+';--send-icon:'+send_icon+'}</style>',unsafe_allow_html=True)
    st.markdown('<span data-ui-version="layout-20261104-r4" style="display:none"></span>',unsafe_allow_html=True)

def header(account):
    with st.container(key='top_header'):
        motto,left,mode,right=st.columns([.52,.16,.16,.16],vertical_alignment='center')
        with motto:
            st.markdown('<div class="chat-brand"><img alt="Skincare AI" src="data:image/png;base64,'+background('header_logo_transparent.png')+'"><span class="brand-motto">Làn da khỏe đẹp · Tự tin tỏa sáng ♡</span></div>',unsafe_allow_html=True)
        if account:
            if account['role']=='admin':
                mode_switch.render('chat',left,mode)
            else:
                with left: st.caption(account.get('full_name') or account['username'])
            with right:
                if account['role']=='admin':st.button('Đăng xuất',key='logout',type='primary',on_click=confirmation.request,args=('logout',{},'Bạn có chắc muốn đăng xuất?'),width='stretch')
                else:st.button('Đăng xuất',key='logout',type='primary',on_click=reset_session,width='stretch')
        else:
            with left: st.button('Đăng ký',key='header_register',icon=':material/person_add:',on_click=navigate,args=('register',),width='stretch')
            with right: st.button('Đăng nhập',key='header_login',icon=':material/person:',type='primary',on_click=navigate,args=('login',),width='stretch')

def auth_field(label,key,password=False):
    drafts=st.session_state.auth_drafts
    if key not in st.session_state: st.session_state[key]=drafts.get(key,'')
    placeholders={'register_name':'Nhập họ và tên của bạn','register_username':'Tên đăng nhập riêng','register_email':'Nhập email của bạn','register_password':'Tối thiểu 10 ký tự','register_confirm':'Nhập lại mật khẩu','login_identity':'Email hoặc tên đăng nhập','login_password':'Mật khẩu'}
    icon='lock' if password else 'mail' if 'email' in key else 'person'
    autocomplete={'register_name':'name','register_email':'email','register_username':'username','register_password':'new-password','register_confirm':'new-password','login_identity':'username','login_password':'current-password'}
    return st.text_input(label,key=key,type='password' if password else 'default',autocomplete=autocomplete.get(key),placeholder=placeholders.get(key),icon=f':material/{icon}:',label_visibility='collapsed' if key.startswith('login_') else 'visible')

def auth_page():
    recovery=st.session_state.ui_page=='password_recovery'
    if st.session_state.pop('recovery_clear',False):
        for key in list(st.session_state):
            if key.startswith('recover_'): st.session_state.pop(key,None)
    register=st.session_state.ui_page in ('register','register_success')
    with st.container(key='auth_layout'):
        left,right=st.columns([1,1],gap='large',vertical_alignment='center')
        with left,st.container(key='auth_art'):
            st.markdown('<div class="auth-brand"><img alt="Skincare AI" src="data:image/png;base64,'+background('header_logo_transparent.png')+'"></div><div class="auth-brand-tagline">— ♡ &nbsp; Trợ lý chăm sóc da &nbsp; ♡ —</div><div class="auth-brand-description">Hỗ trợ bạn tra cứu thành phần mỹ phẩm<br>và thông tin chăm sóc da<br>từ dữ liệu hiện có.</div>',unsafe_allow_html=True)
        with right,st.container(key='auth_panel'):
            with st.container(key='auth_heading'):
                heading='<div class="auth-heading-block"><div class="auth-leaf" aria-hidden="true"><img alt="" src="data:image/svg+xml;base64,'+background('auth_leaf.svg')+'"></div><h1>'+('Khôi phục mật khẩu' if recovery else 'Đăng ký' if register else 'Đăng nhập')+'</h1>'
                if st.session_state.ui_page!='register_success':
                    heading+='<div class="auth-caption">'+('Chọn phương thức xác minh để thiết lập mật khẩu mới.' if recovery else 'Tạo tài khoản để bắt đầu hành trình<br>chăm sóc da cùng Skincare AI!' if register else 'Chào mừng bạn quay trở lại!<br>Hãy đăng nhập để tiếp tục sử dụng Skincare AI.')+'</div>'
                st.html(heading+'</div>')
            if recovery:
                recovery_form()
                return
            if st.session_state.ui_page=='register_success':
                st.success('Đăng ký thành công! Bạn có thể đăng nhập để bắt đầu trò chuyện và lưu lại lịch sử chăm sóc da của mình.')
                st.button('Đến trang đăng nhập',key='registration_continue',type='primary',on_click=navigate,args=('login',),width='stretch')
                st.button('← Quay về chatbot',key='back_chat',on_click=navigate,args=('chat',),width='stretch')
                return
            if st.session_state.get('auth_flash'): st.success(st.session_state.pop('auth_flash'))
            if register:
                with st.form('register_form',border=False):
                    name_col,user_col=st.columns(2,gap='small')
                    with name_col: name=auth_field('Họ và tên *','register_name')
                    with user_col: username=auth_field('Tên đăng nhập *','register_username')
                    identity_error=st.empty()
                    email=auth_field('Email *','register_email')
                    email_error=st.empty()
                    password=auth_field('Mật khẩu *','register_password',True)
                    confirmation=auth_field('Xác nhận mật khẩu *','register_confirm',True)
                    password_error=st.empty()
                    st.caption('Mật khẩu ít nhất 10 ký tự.')
                    if st.form_submit_button('Đăng ký',key='submit_register',icon=':material/person_add:',type='primary',width='stretch'):
                        error_slot=password_error
                        try:
                            if not name.strip() or not username.strip(): error_slot=identity_error
                            elif not email.strip(): error_slot=email_error
                            if not all(v.strip() for v in (name,username,email,password,confirmation)): raise ValueError('Bạn vui lòng điền đầy đủ thông tin.')
                            if password!=confirmation: raise ValueError('Mật khẩu xác nhận không khớp.')
                            db.register(username.strip(),password,full_name=name,email=email)
                            st.session_state.auth_drafts['login_identity']=username.strip()
                            for key in ('register_password','register_confirm','login_password'): st.session_state.auth_drafts.pop(key,None); st.session_state.pop(key,None)
                            navigate('register_success'); st.rerun()
                        except ValueError as exc:
                            if 'Email' in str(exc): error_slot=email_error
                            elif 'Tên đăng nhập' in str(exc): error_slot=identity_error
                            error_slot.markdown('<div class="auth-field-error" role="alert">'+html.escape(str(exc))+'</div>',unsafe_allow_html=True)
                        except Exception as exc: show_error(exc)
                st.button('Đã có tài khoản? Đăng nhập ngay',key='switch_login',on_click=navigate,args=('login',),width='stretch')
            else:
                with st.form('login_form',border=False):
                    identity=auth_field('Email hoặc tên đăng nhập','login_identity')
                    password=auth_field('Mật khẩu','login_password',True)
                    if st.form_submit_button('Đăng nhập',key='submit_login',icon=':material/auto_awesome:',type='primary',width='stretch'):
                        try:
                            if not identity.strip() or not password: raise ValueError('Bạn vui lòng nhập tài khoản và mật khẩu.')
                            uid=db.login(identity,password)
                            if not uid: raise ValueError('Email/tên đăng nhập hoặc mật khẩu không đúng, hoặc tài khoản đã bị khóa.')
                            begin_login(uid); st.rerun()
                        except Exception as exc: show_error(exc)
                st.button('Quên mật khẩu?',key='forgot_password',on_click=navigate,args=('password_recovery',),width='stretch')
                st.button('Chưa có tài khoản? Đăng ký ngay',key='switch_register',on_click=navigate,args=('register',),width='stretch')
            st.button('← Quay về chatbot',key='back_chat',on_click=navigate,args=('chat',),width='stretch')

def recovery_note(text):
    st.info(text)


def recovery_form():
    from . import password_recovery as recovery
    method=st.radio('Phương thức xác minh',['Mật khẩu hiện tại','Email đã đăng ký'],key='recover_method')
    if method=='Mật khẩu hiện tại':
        with st.form('recovery_current_form',border=False):
            identity=st.text_input('Email hoặc tên đăng nhập',key='recover_identity',autocomplete='username')
            current=st.text_input('Mật khẩu hiện tại',type='password',key='recover_current',autocomplete='current-password')
            password=st.text_input('Mật khẩu mới',type='password',key='recover_new_current',autocomplete='new-password',placeholder='Tối thiểu 10 ký tự')
            confirm=st.text_input('Xác nhận mật khẩu mới',type='password',key='recover_confirm_current',autocomplete='new-password')
            if st.form_submit_button('Cập nhật mật khẩu',key='recover_change_submit',type='primary',width='stretch'):
                try:
                    recovery.change_password(identity,current,password,confirm)
                    recovery_success()
                except Exception as exc: show_error(exc)
    else:
        with st.form('recovery_email_request',border=False):
            email=st.text_input('Email đã đăng ký',key='recover_email',autocomplete='email')
            if st.form_submit_button('Gửi mã xác minh',key='recover_send',type='primary',width='stretch'):
                try:
                    st.info(recovery.request_code(email))
                except Exception as exc: show_error(exc)
        with st.form('recovery_email_reset',border=False):
            code=st.text_input('Mã xác minh',key='recover_code',max_chars=6,autocomplete='one-time-code',placeholder='Mã gồm 6 chữ số, hiệu lực 10 phút')
            password=st.text_input('Mật khẩu mới',type='password',key='recover_new_email',autocomplete='new-password',placeholder='Tối thiểu 10 ký tự')
            confirm=st.text_input('Xác nhận mật khẩu mới',type='password',key='recover_confirm_email',autocomplete='new-password')
            if st.form_submit_button('Đặt lại mật khẩu',key='recover_reset',type='primary',width='stretch'):
                try:
                    recovery.reset_password(email,code,password,confirm)
                    recovery_success()
                except Exception as exc: show_error(exc)
    st.button('Quay lại đăng nhập',key='recovery_back',on_click=leave_recovery,width='stretch')


def leave_recovery():
    st.session_state.recovery_clear=True
    navigate('login')


def recovery_success():
    st.session_state.auth_flash='Mật khẩu đã được cập nhật thành công. Vui lòng đăng nhập bằng mật khẩu mới.'
    st.session_state.auth_drafts.pop('login_password',None)
    st.session_state.pop('login_password',None)
    leave_recovery()
    st.rerun()


def sidebar(account):
    with st.sidebar,st.container(key='chat_sidebar_shell'):
        with st.container(key='chat_sidebar_heading'):
            title,control=st.columns([5,1],vertical_alignment='center')
            with title: st.markdown('<div class="sidebar-title">'+CHAT_ICON+'<span>Trò chuyện</span></div>',unsafe_allow_html=True)
            with control: st.button('Thu gọn lịch sử',icon=':material/left_panel_close:',help='Thu gọn lịch sử',key='toggle_sidebar',on_click=toggle_sidebar)
        st.button('Cuộc trò chuyện mới',key='new_chat',icon=':material/add:',type='primary',on_click=new_chat,width='stretch')
        st.divider()
        st.markdown('### ◷ Lịch sử trò chuyện')
        with st.container(key='chat_history_list'):
            history_ui.render(account)
        with st.container(key='chat_signature'):
            st.markdown('<div class="sidebar-signature"><span>♡</span><em>Làn da đẹp là hành trình<br>yêu thương bản thân ♡</em></div>',unsafe_allow_html=True)

@st.cache_data
def suggestions():
    train,_=partitions(); selected=[]
    for term in ('niacinamide','da dầu','chống nắng','retinol','da khô','peptide','toner','chăm sóc da'):
        matches=[r for r in train if search_normalize(term) in search_normalize(r['question']) and r['id'] not in {x['id'] for x in selected}]
        if matches: selected.append(min(matches,key=lambda r:len(r['question'])))
    for row in train:
        if len(selected)>=8: break
        if row['id'] not in {r['id'] for r in selected}: selected.append(row)
    return selected[:8]

def welcome():
    with st.container(key='hero'):
        st.markdown('<div class="welcome-hero-layout"><div class="welcome-hero-copy"><div class="hello">Xin chào! ♡</div><div class="welcome-title">Chào mừng bạn đến với Skincare AI</div><div class="welcome-description">Bạn muốn tìm hiểu thành phần mỹ phẩm và cách chăm sóc da?<br>Mình hỗ trợ tra cứu từ dữ liệu hiện có.</div></div><div class="welcome-robot"><img alt="Robot skincare màu hồng" src="data:image/png;base64,'+background('robot_design_crop.png')+'"></div></div>',unsafe_allow_html=True)
    st.markdown('<div class="suggest-heading">✧ Câu hỏi gợi ý</div>',unsafe_allow_html=True)
    rows=suggestions(); icons=['eco','water_drop','light_mode','science','auto_awesome','face','water','favorite']
    with st.container(key='suggestion_grid'):
        for offset in (0,4):
            for i,col in enumerate(st.columns(4)):
                index=offset+i
                if index>=len(rows): continue
                with col,st.container(key=f'suggest_card_{index}'):
                    st.button(rows[index]['question'],key=f'suggestion_button_{index}',icon=f':material/{icons[index]}:',on_click=queue_question,args=(rows[index]['question'],),width='stretch')

def process_pending(account):
    pending=st.session_state.pop('pending_request',None)
    if not pending or pending['id'] in st.session_state.handled_requests: return
    st.session_state.handled_requests=(st.session_state.handled_requests+[pending['id']])[-100:]
    try:
        if 'engine' in st.session_state and getattr(st.session_state.engine,'revision',None)!=engine_revision():
            st.session_state.engine.close()
            del st.session_state['engine']
        if 'engine' not in st.session_state: st.session_state.engine=Search()
        question=pending['question']
        if account:
            cid=st.session_state.conversation_id
            if cid is None or cid=='legacy':
                cid=db.new_conversation(account['id'],question[:160]); st.session_state.conversation_id=cid
                routing.publish()
            history=db.conversation_history(account['id'],cid)
            with db.in_conversation(cid): result=st.session_state.engine.ask(question,user_id=account['id'],history=history[-4:])
        else:
            result=st.session_state.engine.ask(question,persist=False,history=st.session_state.guest_messages[-4:])
            from .social import greeting
            result['greeting']=greeting() if not st.session_state.guest_messages else None
            gid=st.session_state.guest_active_id
            if not gid:
                gid=str(uuid.uuid4());st.session_state.guest_active_id=gid
                st.session_state.guest_threads[gid]=dict(title=question[:160],created_at=time.time(),messages=[])
            messages=st.session_state.guest_threads[gid]['messages']
            messages.append(dict(question=question,request_id=pending['id'],**result))
            st.session_state.guest_messages=messages
            routing.publish()
        return True
    except Exception as exc: show_error(exc)

def chat_reply_text(row):
    # Present the saved message verbatim; fresh answers are formatted before save.
    body=row['answer']
    # st.text preserves every newline. Compact display only; saved answers and
    # immutable source offsets remain untouched.
    import re
    body=re.sub(r'\n[ \t]*\n+', '\n', body.replace('\r\n','\n')).strip()
    return (row.get('greeting')+'\n' if row.get('greeting') else '')+body


def main():
    initialize(); account=None
    if session_transport():return
    try:restore_login()
    except Exception as exc:show_error(exc);st.stop()
    if session_transport():return
    if st.session_state.get('user_id'):
        try: account=db.profile(st.session_state.user_id)
        except PermissionError: reset_session(); st.session_state.auth_flash='Phiên đăng nhập không còn hợp lệ.'
        except Exception as exc: show_error(exc); st.stop()
    if not guest_cache.restore(account):
        apply_style(False);st.info('Đang khôi phục và lưu hội thoại của tab…');st.stop()
    try:routing.restore(account)
    except Exception as exc:show_error(exc);st.stop()
    auth=st.session_state.ui_page in ('login','register','register_success','password_recovery')
    if st.session_state.ui_page=='admin':
        if not account or account['role']!='admin':
            apply_style(False);header(account)
            st.error('Bạn không có quyền truy cập trang quản trị.')
            st.button('Về chatbot',key='denied_back',on_click=navigate,args=('chat',));return
        from .admin_ui import shell
        try:shell(account)
        except Exception as exc:show_error(exc)
        return
    apply_style(auth)
    if auth: auth_page(); return
    header(account)
    history_ui.notifications()
    notice=st.session_state.pop('_route_notice',None)
    if notice:st.info(notice)
    cache_error=st.session_state.pop('_guest_cache_error',None)
    if cache_error:st.warning(cache_error)
    if not st.session_state.sidebar_open:
        with st.container(key='sidebar_reopen'):
            st.button('Mở lịch sử',icon=':material/left_panel_open:',help='Mở lịch sử',key='toggle_sidebar',on_click=toggle_sidebar)
    if account and account['role']=='admin':
        flash=st.session_state.pop('admin_flash',None)
        if flash:
            if flash[1]=='Đã chuyển trang.': st.toast(flash[1],duration='short')
            else: getattr(st,flash[0])(flash[1])
        confirmation.show()
    if st.session_state.sidebar_open:
        try: sidebar(account)
        except Exception as exc: show_error(exc)
    if process_pending(account): st.rerun()
    history_ui.show_dialog(account)
    try:
        if account:
            cid=st.session_state.conversation_id
            messages=db.conversation_history(account['id'],cid) if cid else []
            presentation=admin.settings(account['id'])
            if presentation['chat_title']!=admin.DEFAULT_SETTINGS['chat_title']: st.caption(presentation['chat_title'])
        else: messages=st.session_state.guest_messages
    except Exception as exc: show_error(exc); messages=[]
    if not messages:
        with st.container(key='welcome_screen'):
            welcome()
            with st.container(key='welcome_composer'):
                st.chat_input('Nhập câu hỏi về skincare…',key='chat_draft',on_submit=queue_question,max_chars=4000)
        return
    thread=str(st.session_state.get('conversation_id') or st.session_state.get('guest_active_id') or 'guest')
    st.html('<span data-chat-thread="'+html.escape(thread,quote=True)+'" style="display:none"></span>')
    with st.container(key='conversation_layout'):
        with st.container(key='chat_message_scroll'):
            for row in messages:
                with st.chat_message('user',width='content'): st.text(row['question'])
                with st.chat_message('assistant',width='content'):
                    st.text(chat_reply_text(row))
                    from .local_ollama import NOTICES
                    notice = NOTICES.get((row.get('local_presentation') or {}).get('status'))
                    if notice:
                        st.caption(notice)
                    from .source_links import display_urls
                    urls = display_urls(row.get('source_links'))
                    if urls:
                        links = ''.join(
                            f'<li><a href="{html.escape(url, quote=True)}" target="_blank" '
                            f'rel="noopener noreferrer">{html.escape(url)}</a></li>' for url in urls
                        )
                        st.html('<div class="chat-sources"><strong>Nguồn tham khảo</strong><ul>'+links+'</ul></div>')
        with st.container(key='conversation_composer'):
            st.chat_input('Nhập câu hỏi về skincare…',key='chat_draft',on_submit=queue_question,max_chars=4000)
    st.html('<script>'+(ROOT/'assets/chat_scroll.js').read_text(encoding='utf-8')+'</script>',unsafe_allow_javascript=True)
