"""Shared admin-only mode navigation; active mode is always explicit."""
import streamlit as st
from . import confirmation
from .data import ROOT


def stylesheet():
    return (ROOT/'assets/mode_switch.css').read_text(encoding='utf-8')


def render(active,management_column,chat_column):
    with management_column:
        st.button('Giao diện quản lý',icon=':material/person:',
                  key='active_management_mode' if active=='admin' else 'open_admin',
                  type='primary' if active=='admin' else 'secondary',disabled=active=='admin',
                  on_click=None if active=='admin' else confirmation.request,
                  args=() if active=='admin' else ('mode',dict(page='admin'),'Chuyển sang giao diện quản lý?'),
                  width='stretch')
    with chat_column:
        st.button('Giao diện chatbot',icon=':material/chat:',
                  key='active_chat_mode' if active=='chat' else 'admin_to_chat',
                  type='primary' if active=='chat' else 'secondary',disabled=active=='chat',
                  on_click=None if active=='chat' else confirmation.request,
                  args=() if active=='chat' else ('mode',dict(page='chat'),'Chuyển sang giao diện chatbot?'),
                  width='stretch')
