"""Explain sourced reasons/purposes before the main answer; never rewrite history."""
import copy,re
from . import presentation_v2 as v2
from . import presentation_v3 as v3
from .data import search_normalize as normalize
from .rules import entities

VERSION='source-explanation-v7'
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
    from . import presentation_v6
    baseline=presentation_v6._layout(question,source,claims)
    if baseline['recipe'].startswith('scoped_'):
        from .discourse_lists import arrange
        organized=arrange(source,claims)
        if organized:return organized
    return baseline


def apply(result,question):
    # A verified short-question plan already answers first and then expands.
    # The legacy explanation-first layout must not reverse that order.
    if result.get('supplement_plan') or result.get('contract_plan'):return result
    metadata=result.get('presentation') or {}
    if metadata.get('version')==VERSION:return result
    raw=unwrap(result)
    if raw.get('reason')=='scoped_usage_cause' and len(raw.get('source_answers',[]))==1:
        from .causal_evidence import scoped_intro,PERSONAL_LIMIT
        source=raw['source_answers'][0]
        rendered=copy.deepcopy(raw)
        intro=scoped_intro(source);body='\n\n'.join(c['text'] for c in raw['claims'])
        # Where the source names an event and then explains its mechanism,
        # lead with that actual mechanism. Keep both literal clauses, and keep
        # the source question's conditions visible before any personal limit.
        label=re.fullmatch(r'(Hiện tượng này (?:gọi là|là) [^,]+),\s*(.+)',body,re.S)
        evidence=[]
        if label and len(label[2])>=30:
            intro=intro+'\n\n'+sentence(label[2])
            body=sentence(label[1])
            for claim in raw['claims']:
                for ref in claim['sources']:
                    evidence.append(dict(source_id=ref['source_id'],start=ref['start'],end=ref['end'],text=claim['text']))
        rendered['answer_before_presentation']=raw['answer']
        rendered['presentation']=dict(version=VERSION,question=question,source_id=source['id'],intent='causes',intro=intro,body=body,
            conclusion=PERSONAL_LIMIT,recipe='scoped_causal_information',explanation_evidence=evidence,review_required=True,
            explanation_status='Cần duyệt: giới hạn tình huống nguồn trước lời giải thích')
        rendered['answer']=intro+'\n\n'+body+'\n\n'+PERSONAL_LIMIT
        return rendered
    if raw.get('status')!='answered' or raw.get('accepted') is False or 'partial' in raw.get('reason','') or raw.get('missing_facets') or not raw.get('claims') or len(raw.get('source_answers',[]))!=1 or any(c.get('kind') for c in raw['claims']):return result
    source=raw['source_answers'][0];layout=_layout(question,source,raw['claims'])
    rendered=copy.deepcopy(raw)
    rendered['answer_before_presentation']=raw['answer']
    rendered['presentation']=dict(version=VERSION,question=question,source_id=source['id'],**layout)
    rendered['answer']=(layout['intro']+('\n\n'+layout['body'] if layout['body'] else '')).strip()
    return rendered

def verify(result,train,verify_raw):
    metadata=result.get('presentation')
    if not isinstance(metadata,dict):return False
    if metadata.get('version')!=VERSION:
        from . import presentation_v6
        return presentation_v6.verify(result,train,verify_raw)
    raw=unwrap(result)
    if not verify_raw(raw,train):return False
    expected=apply(raw,metadata.get('question',''))
    if expected.get('presentation')!=metadata or expected['answer']!=result['answer'] or expected.get('claims')!=result.get('claims'):return False
    canonical={r['id']:r['answer'] for r in train}
    return all(ref['source_id'] in canonical and canonical[ref['source_id']][ref['start']:ref['end']]==ref['text'] for ref in metadata['explanation_evidence'])

def for_display(row):
    # History is the saved message. Formatting happens before save, never here.
    return row['answer']
