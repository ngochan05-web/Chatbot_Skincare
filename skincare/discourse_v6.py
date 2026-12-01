"""Conservative discourse planning, not a medical knowledge generator.

Move complete source units. Never split a condition, warning or anaphoric chain.
Short sources remain short and are explicitly marked for limited explanation.
"""
import re
from . import presentation_v2 as v2
from .data import search_normalize as norm

def kind(source):
    q=norm(source['question']);a=norm(source['answer'])
    category=v2.kind_of(source['question'])
    if category!='source_explanation':return category
    if re.search(r'\b(?:hoat dong nhu the nao|quy trinh|cac buoc|thu tu)\b',q) and re.search(r'(?im)^(?:bước|đêm)\s*\d',source['answer']):return 'usage'
    if re.search(r'\b(?:co nen|co can|duoc khong|hay khong|co duoc|bat buoc|can thiet)\b',q):return 'suitability'
    if re.search(r'\b(?:bao lau|khi nao|thoi diem|luc nao)\b',q):return 'timing'
    if re.search(r'\b(?:co giup|cong dung|hieu qua|loi ich|tac dung|vai tro)\b',q):return 'benefits'
    if re.search(r'\b(?:thanh phan|chua|hoat chat)\b',q):return 'composition'
    if re.search(r'\b(?:(?:san pham|dong|serum|kem|toner) nao|(?:cac|nhung) (?:san pham|dong|serum|kem|toner)|san pham giup)\b',q):return 'catalogue'
    if re.search(r'\b(?:nguyen nhan|do dau|yeu to)\b',q):return 'causes'
    if re.search(r'\b(?:cong dung|hieu qua|loi ich|tac dung|vai tro)\b',q):return 'benefits'
    if re.search(r'\b(?:dac diem|bieu hien|dau hieu|nhan biet|nhan dien)\b',q):return 'recognition'
    return 'source_explanation'

def reword(text):
    # Grammatical equivalents only; do not replace clinical/technical terms,
    # comparative strength, modality, negation, product names or quantities.
    for old,new in [('Sử dụng','Dùng'),('sử dụng','dùng'),('bao gồm','gồm'),
                    ('đóng vai trò','có vai trò')]:
        text=re.sub(r'\b'+re.escape(old)+r'\b',new,text)
    return text

def refs_for(unit,claims,role):
    claim=claims[unit['claim_index']];offset=claim['text'].find(unit['text'])
    return [dict(role=role,source_id=r['source_id'],start=r['start']+offset,
                 end=r['start']+offset+len(unit['text']),text=unit['text']) for r in claim['sources']]

