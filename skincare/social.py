"""Explicit conversational rules, separate from the immutable QA corpus."""
import re
from .data import search_normalize


def greeting(full_name=None):
    name=full_name.strip() if isinstance(full_name,str) else ''
    return f'Xin chào {name or "bạn"}! 🌸'


def intent(question):
    text=search_normalize(question)
    if re.fullmatch(r'(?:cho (?:toi|minh) hoi )?(?:toi|minh|ten toi|ten minh) ten (?:la )?gi',text) or re.fullmatch(r'ten (?:cua )?(?:toi|minh) (?:la )?gi',text):
        return 'user_name'
    if re.fullmatch(r'(?:ban|ban oi) ten (?:la )?gi|ten (?:cua )?ban (?:la )?gi',text):
        return 'assistant_name'
    if re.fullmatch(r'em ten (?:la )?gi|ten em (?:la )?gi',text):
        return 'ambiguous_name'
    return None


def answer(kind,user_id=None):
    if kind=='assistant_name':
        return 'Mình là Skincare AI, trợ lý tra cứu thành phần mỹ phẩm và thông tin chăm sóc da.'
    if kind=='ambiguous_name':
        return 'Bạn muốn hỏi tên mình hay tên của bạn?'
    if user_id is None:
        return 'Mình chưa biết tên của bạn vì bạn đang sử dụng chế độ khách.'
    from . import db
    name=(db.profile(user_id).get('full_name') or '').strip()
    return f'Họ và tên bạn đã đăng ký là {name}.' if name else 'Tài khoản của bạn chưa có thông tin họ và tên.'
