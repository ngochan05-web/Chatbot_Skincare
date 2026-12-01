"""One admin shell and seven real-data pages; public chat stays shared."""
import base64,html,json,math,re
from collections import Counter
from datetime import datetime,timedelta,date
import pandas as pd
import streamlit as st
import altair as alt
from . import admin,db,confirmation as confirm
from . import admin_service as service
from . import mode_switch
from .data import ROOT,FILES,partitions,records,search_normalize

PAGES=['Tổng quan','Quản lý người dùng','Quản lý dữ liệu','Quản lý chatbot','Lịch sử trò chuyện','Thống kê & Báo cáo','Cài đặt hệ thống']
ICONS=['home','group','database','chat','history','monitoring','settings']

def panel():
    number=st.session_state.get('_admin_panel_count',0)
    st.session_state['_admin_panel_count']=number+1
    return st.container(key='admin_panel_'+str(number))

def title(text,icon):st.markdown(f'<h1 class="admin-title"><span class="material-symbols-rounded">{icon}</span>{html.escape(text)}</h1>',unsafe_allow_html=True)
def heading(text,icon='auto_awesome'):st.markdown(f'<h3 class="admin-panel-title"><span class="material-symbols-rounded">{icon}</span>{html.escape(text)}</h3>',unsafe_allow_html=True)

def cards(items):
    cols=st.columns(len(items),gap='medium')
    for i,(col,(label,value,icon,note)) in enumerate(zip(cols,items)):
        kind='is-number' if re.fullmatch(r'[+-]?\d+(?:[.,]\d+)?(?:\s*(?:%|ms))?',str(value)) else 'is-text'
        with col:st.markdown(f'<div class="admin-metric tone-{i%4}"><div class="metric-icon"><span class="material-symbols-rounded">{icon}</span></div><div><div class="metric-label">{html.escape(label)}</div><div class="metric-value {kind}">{html.escape(str(value))}</div><div class="metric-note">{html.escape(note)}</div></div></div>',unsafe_allow_html=True)

def filtered_period(key):
    start_key,end_key='from_'+key,'to_'+key
    def preset():
        choice=st.session_state['range_'+key]
        if choice!='Tùy chọn':
            today=service.today_vietnam()
            st.session_state[start_key]=today-timedelta(days=6 if choice=='7 ngày gần đây' else 29)
            st.session_state[end_key]=today
    def custom(): st.session_state['range_'+key]='Tùy chọn'
    today=service.today_vietnam()
    st.session_state.setdefault(start_key,today-timedelta(days=6))
    st.session_state.setdefault(end_key,today)
    with st.container(key='admin_filters_'+key):
        a,b,c=st.columns([1.2,1,1]);a.selectbox('Khoảng thời gian',['7 ngày gần đây','30 ngày gần đây','Tùy chọn'],key='range_'+key,on_change=preset)
        start=b.date_input('Từ ngày',key=start_key,on_change=custom,format='DD/MM/YYYY',min_value=date(1970,1,1),max_value=date(2100,12,31))
        end=c.date_input('Đến ngày',key=end_key,on_change=custom,format='DD/MM/YYYY',min_value=date(1970,1,1),max_value=date(2100,12,31))
    if start>end:
        st.error('Từ ngày không được lớn hơn Đến ngày. Vui lòng chọn lại khoảng thời gian.')
        st.stop()
    return service.period(7,start,end)

def page_rows(rows,key,size=7):
    total=len(rows);pages=max(1,math.ceil(total/size))
    widget='page_'+key
    if st.session_state.get(widget,1)>pages:st.session_state[widget]=1
    n=int(st.number_input('Trang',min_value=1,max_value=pages,value=1,key=widget))
    st.caption(f'Hiển thị {min((n-1)*size+1,total)}–{min(n*size,total)} / {total} bản ghi · Trang {n}/{pages}')
    return rows[(n-1)*size:n*size]

def table(rows,columns=None):
    if not rows:st.info('Không có dữ liệu trong khoảng thời gian này');return
    df=pd.DataFrame(rows)
    if columns:df=df[[k for k in columns if k in df]].rename(columns=columns)
    st.dataframe(df,hide_index=True,width='stretch',row_height=42)

