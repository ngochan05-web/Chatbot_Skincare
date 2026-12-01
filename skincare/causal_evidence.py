"""Bounded causal excerpts from fitting sources; never infer causes from prevention."""
import re
from .exact import question_key
from .data import search_normalize as n

INTRO='Dữ liệu hiện có nêu một tình huống liên quan:'
LIMIT='Đây là một tình huống được nêu trong nguồn, chưa đủ để giải thích đầy đủ câu hỏi hiện tại.'
PERSONAL_LIMIT='Thông tin này giải thích tình huống trong nguồn; chưa đủ căn cứ để xác định nguyên nhân cụ thể của bạn.'

def scoped_intro(row):
    return 'Nguồn giải thích tình huống “'+row['question']+'”.'

def usage_event(question):
    """Recognize explanatory use→event questions, never diagnostic requests."""
    from .lexical_constraints import canonical,STOP
    text=canonical(question)
    if not re.match(r'^(?:tai sao|vi sao)\b',text):return None
    if re.search(r'\b(?:khong|chua|chang|chan doan|ke don)\b',text):return None
    if not re.search(r'\b(?:dung|su dung|boi|thoa)\b.+\b(?:bi|noi|xuat hien)\b',text):return None
    # Keep all content words/qualifiers; only remove question scaffolding.
    grammar=STOP|{'su','thay','mat'}
    return {w for w in text.split() if w not in grammar}

def usage_source(state,model):
    """A narrower immutable QA can supply scoped information, not a diagnosis.

    Only the measured best candidate is considered. No promotion after a failed
    gate, no lowered thresholds and no erasure of source conditions.
    """
    wanted=usage_event(state['question'])
    ranked=state.get('ranked',[])
    if not wanted or not ranked or state['scope_info']['scope']!='skincare':return None
    candidate=ranked[0];row=candidate['row'];p=model['params']
    if candidate['score']<p['threshold'] or candidate['cosine']<p['min_cosine'] or state.get('margin',0)<p.get('min_margin',.04):return None
    source=usage_event(row['question'])
    if not source or not wanted<=source:return None
    from .excel_language import constraint_reason
    from .lexical_constraints import missing
    from .scope import unsupported_terms
    if constraint_reason(state['question'],row) or missing(state,row) or unsupported_terms(state['question'],model,row):return None
    # A causal question with an unrelated/preventive answer is insufficient.
    if not re.search(r'\b(?:vi|boi vi|nguyen nhan|thuc day|gay|khien|dan den)\b',n(row['answer'])):return None
    from .grounded import chunks
    parts=chunks(row)
    claims=[dict(text=part['text'],sources=[dict(source_id=row['id'],start=part['start'],end=part['end'])],facets=['conditional_causal_excerpt']) for part in parts]
    return dict(answer='\n'.join(c['text'] for c in claims),source_id=row['id'],source_ids=[row['id']],source_answers=[dict(row)],claims=claims,
                score=candidate['score'],status='answered',accepted=False,reason='scoped_usage_cause',answer_mode='rule-grounded-v1',
                requested_facets=['causal_explanation'],supported_facets=['conditional_causal_excerpt'],missing_facets=['personal_cause'],
                knowledge_coverage='partial_only',candidate_id=row['id'],relevance_reason='narrower_causal_question_scope',margin=state['margin'])

def request(question):
    match=re.fullmatch(r'(?:tại sao|vì sao) (.+?)(?: lại)? (?:gây|khiến) (.+)',question_key(question))
    if not match:return None
    subject,target=match.groups()
    if re.search(r'\b(?:không|chưa|chẳng)\b',subject+' '+target):return None
    target=re.sub(r'^(?:nổi|bị|tình trạng)\s+','',target)
    if len(n(target))<3:return None
    return subject,n(target)

def select(state,model):
    scoped=usage_source(state,model)
    if scoped:return scoped
    wanted=request(state['question'])
    if not wanted or state['scope_info']['scope']!='skincare':return None
    from .grounded import chunks,source_scope_note
    subject,target=wanted;found=[]
    ranked={c['row']['id']:c for c in state.get('ranked',[])}
    scores={sid:c['score'] for sid,c in ranked.items()}
    for row in model['rows']:
        candidate=ranked.get(row['id'])
        if not candidate or candidate['score']<model['params']['threshold'] or candidate['cosine']<model['params']['min_cosine']:continue
        # Source topic and original qualifiers must literally cover the subject.
        if not re.search(r'(?<!\w)'+re.escape(subject)+r'(?!\w)',question_key(row['question'])):continue
        for part in chunks(row):
            text=n(part['text'])
            if re.search(r'\b(?:khong|chua|chang)\s+(?:he\s+)?(?:gay|khien|dan den)\b',text):continue
            if not re.search(r'\b(?:gay|khien|dan den)\b[^.!?]{0,150}\b'+re.escape(target)+r'\b',text):continue
            found.append((scores.get(row['id'],0),row,part))
    if not found:return None
    _,row,part=max(found,key=lambda x:(x[0],x[1]['id']))
    claim=dict(text=part['text'],sources=[dict(source_id=row['id'],start=part['start'],end=part['end'])],facets=['causal_excerpt'])
    return dict(answer=INTRO+'\n'+part['text']+'\n\n'+source_scope_note(row)+'\n'+LIMIT,
                source_id=row['id'],source_ids=[row['id']],source_answers=[dict(row)],claims=[claim],score=scores.get(row['id'],0),
                status='answered',accepted=False,reason='partial_causal_source',answer_mode='rule-grounded-v1',
                requested_facets=['causal_explanation'],supported_facets=['conditional_causal_excerpt'],missing_facets=['full_causal_explanation'],
                knowledge_coverage='partial_only',candidate_id=row['id'],relevance_reason='explicit_conditional_source_excerpt',margin=None)
