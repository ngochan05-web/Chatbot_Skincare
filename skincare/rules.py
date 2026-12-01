import re
from .data import search_normalize

# Literal lexical mentions only; these are not medical relationship assertions.
LEXICON = {
 'ingredient': ['niacinamide','retinol','retinoid','vitamin c','aha','bha','salicylic acid','hyaluronic acid','ceramide','benzoyl peroxide','tretinoin','glycerin'],
 'skin': ['da dầu','da khô','da nhạy cảm','da hỗn hợp','da thường'],
 'topic': ['chống nắng','dưỡng ẩm','làm sạch','tẩy trang','mụn','tẩy tế bào chết','lão hóa'],
}

def entities(text):
    n = search_normalize(text)
    return [(kind, term) for kind, terms in LEXICON.items() for term in terms if re.search(r'(?<!\w)'+re.escape(search_normalize(term))+r'(?!\w)', n)]

def intent(text):
    n = search_normalize(text)
    if re.fullmatch(r'(xin chao|chao|hello|hi|chao ban)', n): return 'greeting'
    if n in ('huong dan','tro giup','help'): return 'help'
    return 'lookup'