def activity(rows):
    if not rows:st.info('Không có dữ liệu trong khoảng thời gian này');return
    days={}
    for r in rows:
        k=r['created_at'].date();days.setdefault(k,dict(day=k,questions=0,users=set()));days[k]['questions']+=1;days[k]['users'].add(r['user_id'])
    data=pd.DataFrame([{'Ngày':r['day'],'Lượt hỏi':r['questions'],'Người dùng hoạt động':len(r['users'])} for r in days.values()]).melt('Ngày',var_name='Chỉ số',value_name='Số lượng')
    chart=alt.Chart(data).mark_line(point=True,strokeWidth=3).encode(x=alt.X('Ngày:T',title='Ngày'),y=alt.Y('Số lượng:Q',title='Số lượng',axis=alt.Axis(tickMinStep=1)),color=alt.Color('Chỉ số:N',scale=alt.Scale(range=['#ff48aa','#76caff'])),tooltip=['Ngày:T','Chỉ số:N','Số lượng:Q']).properties(height=220)
    st.altair_chart(chart,width='stretch')

def popular(rows):
    from .rules import entities
    counts=Counter()
    for r in rows:counts.update({term for kind,term in entities(r['question']) if kind in ('topic','ingredient','skin')} or {'Chưa phân loại bằng luật'})
    if not counts:st.info('Chưa có dữ liệu chủ đề.');return
    for i,(term,n) in enumerate(counts.most_common(5),1):
        st.markdown(f'<div class="admin-topic"><b>{i}</b><span>{html.escape(term)}</span><strong>{n} lượt</strong></div>',unsafe_allow_html=True);st.progress(n/max(1,len(rows)))
    st.caption('Luật từ khóa trên câu hỏi thực. Một lượt có thể thuộc nhiều chủ đề; không phải phân loại y khoa.')

def overview(actor,account):
    today=service.today_vietnam()
    if st.session_state.get('from_overview',today-timedelta(days=6))>st.session_state.get('to_overview',today):
        filtered_period('overview')
        return
    start,end=service.period(7,st.session_state.get('from_overview',today-timedelta(days=6)),st.session_state.get('to_overview',today))
    info=service.overview(actor,start,end);rows=info['rows'];train,test=partitions()
    with st.container(key='admin_welcome'):
        text,art=st.columns([1.7,1])
        with text:st.markdown('<div class="admin-welcome-badge">✧ Chào mừng trở lại!</div><h2>Xin chào '+html.escape(account.get('full_name') or 'Admin')+'! ♡</h2><p>Bạn đang ở giao diện quản lý hệ thống Skincare AI.<br>Hãy chọn chức năng bên trái để bắt đầu quản lý và theo dõi hiệu quả<br>của chatbot nhé!</p>',unsafe_allow_html=True)
        with art:
            hero=ROOT/'assets/admin_welcome_robot.png'
            st.image(str(hero if hero.exists() else ROOT/'assets/robot_design_crop.png'),width='stretch')
            st.markdown('<div class="admin-hero-signature">Skincare AI<br>Luôn đồng hành<br>cùng bạn và làn da của bạn ♡</div>',unsafe_allow_html=True)
    with st.container(key='admin_metrics_row'):
        cards([('Tổng người dùng',len(info['accounts']),'group','Tài khoản thực trong MySQL'),('Tổng cuộc trò chuyện',info['conversations'],'chat','Trong khoảng thời gian đã chọn'),('Dữ liệu mỹ phẩm',len(train)+len(test),'database',f'{len(train)} tra cứu · {len(test)} kiểm thử'),('Câu hỏi đã xử lý',len(rows),'neurology','Trong khoảng thời gian đã chọn')])
    left,right=st.columns([1.35,1])
    with left,panel():
        label,filters=st.columns([2,1])
        with label:heading('Hoạt động hệ thống','monitoring')
        with filters:
            with st.popover(st.session_state.get('range_overview','7 ngày gần đây'),width='stretch'):
                filtered_period('overview')
        activity(rows)
    with right,panel():heading('Chủ đề phổ biến','local_fire_department');popular(rows)

def edit_field(label,key,value):
    if key not in st.session_state:st.session_state[key]=value
    confirm.track(key,value);return st.text_input(label,key=key)

