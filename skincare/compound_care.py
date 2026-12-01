"""Recognize coordinated prevention/treatment requests without inventing sections.

Question identity is retrieval evidence only. A mixed, unlabeled answer is
reported as pending review instead of silently projecting all treatment text.
"""
import re
from .data import search_normalize as norm

def request(text):
    m=re.fullmatch(r'cach (phong tranh|ngan ngua|dieu tri) (.+)',norm(text))
    if not m:return None
    subject=re.sub(r'^(?:bi |cac loai )','',m[2])
    return m[1],subject

def matches(question,rows):
    asked=request(question)
    if not asked:return []
    result=[]
    for row in rows:
        m=re.fullmatch(r'cach (phong tranh|ngan ngua) va (dieu tri) (.+)',norm(row['question']))
        if not m:continue
        subject=re.sub(r'^cac loai ','',m[3])
        if asked[0] not in (m[1],m[2]):continue
        if asked[1]==subject or subject==asked[1]+' tren mat':result.append(row)
    return result

def review(state,rows):
    candidates=matches(state['effective_query'],rows)
    if len(candidates)!=1:return None
    row=candidates[0]
    from .safety import reasons
    if not reasons(row):return None
    # Explicit independently labeled sections belong to the answer-contract
    # route. This fallback must never manufacture that structure from a title.
    from .answer_contracts import sections
    if sections(row):return None
    partial=care_result(row,state['effective_query'])
    if partial:return partial
    return dict(answer='Mình tìm thấy nguồn có cả nội dung phòng tránh và điều trị, nhưng đáp án đang trộn các khuyến nghị chăm sóc với điều trị và chưa tách rõ phần đủ căn cứ cho câu hỏi này. Nguồn này cần được duyệt trước khi cung cấp hướng dẫn.',
        source_id=None,source_ids=[],source_answers=[],claims=[],accepted=False,status='refused',
        reason='compound_source_review_required',candidate_id=row['id'],
        source_review=dict(source_id=row['id'],requested_intent=request(state['effective_query'])[0],
            source_question=row['question'],flags=reasons(row),reason='mixed_unlabeled_prevention_and_treatment',
            independent_section_proven=False))

CARE_CAUTION=re.compile(r'(?:Không|Tránh)\s+(?:(?:nên|được)\s+)?(?:(?:tự ý|tự)\s+)?(?:nặn mụn|chà xát mạnh)(?:\s+(?:tại nhà|bằng tay|lên da|da mặt))?[.!]?',re.I)
CARE_INTRO='Phần chăm sóc chung có căn cứ trong nguồn:'
CARE_LIMIT='Đây chỉ là một phần thông tin phòng ngừa. Các khuyến nghị còn lại trong nguồn đang cần duyệt; mình chưa cung cấp hướng dẫn điều trị từ nguồn này.'

def care_parts(row):
    """Only standalone low-risk non-intervention cautions, never a regimen.

    Preserve the whole sentence; any condition, exception or discourse
    dependence in its paragraph forbids extraction. No source-ID rules.
    """
    # A blank line is formatting, not proof that an earlier clinical condition
    # has stopped governing the following advice. Without an explicit scope
    # model, keep this mixed source pending rather than detach any caution.
    if re.search(r'\b(?:neu|tru khi|ngoai tru|chi khi|tuy nhien|vi vay|do do)\b',norm(row['answer'])):return []
    parts=[]
    dependent=[]
    for paragraph in re.finditer(r'\S[\s\S]*?(?=\n\s*\n|\Z)',row['answer']):
        if re.search(r'\b(?:neu|tru khi|tuy nhien|ngoai tru|chi khi|nhung|vi vay|do do)\b',norm(paragraph.group())):
            dependent.append((paragraph.start(),paragraph.end()))
    for line in re.finditer(r'[^\n]+',row['answer']):
        if any(start<=line.start()<end for start,end in dependent):continue
        if re.search(r'\b(?:neu|tru khi|tuy nhien|ngoai tru|chi khi|nhung|vi vay|do do)\b',norm(line.group())):continue
        body_start=line.start()
        # A bullet label is structure, not part of the independent assertion.
        colon=line.group().find(':')
        if colon>=0:body_start+=colon+1
        for sentence in re.finditer(r'[^.!?]+[.!?]?',row['answer'][body_start:line.end()]):
            raw=sentence.group();text=raw.strip()
            if not CARE_CAUTION.fullmatch(text):continue
            start=body_start+sentence.start()+len(raw)-len(raw.lstrip())
            parts.append(dict(text=text,start=start,end=start+len(text)))
    return parts

def care_result(row,question):
    asked=request(question)
    if not asked or asked[0]=='dieu tri' or row not in matches(question,[row]):return None
    parts=care_parts(row)
    if not parts:return None
    return dict(answer=CARE_INTRO+'\n'+'\n'.join(p['text'] for p in parts)+'\n\n'+CARE_LIMIT,
        source_id=row['id'],candidate_id=row['id'],source_ids=[row['id']],source_answers=[dict(row)],
        claims=[dict(text=p['text'],sources=[dict(source_id=row['id'],start=p['start'],end=p['end'])],facets=['prevention']) for p in parts],
        accepted=False,status='clarification',reason='partial_safe_care',
        requested_facets=['prevention'],supported_facets=['prevention'],missing_facets=['remaining_prevention'],
        care_plan=dict(version='independent-care-caution-v1',source_id=row['id'],question=question,parts=parts))

def verify_care(result,rows):
    plan=result.get('care_plan') or {}
    row=next((r for r in rows if r['id']==plan.get('source_id')),None)
    if not row or not plan.get('question'):return False
    expected=care_result(row,plan['question'])
    return bool(expected and all(result.get(k)==v for k,v in expected.items()))
