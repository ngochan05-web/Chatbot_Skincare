"""Explain sourced reasons/purposes before the main answer; never rewrite history."""
import copy,re
from . import presentation_v2 as v2
from . import presentation_v3 as v3
from .data import search_normalize as normalize
from .rules import entities

VERSION='source-explanation-v5'
LIST=v2.LIST
sentence=v2.sentence
unwrap=v2.unwrap

def _clauses(unit):
    text=unit['text']
    # Rearrange an explicit relation, not an inferred ingredient mechanism.
    match=re.fullmatch(r'(.+?)(?:,\s*|\s+)(vì|bởi vì|nhằm|để)\s+(.+)',text,re.I)
    if not match:
        match=re.fullmatch(r'(.+?)(?:,\s*|\s+)((?:(?:có thể|có khả năng|được cho là|thường)\s+)?(?:giúp|hỗ trợ))\s+(.+)',text,re.I)
    if not match:return None
    main,link,context=match.groups();main=main.rstrip(' ,;:')
    if not 20<=len(main)<=600 or not 20<=len(context)<=360:return None
    if re.search(r'\b(?:nếu|khi|chỉ khi|trong trường hợp|trừ khi)\b',main,re.I):return None
    if re.search(r'\b(?:có thể|có khả năng|thường|được cho là|không|chưa|sẽ|chỉ|có)\s*$',main,re.I):return None
    if not re.search(r'\b(?:nên|giúp|có thể|hỗ trợ|được|sử dụng|dùng|chọn|tránh|bảo vệ|là|cần)\b',main,re.I):return None
    if link.lower()=='để' and not re.search(r'\b(?:giúp|nên|cần|sử dụng|dùng|chọn|tránh)\b',main,re.I):return None
    # Avoid extracting a dependent reason while leaving its qualification behind.
    if re.search(r'\b(?:tuy nhiên|nhưng|ngoại trừ|chỉ khi)\b',context,re.I):return None
    return dict(main=main,context=context,link=link.lower(),main_start=match.start(1),context_start=match.start(3))

def _context_intro(parts,source):
    context=parts['context'];main=parts['main']
    skin=[name for kind,name in entities(source['question']) if kind=='skin']
    if not skin:
        match=re.search(r'\bda(?: bị)? (khô|dầu|nhạy cảm|hỗn hợp)\b',source['question'],re.I)
        if match:skin=['da '+match.group(1).lower()]
    scope=('Với '+skin[0]+', ') if len(skin)==1 else ''
    if parts['link'] in ('vì','bởi vì'):
        if re.match(r'^chúng\b',context,re.I):
            if re.search(r'\b(?:các|những) sản phẩm\b',main,re.I):actor='các sản phẩm được nguồn nhắc đến'
            elif re.search(r'\b(?:các|những) thành phần\b',main,re.I):actor='các thành phần được nguồn nhắc đến'
            else:return None
            context=re.sub(r'^chúng\b',actor,context,count=1,flags=re.I)
        elif re.match(r'^(?:nó|điều này|việc này|điều đó)\b',context,re.I):return None
        return sentence(scope+v2.lower(context) if scope else v2.upper(context))
    if parts['link'] not in ('nhằm','để'):
        return sentence('Trong phạm vi mô tả của nguồn, tác dụng được nêu là '+parts['link']+' '+v2.lower(context))
    # Purpose is framed as a stated goal, not as guaranteed efficacy.
    if re.search(r'\b(?:sữa rửa mặt|sản phẩm|kem|toner|serum|mặt nạ|son|xịt)\b',main,re.I):
        return sentence('Trong mô tả sản phẩm này, mục tiêu được nêu là '+v2.lower(context))
    return sentence(scope+'Mục đích được nguồn nêu là '+v2.lower(context))

def _relation_layout(question,source,claims):
    units=v2.units_of(claims)
    for i,unit in enumerate(units):
        if unit['heading']:continue
        parts=_clauses(unit)
        if not parts:continue
        intro=_context_intro(parts,source)
        if not intro:continue
        segments=[];body=[]
        for j,u in enumerate(units):
            text=parts['main'] if j==i else u['text']
            rendered=text if u['heading'] else sentence(text)
            segments.append(dict(**u,role='main_and_explanation' if j==i else 'body',rendered=rendered,remainder=None))
            body.append(rendered)
        listed=sum(bool(LIST.match(u['original'])) for u in units)>=2
        main='\n'.join(x if x.endswith(':') else '- '+x for x in body) if listed else '\n\n'.join(body)
        # Exact source offsets for both clauses, including retained modal words.
        claim=claims[unit['claim_index']];base=claim['text'].find(unit['text'])
        refs=[]
        for ref in claim['sources']:
            for role,start,text in [('context',parts['context_start'],parts['context']),('main',parts['main_start'],parts['main'])]:
                refs.append(dict(role=role,source_id=ref['source_id'],start=ref['start']+base+start,end=ref['start']+base+start+len(text),text=text))
        role='reason' if parts['link'] in ('vì','bởi vì') else 'purpose' if parts['link'] in ('nhằm','để') else 'effect'
        return dict(intent=v2.kind_of(question),intro=intro,body=main,segments=segments,recipe='explicit_'+role+'_before_main',conclusion='',
                    explanation_status='Đạt: giải thích quan hệ được nguồn nêu trước đáp án chính',explanation_evidence=refs)
    return None