def users_page(actor):
    title('Quản lý người dùng','group');rows=service.user_rows(actor);now=datetime.now()
    new=[r for r in rows if r['created_at'] and r['created_at'].year==now.year and r['created_at'].month==now.month]
    cards([('Tổng người dùng',len(rows),'group','Tài khoản thực'),('Người dùng thường',sum(r['role']=='user' for r in rows),'person','Vai trò user'),('Người dùng admin',sum(r['role']=='admin' for r in rows),'verified_user','Bao gồm trạng thái khóa'),('Đăng ký tháng này',len(new),'calendar_month','Tài khoản cũ chưa rõ ngày không tính')])
    with panel():
        a,b,c=st.columns([2,1,1]);query=a.text_input('Tìm theo tên, email hoặc tên đăng nhập',key='users_search');role=b.selectbox('Vai trò',['Tất cả','user','admin'],key='users_role');status=c.selectbox('Trạng thái',['Tất cả','Hoạt động','Đã khóa'],key='users_active')
        found=[r for r in rows if query.casefold() in ' '.join(str(r.get(k) or '') for k in ('username','full_name','email')).casefold() and (role=='Tất cả' or r['role']==role) and (status=='Tất cả' or bool(r['is_active'])==(status=='Hoạt động'))]
        visible=page_rows(found,'users');table(visible,{'id':'ID','full_name':'Họ tên','username':'Tên đăng nhập','email':'Email','role':'Vai trò','created_at':'Ngày đăng ký','is_active':'Hoạt động','messages':'Lượt hỏi'})
        if visible:
            target=st.selectbox('Xem chi tiết tài khoản',[r['id'] for r in visible],format_func=lambda v:next(r['username'] for r in visible if r['id']==v),key='user_target');row=next(r for r in visible if r['id']==target)
            with st.expander('Thông tin và quyền tài khoản',expanded=True):
                a,b=st.columns(2);prefix='user_edit_'+str(target)
                with a:name=edit_field('Họ và tên',prefix+'_name',row['full_name'] or row['username'])
                with b:email=edit_field('Email',prefix+'_email',row['email'] or '')
                confirm.track(prefix+'_role',row['role']);confirm.track(prefix+'_active',bool(row['is_active']));a,b=st.columns(2)
                role=a.selectbox('Quyền',['user','admin'],index=['user','admin'].index(row['role']),key=prefix+'_role');active=b.checkbox('Cho phép đăng nhập',value=bool(row['is_active']),key=prefix+'_active')
                if st.button('Lưu thông tin và quyền',key='save_user',type='primary'):
                    confirm.request('profile',dict(target=target,name=name,email=email,role=role,active=active),f'Cập nhật tài khoản {row["username"]}: họ tên “{name}”, email “{email}”, quyền {role}, trạng thái '+('hoạt động' if active else 'khóa')+'?');st.rerun()
    with panel():heading('Chương trình khuyến mãi','redeem');st.info('Chưa có nguồn dữ liệu và chức năng khuyến mãi. Không tạo nội dung minh họa.')

def data_page(actor):
    with st.container(key='data_workspace'):
        from . import catalog_ui
        service.authorize(actor)
        train,test=partitions()
        with st.container(key='data_catalog'):
            title('Quản lý dữ liệu','database')
            with st.container(key='catalog_metrics'):
                metrics=[('Tổng cặp hỏi–đáp',len(train)+len(test)),('Dùng cho chatbot',len(train)),('Kiểm thử giữ riêng',len(test)),('Tệp nguồn',len(FILES))]
                for i,(col,(label,value)) in enumerate(zip(st.columns(4),metrics)):
                    with col:st.html(f'<div class="catalog-metric tone-{i}"><div><div class="catalog-metric-label">{label}</div><strong>{value}</strong></div></div>')
        knowledge,catalog=st.tabs(['Kho câu hỏi – câu trả lời','Danh mục thành phần / sản phẩm'])
        with knowledge,st.container(key='data_source_scroll'):
            source_dataset(actor)
        with catalog,st.container(key='data_structured_scroll'):
            catalog_ui.render(actor)

