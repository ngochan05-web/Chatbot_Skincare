"""Source-bound introductions and main answers; deterministic, no extra knowledge."""
import copy,re
from functools import lru_cache
from .data import search_normalize as normalize
from .relevance import requested_facets,FACET_LABELS
from . import presentation_legacy as legacy

VERSION='source-explanation-v2'
LIST=re.compile(r'^\s*(?:\d+(?:\.\d+)*[.)]|•|-(?=\s+[^\d\s]))\s+')

def sentence(text):
    text=text.strip()
    if text.endswith(':'):text=text[:-1].rstrip()
    return text if not text or text[-1] in '.!?;…' else text+'.'

def lower(text):return text[:1].lower()+text[1:]
def upper(text):return text[:1].upper()+text[1:]

def kind_of(question):
    q=normalize(question);facets=requested_facets(q)
    if re.search(r'\b(?:khi nao|luc nao|truong hop).*(?:bac si|di kham|tham kham)\b',q):return 'medical_referral'
    if re.search(r'\b(?:so sanh|khac nhau|khac gi|khac biet)\b',q):return 'comparison'
    if set(facets)&{'classification','count'}:return 'classification'
    if re.search(r'\b(?:cac loai|nhung loai|san pham nao|dong nao)\b',q):return 'catalogue'
    if re.search(r'\b(?:tai sao|vi sao|nguyen nhan|do dau)\b',q):return 'causes'
    if re.search(r'\b(?:cach |huong dan|cac buoc|quy trinh|cham soc)\b',q):return 'usage'
    return facets[0] if len(facets)==1 else 'source_explanation'

def subject_of(question):
    for pattern in (r'^(.+?)\s+có\s+(?:tác dụng|công dụng|lợi ích)\b',r'^(?:Công dụng|Tác dụng|Lợi ích)(?: chính| nổi bật)?\s+(?:của\s+)?(.+?)(?:\s+là gì)?[?!.]*$'):
        found=re.search(pattern,question,re.I)
        if found:return found.group(1).strip()
    return None

def units_of(claims):
    units=[]
    for i,claim in enumerate(claims):
        # Keep the complete original claim and its source offsets for auditing.
        raw=claim['text'];text=LIST.sub('',raw).strip()
        if not text:continue
        heading=(text.endswith(':') and not re.search(r'\b(?:\d+|hai|ba|bốn)\s+(?:loại|nhóm|mức|bước)',text,re.I)) or bool(re.fullmatch(r'(?:Ưu điểm|Nhược điểm|Khác biệt về [^.!?:]+)',text,re.I))
        units.append(dict(original=raw,text=text,claim_index=i,sources=claim['sources'],heading=heading))
    return units