def _layout(question,source,claims):
    relation=_relation_layout(question,source,claims)
    if relation:return relation
    # Summarize source-provided section titles only when their explanations
    # remain below. Unlike moving the first bullet, this introduces the axes
    # of the answer and then retains the detailed evidence for each axis.
    units=v2.units_of(claims);labels=[];refs=[]
    for unit in units:
        match=re.fullmatch(r'([^:]{5,85}):\s*(.{30,})',unit['text'])
        if not match or unit['heading']:continue
        title=match.group(1)
        if re.search(r'\b(?:bước|ngày|đêm|nếu|khi|không|chưa)\b|\d',title,re.I):continue
        labels.append(title)
        claim=claims[unit['claim_index']];offset=claim['text'].find(title)
        for ref in claim['sources']:
            refs.append(dict(role='overview_label',source_id=ref['source_id'],start=ref['start']+offset,end=ref['start']+offset+len(title),text=title))
    if 2<=len(labels)<=6:
        quoted=['“'+x+'”' for x in labels]
        intro='Thông tin trong nguồn được giải thích theo các ý '+', '.join(quoted[:-1])+' và '+quoted[-1]+'.'
        segments=[dict(**u,role='body',rendered=u['text'] if u['heading'] else sentence(u['text']),remainder=None) for u in units]
        body='\n\n'.join(s['rendered'] for s in segments)
        return dict(intent=v2.kind_of(question),intro=intro,body=body,segments=segments,recipe='source_labels_before_explanations',conclusion='',explanation_status='Đạt cấu trúc: tổng hợp các ý có giải thích trong nguồn; cần duyệt lời văn',explanation_evidence=refs)
    layout=v2.explain(question,source,claims)
    # Do not report moving the first list item as a substantive explanation.
    first=next((s for s in layout['segments'] if s['role']=='intro'),None)
    independent=bool(layout['body'] and first and not LIST.match(first['original']) and re.search(r'\b(?:là|vì|bởi|phụ thuộc|liên quan|khác với)\b',first['text'],re.I))
    if independent:
        status='Đạt: nguồn đã có đoạn định nghĩa hoặc giải thích làm bối cảnh'
    elif not layout['body']:
        status='Chưa đạt hai phần: nguồn ngắn, chưa tách được diễn giải độc lập'
    else:
        status='Chưa đạt diễn giải độc lập: hiện mới tổ chức ý nguồn, cần duyệt thêm'
    layout.update(explanation_status=status,explanation_evidence=[])
    # A short source may not contain a causal explanation. Do not invent one.
    # State the specific scope of the question, then paraphrase its assertions.
    if not independent:
        kind=v2.kind_of(source['question'])
        focus=source['question'].strip().rstrip('?.!')
        leads={
            'definition':'Để hiểu khái niệm trong câu hỏi “'+focus+'”, có thể bắt đầu từ mô tả sau.',
            'classification':'Với câu hỏi “'+focus+'”, cần phân biệt các nhóm được mô tả dưới đây.',
            'comparison':'Câu hỏi “'+focus+'” cần xem xét các điểm khác biệt được nêu cụ thể dưới đây.',
            'usage':'Với vấn đề “'+focus+'”, hướng dẫn dưới đây cần được đọc cùng các điều kiện đi kèm.',
            'causes':'Đối với câu hỏi “'+focus+'”, phần giải thích hiện có được trình bày dưới đây.',
        }
        intro=leads.get(kind,'Về vấn đề “'+focus+'”, thông tin hiện có tập trung vào các ý dưới đây.')
        body=[]
        for unit in units:
            text=unit['text']
            # Surface equivalents only; never alter numbers, negation or modality.
            text=re.sub(r'\bSử dụng\b','Dùng',text)
            text=re.sub(r'\bsử dụng\b','dùng',text)
            text=re.sub(r'\bbao gồm\b','gồm',text)
            text=re.sub(r'\bđóng vai trò\b','có vai trò',text)
            body.append(text if unit['heading'] else sentence(text))
        layout.update(intro=intro,body='\n\n'.join(body),recipe='question_scope_and_conservative_paraphrase',
                      explanation_status='Giới thiệu phạm vi câu hỏi; diễn đạt bảo thủ, chưa bảo đảm diễn giải tự nhiên độc lập')
    return layout

def apply(result,question):
    metadata=result.get('presentation') or {}
    if metadata.get('version')==VERSION:return result
    raw=unwrap(result)
    if raw.get('status')!='answered' or raw.get('accepted') is False or 'partial' in raw.get('reason','') or raw.get('missing_facets') or not raw.get('claims') or len(raw.get('source_answers',[]))!=1 or any(c.get('kind') for c in raw['claims']):return result
    source=raw['source_answers'][0];layout=_layout(question,source,raw['claims'])
    rendered=copy.deepcopy(raw)
    rendered['answer_before_presentation']=raw['answer']
    rendered['presentation']=dict(version=VERSION,question=question,source_id=source['id'],**layout)
    rendered['answer']=layout['intro']+('\n\n'+layout['body'] if layout['body'] else '')
    return rendered

def verify(result,train,verify_raw):
    metadata=result.get('presentation')
    if not isinstance(metadata,dict):return False
    if metadata.get('version')!=VERSION:
        from . import presentation_v4
        return presentation_v4.verify(result,train,verify_raw)
    raw=unwrap(result)
    if not verify_raw(raw,train):return False
    expected=apply(raw,metadata.get('question',''))
    if expected.get('presentation')!=metadata or expected['answer']!=result['answer'] or expected.get('claims')!=result.get('claims'):return False
    canonical={r['id']:r['answer'] for r in train}
    return all(ref['source_id'] in canonical and canonical[ref['source_id']][ref['start']:ref['end']]==ref['text'] for ref in metadata['explanation_evidence'])

def for_display(row):
    # History is the saved message. Formatting happens before save, never here.
    return row['answer']