def source_dataset(actor):
    from .catalog_ui import paged,reset_pages
    train,test=partitions();all_rows=records()
    st.caption(f'{len(all_rows)} bản ghi hỏi–đáp · {len(train)} phục vụ tra cứu · {len(test)} giữ ngoài kiểm thử · {len(FILES)} tệp nguồn')
    st.caption('Kết nối trực tiếp kho hỏi–đáp đang dùng của ứng dụng. Chỉ 520 bản ghi tra cứu được dùng để trả lời; 140 bản ghi kiểm thử được giữ riêng.')
    with panel():
        a,b=st.columns([2,1]);query=search_normalize(a.text_input('Tìm câu hỏi hoặc câu trả lời',key='qa_search',on_change=reset_pages));selected=b.selectbox('Phạm vi',['Nguồn gốc','Tra cứu','Kiểm thử'],key='qa_scope',on_change=reset_pages);rows={'Tra cứu':train,'Nguồn gốc':all_rows,'Kiểm thử':test}[selected]
        if selected=='Kiểm thử':st.warning('Chỉ xem để đối chiếu. Không dùng nội dung kiểm thử để chỉnh luật, ngưỡng hoặc kho tri thức.')
        found=[r for r in rows if query in search_normalize(r['question']+' '+r['answer'])];visible=paged(found,'source');table(visible,{'question':'Câu hỏi nguyên văn'})
        if visible:
            sid=st.selectbox('Xem bản ghi',[r['id'] for r in visible],format_func=lambda v:next(r['question'] for r in visible if r['id']==v),key='qa_detail');row=next(r for r in visible if r['id']==sid)
            with st.expander('Câu hỏi và câu trả lời nguyên văn',expanded=True):st.text(row['question']);st.text(row['answer']);st.caption(row['id'])
            if selected=='Tra cứu':
                initial=service.note(actor,sid)
                note=st.text_area('Ghi chú quản trị riêng (không dùng làm tri thức)',value=initial,key='qa_note_'+str(sid),max_chars=2000);confirm.track('qa_note_'+str(sid),initial)
                if st.button('Lưu ghi chú',key='admin_data_source_save_note_'+str(sid)):confirm.request('note',dict(source_id=sid,note=note),'Lưu ghi chú riêng cho ID '+str(sid)+'? Không thay đổi câu hỏi hoặc câu trả lời.');st.rerun()
        if st.button('Kiểm tra tính toàn vẹn',icon=':material/verified:',key='admin_data_source_integrity'):
            with st.container(key='admin_data_source_integrity_result',height=220,border=False):
                try:
                    report=service.integrity(actor)
                    st.success('SHA-256 nguồn giữ nguyên; manifest hợp lệ.')
                    st.json(report,expanded=False)
                except Exception as exc:
                    st.error(db.safe_error(exc))

def current_config():
    from .search import PARAMS,policy_hashes
    return service.runtime_config() or dict(version='frozen',params=dict(PARAMS),policy_hashes=policy_hashes(),evaluation_status='Chưa có nhãn đánh giá độ phù hợp')