def explain(question,source,claims):
    kind=kind_of(question);units=units_of(claims)
    chosen=next((i for i,u in enumerate(units) if not u['heading']),0)
    first=units[chosen]['text'];subject=subject_of(source['question'])
    intro=sentence(first);recipe='source_sentence'
    if kind=='medical_referral' and kind_of(source['question'])=='medical_referral':
        # The source QA explicitly identifies each condition as a reason to seek care.
        intro='Nếu '+lower(first.rstrip('.!?;'))+', đây là một trường hợp cần gặp bác sĩ.'
        recipe='referral_condition_from_source'
    elif kind=='causes' and re.match(r'^Vì\s+',first,re.I):
        intro='Nguyên nhân được nguồn nêu là '+lower(re.sub(r'^Vì\s+','',first,flags=re.I))
        intro=sentence(intro);recipe='source_reason'
    elif kind=='benefits' and subject:
        # Only complete an otherwise subjectless predicate. Existing subjects,
        # labels and every modal/condition are kept as written.
        predicate=normalize(first)
        if re.match(r'^(?:cung cap|giup|ho tro|lam|giu|thuc day|bao ve|ngan|duong|co the|giam|tang)\b',predicate) and ':' not in first and not predicate.startswith(normalize(subject)+' '):
            intro=sentence(upper(subject)+' '+lower(first));recipe='source_subject_and_predicate'
    elif kind=='usage' and re.match(r'^\s*\d+(?:\.\d+)*[.)]\s+',units[chosen]['original']):
        intro='Theo trình tự trong nguồn, bước đầu tiên là '+lower(first.rstrip('.!?;'))+'.'
        recipe='first_step_from_source'
    elif kind=='catalogue' and LIST.match(units[chosen]['original']):
        intro='Về câu hỏi “'+source['question']+'”, nguồn nhắc đến '+first.rstrip('.!?;')+'.'
        recipe='source_catalogue_item'
    elif kind=='classification' and LIST.match(units[chosen]['original']):
        intro='Trong phần phân loại của nguồn, một mục được nêu là '+first.rstrip('.!?;')+'.'
        recipe='source_classification_item'
    elif kind=='definition' and LIST.match(units[chosen]['original']) and not re.search(r'\blà\b',first,re.I):
        intro='Về khái niệm được hỏi, nguồn nêu: '+sentence(first);recipe='source_definition_detail'
    elif kind=='comparison' and chosen and any(u['heading'] for u in units[:chosen]):
        context=' — '.join(u['text'].rstrip(':') for u in units[:chosen] if u['heading'])
        intro='Trong phần “'+context+'”, '+lower(sentence(first));recipe='source_comparison_context'
    elif kind=='comparison':
        intro='Về điểm khác biệt, '+lower(sentence(first));recipe='source_comparison_fact'
    # A long compound claim can keep its first source sentence in the lead and
    # the rest in the main answer; no sentence or qualification is discarded.
    remainder=None
    if recipe=='source_sentence' and len(first)>280:
        split=re.search(r'(?<=[.!?])\s+(?=[A-ZÀ-Ỹ])',first)
        if split:
            intro=first[:split.start()];remainder=first[split.end():]
            recipe='source_sentence_split'
    consumed={chosen}
    if recipe=='source_sentence' and chosen and all(u['heading'] for u in units[:chosen]):
        intro=' '.join(u['text'] for u in units[:chosen])+' '+intro
        consumed.update(range(chosen));recipe='source_context_and_fact'
    body=[];segments=[]
    for i,unit in enumerate(units):
        if i in consumed and i!=chosen:
            segments.append(dict(**unit,role='intro_context',rendered=unit['text'],remainder=None))
            continue
        if i==chosen:
            rendered=intro
            if remainder:body.append(sentence(remainder))
            segments.append(dict(**unit,role='intro',rendered=rendered,remainder=remainder))
            continue
        text=unit['text']
        if unit['heading']:
            rendered=text
        else:
            rendered=sentence(text)
            if kind=='benefits' and subject and ':' not in text and re.match(r'^(?:cung cap|giup|ho tro|lam|giu|thuc day|bao ve|ngan|duong|co the|giam|tang)\b',normalize(text)) and not normalize(text).startswith(normalize(subject)+' '):
                rendered=sentence(upper(subject)+' '+lower(text))
        segments.append(dict(**unit,role='body',rendered=rendered,remainder=None))
        body.append(rendered)
    # Bullet conditions and procedural/category entries remain distinct; prose
    # benefits and definitions are grouped into short, connected paragraphs.
    if kind in ('medical_referral','usage','classification','catalogue') and body:
        label={'medical_referral':'Những trường hợp khác cần chú ý gồm:', 'usage':'Các ý tiếp theo trong nguồn:', 'classification':'Các thông tin phân loại trong nguồn:', 'catalogue':'Các thông tin còn lại trong danh sách nguồn:'}[kind]
        main=label+'\n'+'\n'.join(line if line.endswith(':') else '- '+line for line in body)
    elif kind=='benefits' and subject and not remainder:
        remaining=[u for i,u in enumerate(units) if i not in consumed]
        paragraphs=[];i=0
        predicate=r'^(?:cung cap|giup|ho tro|lam|giu|thuc day|bao ve|ngan|duong|giam|tang)\b'
        while i<len(body):
            can_join=(i+1<len(body) and all(not u['heading'] and re.match(predicate,normalize(u['text'])) and not re.search(r'[.!?;:]',u['text'].rstrip('.')) and not re.search(r'\b(?:neu|khong|chi|tuy nhien|ngoai tru|co the)\b',normalize(u['text'])) for u in remaining[i:i+2]))
            if can_join:
                paragraphs.append(body[i].rstrip('.')+' và '+lower(remaining[i+1]['text'].rstrip('.'))+'.');i+=2
            else:paragraphs.append(body[i]);i+=1
        main='\n\n'.join(paragraphs)
    else:
        main='\n\n'.join(' '.join(body[i:i+2]) for i in range(0,len(body),2))
    return dict(intent=kind,intro=intro,body=main,segments=segments,recipe=recipe,conclusion='')