def plan(source,claims):
    units=v2.units_of(claims);category=kind(source)
    # The text of the leading unit must add actual source context. A rhetorical
    # header or a product name alone is not an explanatory paragraph.
    substantive=lambda u: len(u['text'])>35 and not u['heading'] and not re.search(r'(?:dưới đây|sau đây|như sau|sau):?$',u['text'],re.I)
    leading=units[0]
    relation=re.fullmatch(r'(.+?)(?:,\s*|\s+)(bởi vì|vì)\s+(.+)',leading['text'],re.I)
    if relation:
        main,link,reason=relation.groups();main=main.rstrip(' ,;:')
        conditional=re.search(r'\b(?:nếu|chỉ khi|trừ khi|trong trường hợp)\b|^khi\b',main,re.I)
        dependent=re.match(r'^(?:chúng|nó|điều này|việc này|khi|nếu)\b',reason,re.I)
        if len(main)>=7 and len(reason)>=25 and not conditional and not dependent and re.search(r'\b(?:nên|phải|tránh|dùng)\b',main,re.I):
            refs=[]
            claim=claims[leading['claim_index']]
            base=claim['text'].find(leading['text'])
            for ref in claim['sources']:
                for role,start,text in [('context',relation.start(3),reason),('main',relation.start(1),main)]:
                    refs.append(dict(role=role,source_id=ref['source_id'],start=ref['start']+base+start,end=ref['start']+base+start+len(text),text=text))
            return dict(intent=category,intro=v2.sentence(v2.upper(reword(reason))),
                body='\n\n'.join([v2.sentence(reword(main))]+[v2.sentence(reword(u['text'])) for u in units[1:]]),
                segments=units,recipe='source_causal_clause_then_recommendation',conclusion='',
                explanation_status='source_causal_relation_reorganized',explanation_evidence=refs,
                review_required=True,limitation=None,checks=dict(no_duplicate_units=True,conditions_kept_together=True,source_context=True))
    if len(units)>1 and re.fullmatch(r'(?:Không nên|Không được|Có thể|Không thể|Không|Có)\.?',leading['text'],re.I):
        second=units[1]
        if len(second['text'])>35 and not second['heading'] and not re.match(r'^(?:Nhưng|Tuy nhiên|Nếu|Khi)\b',second['text'],re.I):
            return dict(intent=category,intro=v2.sentence(reword(second['text'])),
                body='\n\n'.join(v2.sentence(reword(u['text'])) for u in [leading]+units[2:]),
                segments=units,recipe='source_rationale_before_short_answer',conclusion='',
                explanation_status='source_rationale_reorganized',explanation_evidence=refs_for(second,claims,'context'),
                review_required=True,limitation=None,checks=dict(no_duplicate_units=True,conditions_kept_together=True,source_context=True))
    # A definition/explanation can introduce the remaining answer. Keep a chain
    # in original order where pronouns or qualifications depend on its first unit.
    if len(units)>1 and substantive(leading) and not v2.LIST.match(leading['original']):
        intro=v2.sentence(reword(leading['text']));remaining=units[1:]
        body='\n\n'.join(u['text'] if u['heading'] else v2.sentence(reword(u['text'])) for u in remaining)
        explanatory=bool(re.search(r'\b(?:là|vì|bởi|do|khi|nếu|không|chỉ|có thể|thường)\b',leading['text'],re.I))
        return dict(intent=category,intro=intro,body=body,segments=units,
            recipe='source_context_then_'+category,conclusion='',
            explanation_status='source_context_reorganized' if explanatory else 'source_units_reorganized_review',
            explanation_evidence=refs_for(leading,claims,'context'),
            review_required=True,limitation=None,
            checks=dict(no_duplicate_units=True,conditions_kept_together=True,source_context=explanatory))
    # Source-only lists without explanations must not acquire invented reasons.
    # Preserve the source's scope and all numerical step labels.
    listed=any(v2.LIST.match(u['original']) or re.match(r'^(?:Bước|Đêm)\s*\d',u['text']) for u in units)
    if listed:
        header=leading['text'] if not v2.LIST.match(leading['original']) else ''
        rest=units[1:] if header else units
        body='\n'.join((u['original'] if re.match(r'^(?:Bước|Đêm)\s*\d',u['text']) else '- '+reword(u['text'])) for u in rest)
        return dict(intent=category,intro=reword(header),body=body,segments=units,
            recipe='scoped_'+category+'_list',conclusion='',
            explanation_status='source_list_lacks_independent_explanation',
            explanation_evidence=[],review_required=True,
            limitation='Nguồn có danh sách/hướng dẫn nhưng chưa đủ giải thích độc lập; không bổ sung cơ chế hoặc lý do ngoài nguồn.',
            checks=dict(no_duplicate_units=True,conditions_kept_together=True,source_context=False))
    # Keep a single proposition intact, especially when it contains "only if",
    # exceptions, dose, negation or qualified assertions. Brevity is intentional.
    text='\n\n'.join(v2.sentence(reword(u['text'])) for u in units)
    return dict(intent=category,intro=text,body='',segments=units,
        recipe='concise_'+category,conclusion='',
        explanation_status='concise_source_limit',explanation_evidence=[],review_required=True,
        limitation='Nguồn ngắn hoặc chỉ có một mệnh đề gắn điều kiện; giữ câu trả lời gọn, không ép thành hai đoạn lặp ý.',
        checks=dict(no_duplicate_units=True,conditions_kept_together=True,source_context=False))
