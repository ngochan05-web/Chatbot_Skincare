"""Signed guest transcripts in same-tab sessionStorage; never account data."""
import hashlib,hmac,json,os,secrets,uuid,math
import streamlit as st
import streamlit.components.v1 as components
from .data import ROOT

STORAGE_KEY='skincare_guest_tab_v1'
MAX_BYTES=4*1024*1024
bridge=components.declare_component('skincare_tab_session',path=str(ROOT/'assets/tab_session'))

@st.cache_resource
def signing_key():
    path=ROOT/'.streamlit/guest_cache_signing.key'
    path.parent.mkdir(exist_ok=True)
    try:
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as stream:stream.write(secrets.token_bytes(32))
    except FileExistsError:pass
    key=path.read_bytes()
    if len(key)!=32:raise RuntimeError('Guest cache signing key is invalid')
    return key

def pack(threads,key=None):
    payload=json.dumps(dict(version=1,owner='guest',threads=threads),ensure_ascii=False,sort_keys=True,separators=(',',':'))
    signature=hmac.new(key or signing_key(),payload.encode('utf-8'),hashlib.sha256).hexdigest()
    return json.dumps(dict(payload=payload,signature=signature),ensure_ascii=False,separators=(',',':'))

def unpack(raw,key=None):
    if raw is None:return {}
    if not isinstance(raw,str) or len(raw.encode('utf-8'))>MAX_BYTES:raise ValueError('Invalid guest snapshot')
    envelope=json.loads(raw);payload=envelope['payload'];signature=envelope['signature']
    if not isinstance(payload,str) or not isinstance(signature,str):raise ValueError('Invalid guest envelope')
    expected=hmac.new(key or signing_key(),payload.encode('utf-8'),hashlib.sha256).hexdigest()
    if not isinstance(signature,str) or not hmac.compare_digest(signature,expected):raise ValueError('Guest snapshot signature mismatch')
    data=json.loads(payload)
    if data.get('version')!=1 or data.get('owner')!='guest' or not isinstance(data.get('threads'),dict):raise ValueError('Invalid guest snapshot version')
    for cid,thread in data['threads'].items():
        if len(cid)!=36 or str(uuid.UUID(cid))!=cid:raise ValueError('Invalid guest thread')
        if not isinstance(thread,dict) or not isinstance(thread.get('title'),str) or len(thread['title'])>160:raise ValueError('Invalid guest title')
        if type(thread.get('created_at')) not in (int,float) or not math.isfinite(thread['created_at']):raise ValueError('Invalid guest time')
        if not isinstance(thread.get('messages'),list):raise ValueError('Invalid guest messages')
        if any(key in thread and type(thread[key]) is not bool for key in ('pinned','archived')):raise ValueError('Invalid guest preferences')
        for row in thread['messages']:
            if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ('question','answer')):raise ValueError('Invalid guest message')
            if len(row['question'])>4000:raise ValueError('Invalid guest question')
    return data['threads']

def restore(account):
    """Gate the page until browser hydration/save acknowledgement has finished."""
    st.session_state.setdefault('guest_threads',{})
    st.session_state.setdefault('guest_active_id',None)
    if not st.context.headers.get('Host'):return True # AppTest/CLI: memory only.
    request=st.session_state.setdefault('_guest_bridge_nonce',uuid.uuid4().hex)
    if account:op='clear';snapshot=None;revision='account'
    elif not st.session_state.get('_guest_hydrated'):op='load';snapshot=None;revision='load'
    else:
        op='save';snapshot=pack(st.session_state.guest_threads);revision=hashlib.sha256(snapshot.encode('utf-8')).hexdigest()
    with st.container(key='guest_bridge'):
        st.html('<style>.st-key-guest_bridge{display:none!important}</style>')
        value=bridge(request=request,op=op,revision=revision,snapshot=snapshot,key='guest_tab_bridge',default=None)
    if account:return True
    if not isinstance(value,dict) or value.get('request')!=request or value.get('op')!=op or value.get('revision')!=revision:return False
    if not value.get('ok'):
        st.session_state['_guest_cache_error']='Trình duyệt chưa thể lưu hội thoại trong tab này. Tải lại trang có thể làm mất hội thoại khách.'
        st.session_state['_guest_hydrated']=True
        if op=='load':st.rerun()
        return True
    if op=='load':
        try:st.session_state.guest_threads=unpack(value.get('raw'))
        except (ValueError,TypeError,KeyError):
            st.session_state.guest_threads={}
            st.session_state['_guest_cache_error']='Bản lưu hội thoại khách không còn hợp lệ. Vui lòng bắt đầu cuộc trò chuyện mới.'
        st.session_state['_guest_hydrated']=True
        # Render the save operation and receive its acknowledgement before any
        # interactive form. Otherwise the first submit switches load -> save,
        # stops the script and discards that submit (including re-login).
        st.rerun()
    return True