def unwrap(result):
    raw=copy.deepcopy(result)
    if raw.get('presentation'):
        raw['answer']=raw.pop('answer_before_presentation',raw['answer']);raw.pop('presentation',None)
    return raw

def apply(result,question):
    if result.get('presentation',{}).get('version')==VERSION:return result
    raw=unwrap(result)
    if raw.get('status')!='answered' or raw.get('accepted') is False or 'partial' in raw.get('reason','') or raw.get('missing_facets') or not raw.get('claims') or len(raw.get('source_answers',[]))!=1 or any(c.get('kind') for c in raw['claims']):return result
    source=raw['source_answers'][0];layout=explain(question,source,raw['claims'])
    rendered=copy.deepcopy(raw)
    rendered['answer_before_presentation']=raw['answer']
    rendered['presentation']=dict(version=VERSION,question=question,source_id=source['id'],**layout)
    rendered['answer']=layout['intro']+('\n\n'+layout['body'] if layout['body'] else '')
    return rendered

def verify(result,train,verify_raw):
    metadata=result.get('presentation')
    if not isinstance(metadata,dict):return False
    if metadata.get('version')==legacy.VERSION:return legacy.verify(result,train,verify_raw)
    if metadata.get('version')!=VERSION:return False
    raw=unwrap(result)
    if not verify_raw(raw,train):return False
    expected=apply(raw,metadata.get('question',''))
    return expected.get('presentation')==metadata and expected['answer']==result['answer'] and expected.get('claims')==result.get('claims')

@lru_cache(maxsize=2)
def display_sources(source_hash,manifest_hash):
    from .data import partitions
    return partitions()[0]

def for_display(row):
    """Reformat verified saved evidence only; no retrieval or database writes."""
    if 'partial' in row.get('reason','') or row.get('status','answered')!='answered' or row.get('missing_facets'):return row['answer']
    if not row.get('source_id') and not row.get('source_ids'):return row['answer']
    from .data import SOURCE,MANIFEST,digest
    from .grounded import verify_claims
    train=display_sources(digest(SOURCE),digest(MANIFEST))
    raw=unwrap(row)
    if not raw.get('claims') or not raw.get('source_answers'):
        # Legacy evidence-free messages can be upgraded only if the stored
        # answer is literally the matching immutable source, never by searching.
        source=next((r for r in train if r['id']==row.get('source_id')),None)
        if not source or row['answer']!=source['answer'] or row.get('status','answered')!='answered':return row['answer']
        from .grounded import render
        raw={**raw,**render([(dict(row=source),[])],[],[],{source['id']:source},{})}
    if not verify_claims(raw,train):return row['answer']
    # MySQL history has status; old guest messages may omit it while retaining
    # accepted/source data. Never promote an actual partial/refused response.
    raw.setdefault('status','answered')
    updated=apply(raw,row.get('effective_query') or row.get('question',''))
    return updated['answer'] if verify_claims(updated,train) else row['answer']