def chatbot_page(actor):
    with st.container(key='chatbot_management'):
        title('Quản lý chatbot','chat');train,test=partitions();config=current_config()
        with st.container(key='chatbot_management_metrics'):
            cards([('Cặp hỏi–đáp tra cứu',len(train),'database','TF-IDF + từ khóa + Neo4j'),('Cặp giữ ngoài',len(test),'science','Không dùng để chỉnh tham số'),('Phiên bản',config['version'][:8],'tune','Ghi lại khi áp dụng'),('Đánh giá nội dung','Chưa có nhãn','fact_check','Không báo độ chính xác giả')])
        with st.container(key='chatbot_management_panels'):
            left,right=st.columns(2)
            with left:
                with st.container(key='chatbot_config_panel'):
                    heading('Cấu hình tìm kiếm','settings')
                    with st.container(key='chatbot_config_panel_body'):
                        st.caption('Không dùng LLM hoặc embedding. Câu trả lời được tổ chức bằng quy tắc từ 520 bản ghi, kèm căn cứ nội bộ cho từng ý.')
                        labels={'threshold':'Ngưỡng điểm xếp hạng','min_cosine':'Cosine tối thiểu','min_margin':'Khoảng cách tối thiểu','tfidf_weight':'Trọng số TF-IDF','keyword_weight':'Trọng số từ khóa','graph_weight':'Trọng số Neo4j'};values={}
                        for k,label in labels.items():
                            key='config_'+config['version']+'_'+k;confirm.track(key,float(config['params'][k]));values[k]=st.number_input(label,min_value=0.,max_value=1.,value=float(config['params'][k]),step=.01,key=key)
                        st.info('Cơ chế từ chối luôn bật. Tham số mới chưa được đánh giá; không gắn kết quả cũ cho cấu hình mới. Chỉ hiệu chỉnh bằng chia nội bộ 520.')
                        if st.button('Áp dụng cấu hình',key='apply_params',type='primary'):
                            service.validate_params(values);confirm.request('params',values,'Áp dụng cấu hình tìm kiếm mới: '+', '.join(f'{labels[k]}={v:g}' for k,v in values.items())+'? Tạo phiên bản mới và đánh dấu chưa đánh giá.');st.rerun()
            with right:
                with st.container(key='chatbot_knowledge_panel'):
                    heading('Kho tri thức và kết nối','menu_book')
                    with st.container(key='chatbot_knowledge_panel_body'):
                        st.write(f'{len(train)} cặp hỏi–đáp xây dựng; {len(test)} cặp kiểm thử giữ riêng.')
                        if st.button('Kiểm tra kho Neo4j',key='graph_check'):
                            g=service.graph_status(actor);st.success(f'Neo4j: {g["count"]} ID khớp tập xây dựng, không có ID kiểm thử.');st.write({'Quan hệ MENTIONS':g['mention_count'],'Thực thể theo luật':g['entity_count']})
                        from .search import policy_hashes
                        path=ROOT/'reports'/config.get('internal_report','internal_validation.json')
                        if path.exists():
                            report=json.loads(path.read_text(encoding='utf-8'));st.write('Chia nội bộ: '+str(len(report.get('folds',[])))+' lượt; chỉ dùng 520 bản ghi.')
                            same=report.get('policy_hashes')==policy_hashes() and config['params'] in report.get('candidates',[])
                            st.warning('Báo cáo cần chạy lại cho mã/cấu hình hiện tại.' if not same else 'Chưa có nhãn chấm thủ công; tỷ lệ trả lời không phải độ chính xác.')
                            table(report.get('coverage',[]),{'configuration':'Cấu hình thử','answered':'Số được trả lời','total':'Số câu nội bộ'})
                        st.caption('Báo cáo cũ chỉ là lưu trữ; không khẳng định áp dụng cho phiên bản mới.')
                        saved=ROOT/'reports/evaluation_summary.json'
                        if saved.exists():
                            with st.expander('Báo cáo tập giữ ngoài đã lưu'):
                                summary=json.loads(saved.read_text(encoding='utf-8'))
                                st.warning('Bản đánh giá lưu trữ, không tự gắn cho cấu hình hiện tại. Đã trả lời hoặc khớp chuỗi không phải độ chính xác nội dung.')
                                st.write({label:summary.get(key,'Chưa có dữ liệu') for label,key in [('Số câu đo','total'),('Số đã trả lời','answered'),('Số từ chối','rejected'),('Số khớp nguyên văn đáp án chuẩn','exact_answer_match_count')]})
                                st.caption(summary.get('protocol','Chưa có thông tin quy trình cho phiên bản hiện tại.'))
                                if (ROOT/'reports/evaluation.csv').exists():st.download_button('Tải bảng đã đo để chấm thủ công',(ROOT/'reports/evaluation.csv').read_bytes(),file_name='danh_gia_luu_tru.csv',mime='text/csv',key='download_evaluation')
        with st.container(key='chatbot_audit_panel'):
            heading('Nhật ký cấu hình và thao tác','history')
            with st.container(key='chatbot_audit_panel_body'):
                table(admin.audit_log(actor))


