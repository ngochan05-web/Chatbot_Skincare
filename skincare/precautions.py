"""Retrieve precautionary answer passages from the loaded training rows only.

Questions about combining products and an explicit symptom need advice that
actually covers both, not a nearby question about unrelated product ordering.
"""
import re
from .data import search_normalize as normalize
from .relevance import evidence_reason
from .scope import unsupported_terms

INTRO='Về việc dùng nhiều sản phẩm cùng lúc, dữ liệu hiện có lưu ý:'
LIMIT='Đây là lưu ý chung trong nguồn, chưa phải đánh giá riêng cho từng sản phẩm hoặc toàn bộ tình trạng bạn nêu.'
SYMPTOMS=('kich ung','cham chich','do rat','bong troc','di ung')
PRODUCT=r'\b(?:serum|kem|toner|sua rua mat|san pham|my pham|hoat chat)\b'
MULTI=r'\bnhieu (?:loai )?(?:san pham|serum|hoat chat|kem|toner|my pham|sua rua mat)\b'
TOGETHER=r'\b(?:cung luc|cung mot luc|dong thoi|boi chong|ket hop|phoi hop)\b'

def requirements(query):
    if not (re.search(PRODUCT,query) and re.search(MULTI,query) and re.search(TOGETHER,query)):return []
    # A negated condition is not a positive symptom.
    positive=re.sub(r'\b(?:khong|chua)(?: bi| con| thay)?\s+(?:'+ '|'.join(SYMPTOMS)+r')\b','',query)
    if not re.search(r'\b(?:co nen|co duoc|nen|duoc khong|co sao|an toan)\b',query):return []
    return [term for term in SYMPTOMS if re.search(r'\b'+term+r'\b',positive)]

def select(state,model):
    symptoms=requirements(state['normalized'])
    if not symptoms or state['scope_info']['scope']!='skincare':return None
    eligible=[];p=model['params']
    for item in state.get('answer_passages',[]):
        row=item['row']
        if evidence_reason(state,row,check_facets=False) or unsupported_terms(state['question'],model,row):continue
        # A serum query cannot be satisfied by a catalogue/precaution about a
        # different product or a named ingredient absent from the question.
        explicit=[term for term in ('serum','toner','sua rua mat') if re.search(r'\b'+term+r'\b',state['normalized'])]
        if any(not re.search(r'\b'+term+r'\b',normalize(row['question'])) for term in explicit):continue
        avoid=[];stop=[]
        for part in item['parts']:
            n=normalize(part['text'])
            if part['cosine']<p['min_cosine']:continue
            if re.match(r'^(?:tranh|khong nen|han che)\b',n) and re.search(MULTI,n) and re.search(TOGETHER,n):avoid.append(part)
            if re.match(r'^(?:ngung|tam ngung) su dung\b',n) and any(re.search(r'\b'+s+r'\b',n) for s in symptoms):stop.append(part)
        if not avoid or not stop:continue
        chosen=[max(avoid,key=lambda x:x['score']),max(stop,key=lambda x:x['score'])]
        score=max(part['score'] for part in chosen)
        if score<p['threshold']:continue
        eligible.append(dict(row=row,parts=chosen,score=score))
    eligible.sort(key=lambda c:(-c['score'],c['row']['id']))
    if not eligible:return None
    if len(eligible)>1 and eligible[0]['score']-eligible[1]['score']<p['min_margin']:
        if [normalize(s['text']) for s in eligible[0]['parts']]!=[normalize(s['text']) for s in eligible[1]['parts']]:return None
    chosen=eligible[0];row=chosen['row']
    claims=[dict(text=part['text'],sources=[dict(source_id=row['id'],start=part['start'],end=part['end'])],facets=['usage','adverse']) for part in chosen['parts']]
    return dict(answer=INTRO+'\n'+'\n'.join(c['text'] for c in claims)+'\n\n'+LIMIT,
                claims=claims,source_id=row['id'],source_ids=[row['id']],source_answers=[dict(id=row['id'],question=row['question'],answer=row['answer'])],
                score=chosen['score'],accepted=False,status='answered',reason='grounded_precaution_partial',
                candidate_id=row['id'],relevance_reason='answer_passages_cover_combination_and_symptom',
                evidence_components=[dict(start=part['start'],end=part['end'],cosine=part['cosine'],score=part['score']) for part in chosen['parts']],
                coverage='general_precautions_only',requested_facets=['usage','adverse'],supported_facets=['usage','adverse'],missing_facets=[])
