"""Deterministic presentation only: no retrieval, extra facts or language model."""
import re,copy
from .data import search_normalize as normalize
from .relevance import requested_facets,FACET_LABELS

VERSION='intent-presentation-v1'
LIST=re.compile(r'^\s*(?:\d+[.)]|•|-(?=\s+[^\d\s]))\s+')

def plan(question,source_question,answer):
    q=normalize(question);facets=requested_facets(q)
    if re.search(r'\b(?:so sanh|khac nhau|khac gi|khac biet)\b',q):kind='comparison'
    elif set(facets)&{'classification','count'}:kind='classification'
    elif len(facets)==1:kind=facets[0]
    else:kind='mixed'
    subject=None
    for pattern in (r'^(.+?)\s+có\s+(?:tác dụng|công dụng|lợi ích)\b',r'^(?:Công dụng|Tác dụng|Lợi ích)\s+(?:của\s+)?(.+?)(?:\s+là gì)?[?!.]*$'):
        match=re.search(pattern,source_question,re.I)
        if match:subject=match.group(1).strip();break
    if subject:subject=subject[:1].lower()+subject[1:]
    lines=answer.splitlines();is_list=sum(bool(LIST.match(x)) for x in lines)>=2
    # A single short factual sentence already reads naturally. No padding.
    if not is_list:return dict(intent=kind,intro='',body=answer,segments=[])
    # Reuse a source's own lead-in instead of stacking a generic heading on it.
    first=next((i for i,line in enumerate(lines) if line.strip()),None)
    existing_intro=lines[first].strip() if first is not None and not LIST.match(lines[first]) and lines[first].rstrip().endswith(':') else None
    content=lines[first+1:] if existing_intro else lines
    if kind in ('benefits','definition','comparison'):
        intro={'definition':'Về khái niệm, nguồn giải thích như sau:',
               'comparison':'Về điểm khác biệt, nguồn trình bày như sau:'}.get(kind)
        if kind=='benefits':intro=('Về công dụng, '+subject+' có những lợi ích sau theo dữ liệu hiện có:' if subject else 'Về công dụng được nêu trong nguồn “'+source_question+'”:')
        segments=[]
        for line in content:
            if not line.strip():continue
            text=LIST.sub('',line).strip()
            if text and text[-1] not in '.!?;:':text+='.'
            segments.append(dict(original=line,rendered=text))
        # Preserve order and every qualifier. Adjacent sentences form short paragraphs.
        body='\n\n'.join(' '.join(x['rendered'] for x in segments[i:i+2]) for i in range(0,len(segments),2))
    else:
        intro={'usage':'Về cách sử dụng, nguồn hướng dẫn theo các bước sau:',
               'classification':'Về phân loại, dữ liệu trong nguồn được trình bày như sau:',
               'definition':'Về khái niệm, nguồn giải thích các ý sau:',
               'comparison':'Về điểm khác biệt, nguồn nêu các ý sau:'}.get(kind,'')
        body='\n'.join(content) if existing_intro else answer;segments=[]
    if existing_intro:intro=existing_intro
    return dict(intent=kind,intro=intro,body=body,segments=segments)

def apply(result,question):
    if result.get('presentation'):return result
    # Keep refusals, partial answers, contextual caveats and multi-source plans intact.
    if result.get('status')!='answered' or result.get('missing_facets') or not result.get('claims') or len(result.get('source_answers',[]))!=1 or any(c.get('kind') for c in result['claims']):return result
    source=result['source_answers'][0]
    # Replace the old renderer's generic facet heading, never a source sentence.
    labels='|'.join(re.escape(s) for s in FACET_LABELS.values())
    header=re.compile(r'Về (?:'+labels+r')(?: / (?:'+labels+r'))*:')
    factual={c['text'] for c in result['claims']}
    body='\n'.join(line for line in result['answer'].splitlines() if line in factual or not header.fullmatch(line))
    layout=plan(question,source['question'],body)
    if not layout['intro']:return result
    rendered=copy.deepcopy(result)
    rendered['answer_before_presentation']=result['answer']
    rendered['presentation']=dict(version=VERSION,question=question,source_id=source['id'],**layout)
    rendered['answer']=layout['intro']+'\n\n'+layout['body']
    return rendered

def verify(result,train,verify_raw):
    metadata=result.get('presentation')
    if not isinstance(metadata,dict) or metadata.get('version')!=VERSION:return False
    original=copy.deepcopy(result);original.pop('presentation',None)
    original['answer']=original.pop('answer_before_presentation','')
    if not verify_raw(original,train):return False
    expected=apply(original,metadata.get('question',''))
    return (expected.get('presentation')==metadata and expected['answer']==result['answer']
            and expected.get('claims')==result.get('claims'))