def history_page(actor):
    title('Lịch sử trò chuyện','history');start,end=filtered_period('history');a,b,c=st.columns([2,1,1]);query=a.text_input('Tìm câu hỏi, câu trả lời hoặc tài khoản',key='history_query');status=b.selectbox('Trạng thái',['Tất cả','answered','refused','clarification','legacy'],key='history_status');users=service.user_rows(actor)
    uid=c.selectbox('Tài khoản',[None]+[r['id'] for r in users],format_func=lambda x:'Tất cả' if x is None else next(r['username'] for r in users if r['id']==x),key='history_user')
    rows=service.filtered_messages(actor,start,end,None if status=='Tất cả' else status,query,uid);answered=sum(r['status']=='answered' for r in rows);times=[r['latency_ms'] for r in rows if r['latency_ms'] is not None];cids={(r['conversation_id'] or 'legacy_'+str(r['user_id'])) for r in rows}
    cards([('Nhóm hội thoại có lượt hỏi',len(cids),'forum','Lịch sử cũ nhóm theo tài khoản'),('Lượt hỏi phù hợp bộ lọc',len(rows),'chat','Đơn vị: lượt hỏi'),('Tỷ lệ đã trả lời',f'{answered/len(rows):.1%}' if rows else 'Chưa có dữ liệu','done_all','Không phải độ chính xác'),('Thời gian xử lý TB',f'{sum(times)/len(times):.0f} ms' if times else 'Chưa có dữ liệu','schedule',f'{len(times)} lượt có đo thời gian')])
    left,right=st.columns([1.45,1])
    with left,panel():
        visible=page_rows(rows,'messages');table(visible,{'id':'ID lượt','created_at':'Thời gian','username':'Tài khoản','question':'Câu hỏi','status':'Trạng thái'})
        if visible:selected=st.selectbox('Xem đầy đủ cuộc hội thoại',[r['id'] for r in visible],key='history_detail')
        st.download_button('Xuất đúng bộ lọc CSV',pd.DataFrame(rows).to_csv(index=False).encode('utf-8-sig'),file_name='lich_su_da_loc.csv',mime='text/csv',key='export_history')
    with right,panel():
        heading('Chi tiết cuộc trò chuyện','chat')
        if visible:
            row=next(r for r in visible if r['id']==selected);st.caption('Tài khoản: '+row['username']+' · Nhóm: '+str(row['conversation_id'] or 'Lịch sử cũ'))
            for turn in service.full_conversation(actor,row['conversation_id'],row['user_id']):
                st.markdown('**Người dùng**');st.text(turn['question']);st.markdown('**Chatbot**');st.text(turn['answer'])
                with st.expander('Đối chiếu nội bộ · lượt '+str(turn['id'])):
                    st.write({k:turn[k] for k in ('created_at','status','reason','source_id','score','latency_ms','config_version')})
                    if turn.get('evidence_json'):st.json(json.loads(turn['evidence_json']),expanded=False)
        else:st.info('Chọn một lượt hỏi để xem toàn bộ cuộc hội thoại.')

def reports_page(actor):
    title('Thống kê & Báo cáo','monitoring');start,end=filtered_period('reports');info=service.overview(actor,start,end);rows=info['rows'];previous=info['previous'];times=[r['latency_ms'] for r in rows if r['latency_ms'] is not None];answered=sum(r['status']=='answered' for r in rows)
    growth=f'{(len(rows)-len(previous))/len(previous):+.1%} so với kỳ liền trước' if previous else 'Chưa đủ dữ liệu so sánh'
    with st.container(key='reports_metrics'):
        cards([('Tổng số lượt hỏi',len(rows),'chat',growth),('Tỷ lệ đã trả lời',f'{answered/len(rows):.1%}' if rows else 'Chưa có dữ liệu','done_all','Không đồng nghĩa trả lời đúng'),('Thời gian xử lý TB',f'{sum(times)/len(times):.0f} ms' if times else 'Chưa có dữ liệu','schedule',f'{len(times)} lượt được đo')])
    left,right=st.columns(2)
    with left,panel():heading('Xu hướng hoạt động','monitoring');activity(rows)
    with right,panel():
        heading('Phân bố trạng thái xử lý','pie_chart');counts=Counter(r['status'] for r in rows)
        if counts:
            data=pd.DataFrame([{'Trạng thái':k,'Lượt hỏi':v} for k,v in counts.items()]);chart=alt.Chart(data).mark_arc(innerRadius=65).encode(theta='Lượt hỏi:Q',color=alt.Color('Trạng thái:N',scale=alt.Scale(range=['#ff71c8','#b699ff','#80d2ff','#a6eacc'])),tooltip=['Trạng thái:N','Lượt hỏi:Q']).properties(height=230);st.altair_chart(chart,width='stretch')
        else:st.info('Chưa có dữ liệu trạng thái.')
    with left,panel():heading('Câu hỏi thường gặp trong lịch sử','star');table([{'question':q,'count':n} for q,n in Counter(r['question'] for r in rows).most_common(10)],{'question':'Câu hỏi nguyên văn','count':'Lượt hỏi'})
    with right,panel():heading('Chủ đề theo luật','local_fire_department');popular(rows)
    st.caption('Khách chỉ lưu phiên, không nằm trong thống kê MySQL. Chưa có đánh giá nội dung đã chấm nên không hiển thị độ chính xác.')

