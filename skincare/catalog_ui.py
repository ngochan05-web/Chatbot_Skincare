"""Read-only catalog presentation; lexical QA mentions are not catalog records."""
import html
import math
import streamlit as st
from . import admin_service as service

INGREDIENT_COLUMNS=['STT','Tên thành phần','Loại','Công dụng chính','Danh mục','Nguồn','Trạng thái','Thao tác']
PRODUCT_COLUMNS=['STT','Tên sản phẩm','Loại sản phẩm','Thương hiệu','Giá tham khảo','Trạng thái','Thao tác']


def reset_pages():
    for kind in ('ingredients','products','source'):
        st.session_state['catalog_page_'+kind]=1


def refresh():
    st.session_state['catalog_query']=''
    reset_pages()


def paged(rows,kind,size=5):
    """Independent compact navigation; counts refer to the filtered rows."""
    total=len(rows);pages=math.ceil(total/size);key='catalog_page_'+kind
    current=max(1,min(st.session_state.get(key,1),pages or 1))
    st.session_state[key]=current
    visible=rows[(current-1)*size:current*size]
    with st.container(key='catalog_pager_'+kind):
        summary,previous,label,following=st.columns([12,.35,.7,.35],vertical_alignment='center')
        a=(current-1)*size+1 if total else 0;b=min(current*size,total)
        summary.caption(f'Hiển thị {a}–{b} trong tổng {total}')
        def move(delta): st.session_state[key]=current+delta
        previous.button('‹',key=kind+'_previous',disabled=current<=1,on_click=move,args=(-1,),help='Trang trước',width='stretch')
        label.markdown(f'<div class="catalog-page-number">{current if total else 0}/{pages}</div>',unsafe_allow_html=True)
        following.button('›',key=kind+'_next',disabled=current>=pages,on_click=move,args=(1,),help='Trang sau',width='stretch')
    return visible


def empty_table(kind,title,columns,icon):
    with st.container(key='catalog_table_'+kind):
        st.html(f'<h2 class="catalog-table-title"><span class="material-symbols-rounded">{icon}</span>{html.escape(title)}</h2>')
        headers=''.join('<th>'+html.escape(c)+'</th>' for c in columns)
        noun='thành phần' if kind=='ingredients' else 'sản phẩm'
        st.markdown(f'<div class="catalog-table-scroll"><table class="catalog-table"><thead><tr>{headers}</tr></thead><tbody><tr><td colspan="{len(columns)}" class="catalog-empty">Chưa có dữ liệu {noun} có cấu trúc đã được xác minh.<br><small>Không chuyển câu hỏi hoặc thực thể khớp từ khóa thành bản ghi danh mục.</small></td></tr></tbody></table></div>',unsafe_allow_html=True)
        paged([],kind)


def render(actor):
    service.authorize(actor)
    with st.container(key='catalog_structured'):
        st.markdown('<h1 class="admin-title"><span class="material-symbols-rounded">database</span>Quản lý dữ liệu</h1>',unsafe_allow_html=True)
        metrics=[('Tổng số thành phần','database'),('Tổng số sản phẩm','science'),('Tổng số loại da','sell'),('Tổng số vấn đề da','verified_user')]
        with st.container(key='catalog_structured_metrics'):
            for i,(col,(title,icon)) in enumerate(zip(st.columns(4),metrics)):
                with col:
                    st.markdown(f'<div class="catalog-metric tone-{i}"><span class="material-symbols-rounded">{icon}</span><div><div class="catalog-metric-label">{title}</div><strong>Chưa có dữ liệu</strong></div></div>',unsafe_allow_html=True)
        with st.container(key='catalog_filters'):
            search,category,skin,refresh_col=st.columns([3,1.2,1.2,.8],vertical_alignment='bottom')
            search.text_input('Tìm thành phần, sản phẩm',key='catalog_query',placeholder='Tìm kiếm theo tên thành phần, sản phẩm…',icon=':material/search:',on_change=reset_pages,label_visibility='collapsed')
            category.selectbox('Danh mục',['Danh mục: Tất cả'],key='catalog_category',disabled=True,help='Chưa có danh mục cấu trúc được xác minh.',label_visibility='collapsed')
            skin.selectbox('Loại da',['Loại da: Tất cả'],key='catalog_skin',disabled=True,help='Chưa có nguồn phân loại da được xác minh.',label_visibility='collapsed')
            refresh_col.button('Làm mới',icon=':material/refresh:',key='catalog_refresh',on_click=refresh,width='stretch')
        empty_table('ingredients','Quản lý thành phần',INGREDIENT_COLUMNS,'database')
        empty_table('products','Quản lý sản phẩm',PRODUCT_COLUMNS,'inventory_2')