def settings_page(actor,account):
    title('Cài đặt hệ thống','settings');a,b,c=st.columns(3)
    with a,panel():
        heading('Cài đặt chung','settings');current=admin.settings(actor);name=edit_field('Tiêu đề chatbot','admin_chat_title',current['chat_title']);confirm.track('admin_history_size',current['history_page_size']);size=int(st.number_input('Lượt lịch sử mỗi trang',min_value=10,max_value=200,value=current['history_page_size'],key='admin_history_size'));st.write('Ngôn ngữ: Tiếng Việt');st.write('Giao diện: Hồng pastel')
        if st.button('Lưu cài đặt',key='save_presentation',type='primary'):confirm.request('presentation',dict(chat_title=name,history_page_size=size,show_scores=False),f'Lưu tiêu đề “{name}” và {size} lượt lịch sử mỗi trang? Nguồn và điểm vẫn ẩn trong chatbot.');st.rerun()
    with b,panel():
        heading('Cơ sở dữ liệu','database');st.write('Nguồn: JSON / Excel bất biến');st.caption('Kết nối đọc từ .env; không hiển thị mật khẩu.')
        if st.button('Kiểm tra kết nối',key='check_connections'):
            from scripts.check_connections import check
            for key,value in check().items():
                if value['ok']:st.success(key.upper()+': truy vấn thành công')
                else:st.error(key.upper()+': '+value['detail'])
        if st.button('Kiểm tra SHA-256 và phép chia',key='settings_integrity'):st.json(service.integrity(actor))
        st.info('Sao lưu/khôi phục chưa triển khai; không có nút thao tác giả.')
    with c,panel():
        heading('Thông tin tài khoản','person');st.write('Tên đăng nhập: '+account['username']);st.write('Vai trò: Quản trị viên');name=edit_field('Họ và tên','admin_self_name',account['full_name'] or account['username']);email=edit_field('Email','admin_self_email',account['email'] or '')
        if st.button('Lưu thông tin',key='save_self'):confirm.request('profile',dict(target=actor,name=name,email=email,role='admin',active=True),f'Cập nhật họ tên “{name}” và email “{email}” của tài khoản {account["username"]}?');st.rerun()
    a,b=st.columns(2)
    with a,panel():
        heading('Đổi mật khẩu','lock')
        epoch=str(st.session_state.get('admin_password_epoch',0))
        with st.form('admin_password_form_'+epoch,enter_to_submit=False,border=False):
            current=st.text_input('Mật khẩu hiện tại',type='password',key='admin_pw_current_'+epoch);new=st.text_input('Mật khẩu mới',type='password',key='admin_pw_new_'+epoch);repeated=st.text_input('Xác nhận mật khẩu mới',type='password',key='admin_pw_confirm_'+epoch);st.caption('Ít nhất 10 ký tự. Mật khẩu được gửi cùng lúc khi bấm nút bên dưới.')
            submitted=st.form_submit_button('Đổi mật khẩu',key='change_password',type='primary')
        for k in ('admin_pw_current_','admin_pw_new_','admin_pw_confirm_'):confirm.track(k+epoch,'')
        if submitted:
            if new!=repeated or len(new)<10:st.error('Mật khẩu mới ít nhất 10 ký tự và xác nhận phải khớp.')
            else:confirm.request('password',dict(current=current,new=new,confirmation=repeated),'Đổi mật khẩu cho tài khoản đang đăng nhập? Mật khẩu không hiển thị trong xác nhận hoặc nhật ký.');st.rerun()
    with b,panel():heading('Bảo mật và phiên làm việc','verified_user');st.write('Kiểm tra quyền ở backend trong từng thao tác. Không tự học từ lịch sử. Không cho tắt cơ chế từ chối.');st.write('Ngày đăng ký cũ và thời gian phản hồi chưa được ghi nhận hiển thị trống, không điền hồi tố.');st.caption('Chưa có hệ thống thông báo hoặc thời hạn phiên cấu hình được; không hiển thị công tắc giả.')

def shell(account):
    service.authorize(account['id']);page=st.session_state.setdefault('admin_page',PAGES[0]);collapsed=st.session_state.setdefault('admin_collapsed',False)
    css=(ROOT/'assets/admin.css').read_text(encoding='utf-8');art=base64.b64encode((ROOT/'assets/admin_background.webp').read_bytes()).decode();css+='[data-testid="stApp"]{--admin-art:url("data:image/webp;base64,'+art+'");--admin-sidebar:'+('76px' if collapsed else '332px')+'}'
    css+='@media(min-width:1100px) and (max-width:1600px) and (min-resolution:1.2dppx){[data-testid="stApp"]{--admin-sidebar:'+('76px' if collapsed else '272px')+'}}'
    if page==PAGES[2]:css+='\n'+(ROOT/'assets/catalog.css').read_text(encoding='utf-8')
    st.markdown('<style>'+css+'\n'+mode_switch.stylesheet()+'</style>',unsafe_allow_html=True)
    with st.container(key='admin_header'):
        left,right=st.columns([1,.45])
        with left:
            mode,chat=st.columns(2)
            mode_switch.render('admin',mode,chat)
        with right:
            with st.popover(account.get('full_name') or account['username'],icon=':material/account_circle:',width='stretch'):
                st.caption('Quản trị viên · '+account['username']);st.button('Tài khoản & mật khẩu',key='account_settings',on_click=confirm.request,args=('admin_page',dict(page=PAGES[6]),'Chuyển đến cài đặt tài khoản?'));st.button('Đăng xuất',key='logout',on_click=confirm.request,args=('logout',{},'Bạn có chắc muốn đăng xuất?'))
    with st.sidebar:
        with st.container(key='admin_sidebar_title'):
            text,button=st.columns([1,1] if collapsed else [5,1])
            if not collapsed:text.markdown('**QUẢN TRỊ**')
            def toggle():st.session_state.admin_collapsed=not st.session_state.admin_collapsed
            button.button('Mở menu' if collapsed else 'Thu gọn menu',icon=':material/left_panel_open:' if collapsed else ':material/left_panel_close:',key='admin_toggle',help='Mở menu quản trị' if collapsed else 'Thu gọn menu quản trị',on_click=toggle)
        with st.container(key='admin_navigation'):
            for i,label in enumerate(PAGES):st.button(' ' if collapsed else label,icon=f':material/{ICONS[i]}:',key='admin_nav_'+str(i),help=label if collapsed else None,type='primary' if label==page else 'secondary',on_click=confirm.request,args=('admin_page',dict(page=label),'Chuyển đến '+label+'?'),width='stretch')
        if not collapsed:
            with st.container(key='admin_sidebar_footer'):
                st.markdown('<div class="admin-footer"><div class="admin-footer-title"><span aria-hidden="true">🛡️</span><strong>Hệ thống quản trị</strong></div><div class="admin-footer-description">Skincare AI · Python / Streamlit<br>TF-IDF · LangChain · MySQL · Neo4j</div></div>',unsafe_allow_html=True)
        else:
            with st.container(key='admin_sidebar_footer'):
                st.button('🛡️',key='admin_footer_icon',help='Hệ thống quản trị · Skincare AI',disabled=False)
    flash=st.session_state.pop('admin_flash',None)
    if flash:
        if flash[1]=='Đã chuyển trang.':st.toast(flash[1])
        else:getattr(st,flash[0])(flash[1])
    confirm.show()
    with st.container(key='admin_content'):
        try:render(account['id'],page,account)
        except Exception as exc:st.error(str(exc) if isinstance(exc,ValueError) else db.safe_error(exc))

def render(actor,page,account=None):
    service.authorize(actor);account=account or db.profile(actor)
    st.session_state['_admin_panel_count']=0
    {'Tổng quan':lambda:overview(actor,account),'Quản lý người dùng':lambda:users_page(actor),'Quản lý dữ liệu':lambda:data_page(actor),'Quản lý chatbot':lambda:chatbot_page(actor),'Lịch sử trò chuyện':lambda:history_page(actor),'Thống kê & Báo cáo':lambda:reports_page(actor),'Cài đặt hệ thống':lambda:settings_page(actor,account)}[page]()
