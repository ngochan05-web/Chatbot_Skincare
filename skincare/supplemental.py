"""Train-only projections of compound questions and source-bound answer sections.

No row IDs, domain answers, held-out text, similarity tuning or external facts.
Only a verified grammatical projection can select its parent immutable record.
"""
import copy
import re
import unicodedata
from .data import search_normalize as norm
from .question_forms import surface,signature
from .relevance import region_reason,application_regions
from . import source_wording

LEGACY_VERSION='direct-with-related-source-v1'
VERSION='direct-with-related-source-v2'
LABELS={'frequency':'Về tần suất thực hiện', 'precautions':'Lưu ý',
        'usage':'Về cách thực hiện', 'selection':'Về lựa chọn sản phẩm',
        'onset':'Về thời điểm bắt đầu', 'causes':'Về nguyên nhân',
        'benefits':'Về công dụng', 'definition':'Thông tin liên quan',
        'recognition':'Về cách nhận biết'}
SPLIT_QUESTION=re.compile(r'\s+và\s+(?=(?:tần suất|cách (?:dùng|sử dụng|xử lý|phòng tránh)|cần chăm sóc|do nguyên nhân|bắt đầu từ|chọn loại|việc .+ quan trọng)\b)',re.I)
SKIN=r'da (?:dầu|khô|nhạy cảm|hỗn hợp(?: thiên (?:dầu|khô))?|thường)'

def identity(text):
    """Fold accents, not product signs, percentages, formulas or decimals."""
    text=unicodedata.normalize('NFD',text.casefold().replace('đ','d'))
    return ' '.join(''.join(c for c in text if unicodedata.category(c)!='Mn').split()).strip().rstrip('?!')

def decision_key(text):
    q=identity(surface(text))
    q=re.sub(r'\bcan thiet phai\b','can',q)
    m=re.fullmatch(r'(?:(da (?:mat|dau|kho|nhay cam|hon hop(?: thien (?:dau|kho))?|thuong)) )?(?:co )?(can|nen|duoc|the) (.+?)(?: hay)? khong',q)
    if not m:
        m=re.fullmatch(r'(?:(da (?:mat|dau|kho|nhay cam|hon hop(?: thien (?:dau|kho))?|thuong)) )?co (can|nen) (.+)',q)
    if not m:return None
    subject,kind,action=m.groups()
    action=re.sub(r'^duoc ','',action)
    # A generic periodic action does not encode a specific frequency.
    action=re.sub(r'\bdinh ky\b','',action)
    action=' '.join(action.split())
    if subject:action+=' cho '+subject
    return ('decision:'+kind,action)

def key(text):
    q=identity(surface(text))
    frequency=re.fullmatch(r'tan suat (.+?)(?: la bao nhieu| bao nhieu| the nao)?',q)
    if frequency:return 'frequency',frequency[1]
    onset=re.fullmatch(r'(.+?) bat dau (?:tu do tuoi|o tuoi) nao',q)
    if onset:return 'onset',onset[1]
    d=decision_key(text)
    if d:return d
    s=signature(text)
    return (s[0],identity(s[1])) if s else ('surface',identity(surface(text)))

def question_views(row):
    """Keep every subject/condition of the first clause when projecting intent."""
    q=row['question'].strip().rstrip('?!')
    clauses=SPLIT_QUESTION.split(q,maxsplit=1)
    first=clauses[0].strip()
    views=[]
    if len(clauses)>1:
        views.append(first+'?')
    d=decision_key(first)
    if d:
        kind={'can':'cần','nen':'nên','duoc':'được','the':'thể'}[d[0].split(':')[1]]
        # Preserve accented wording in reports; the signature normalizes only
        # grammatical word order, never a product, skin type or body site.
        m=re.fullmatch(r'(?:(Da (?:mặt|dầu|khô|nhạy cảm|hỗn hợp(?: thiên (?:dầu|khô))?|thường)) )?[Cc]ó (?:cần thiết phải|cần|nên|được|thể) (.+?)(?: hay)? không',first)
        if m:
            subject,action=m.groups()
            action=re.sub(r'^được ','',action)
            action=re.sub(r'\s+định kỳ\b','',action)
            views.append('Có '+kind+' '+action+(' cho '+subject.lower() if subject else '')+' không?')
            if kind in ('cần','nên'):
                views.append('Có '+kind+' '+action+(' cho '+subject.lower() if subject else '')+'?')
            if not re.search(r'\b(?:hằng ngày|hàng ngày|mỗi ngày|thường xuyên)\b',action,re.I) and any(p['facet']=='frequency' for p in spans(row)):
                views.append('Tần suất '+action+(' cho '+subject.lower() if subject else '')+' là bao nhiêu?')
    # Existing grammar equivalence handles these without a semantic synonym list.
    s=signature(first)
    if s:
        kind,subject=s
        template={'benefits':'{s} giúp gì?', 'definition':'{s} là gì?',
                  'usage':'Cách dùng {s}?','precautions':'Lưu ý khi dùng {s}?',
                  'recognition':'Cách nhận biết {s}?','causes':'Tại sao {s}?'}
        if kind in template and (kind!='causes' or re.match(r'^(?:tại sao|vì sao)\b',first,re.I)):
            views.append(template[kind].format(s=subject))
        if kind=='definition' and len(clauses)>1 and 'bắt đầu từ' in clauses[1].lower():
            views.append(subject+' bắt đầu từ độ tuổi nào?')
    # Quality adjectives alone are not a different application circumstance.
    m=re.fullmatch(r'[Cc]ách (?:sử dụng|dùng) (.+?) (?:đúng cách(?: và (?:hợp lý|hiệu quả))?|an toàn và hiệu quả)',first)
    if m:views.append('Cách dùng '+m[1]+'?')
    if not views:views=[first+'?']
    unique={}
    for view in views:unique.setdefault(norm(view),view)
    return list(unique.values())

def facet(text):
    t=norm(text)
    if re.search(r'\b(?:tan suat|\d+(?: den \d+)? lan (?:moi |mot |trong )?(?:ngay|tuan|thang|gio)|moi tuan|cach ngay)\b',t):return 'frequency'
    if re.search(r'^(?:luu y|than trong|tuy nhien|nhung|ngung|dung lai|khong nen|khong duoc)\b|\b(?:nguy co|rui ro|tac dung phu|bac si|gay kich ung|tranh kich ung)\b',t):return 'precautions'
    if re.search(r'\b(?:bat dau|xuat hien).*(?:lua tuoi|do tuoi|tuoi)|\b(?:lua tuoi|do tuoi)\b',t):return 'onset'
    if re.search(r'^(?:nguyen nhan|do |vi |boi vi)|\bla do\b',t):return 'causes'
    if re.search(r'^.{2,130}?\bla\b',t):return 'definition'
    if re.search(r'\b(?:co the chon|chon loai|lua chon|nen chon)\b',t):return 'selection'
    if re.search(r'^(?:de phong tranh|cach phong tranh|nen dung|can dung|boi |thoa |massage|buoc \d|cach dung|cach su dung|khi su dung|su dung )',t):return 'usage'
    if re.search(r'\b(?:giup|cong dung|tac dung|loi ich)\b',t):return 'benefits'
    if re.search(r'\b(?:nhan biet|dau hieu|bieu hien)\b',t):return 'recognition'
    if re.search(r'\bla\b',t):return 'definition'
    return 'related'

def spans(row):
    # Never split decimals, conditional clauses, negation or a warning from
    # its qualification. Only explicit discourse boundaries are admitted.
    answer=row['answer']
    boundary=re.compile(r'\n+|;\s*|,\s*(?=(?:với tần suất|thường bắt đầu|nên dùng|cần dùng|có thể chọn)\b)|(?<!\d[.!?])(?<=[.!?])\s+(?=[A-ZÀ-Ỹ])')
    parts=[];start=0
    for match in list(boundary.finditer(answer))+[None]:
        if match and not match.group().startswith('\n'):
            prefix=answer[start:match.start()]
            # Preserve an entire conditional proposition and numbered item.
            if (match.group().startswith(',') and re.search(r'\b(?:nếu|khi|đối với|tùy|trong trường hợp)\b',prefix,re.I)) or re.match(r'\s*(?:\d+[.)]|[-•])',prefix):
                continue
        end=match.start() if match else len(answer)
        raw=answer[start:end];trim=raw.strip()
        if trim:
            begin=start+len(raw)-len(raw.lstrip())
            parts.append(dict(text=trim,start=begin,end=begin+len(trim),facet=facet(trim)))
        start=match.end() if match else len(answer)
    return parts

def requested_kind(question):
    k=key(question)[0]
    if k.startswith('decision:'):return 'decision'
    if k=='surface' and re.search(r'\bco (?:can|nen|the|duoc)\b.+\bkhong$',norm(question)):return 'decision'
    return k if k!='surface' else None

def plan(row,question):
    if key(question) not in {key(view) for view in question_views(row)}:return None
    parts=spans(row);kind=requested_kind(question)
    if len(parts)<2 or len(row['answer'])>2400:return None
    # A numbered procedure/comparison is an inseparable sequence, not a set
    # of interchangeable facts. Leave it to the existing answer planner.
    if re.search(r'\b(?:so sanh|khac nhau|khac biet|phan biet|quy trinh|cac buoc)\b',norm(row['question'])) and not SPLIT_QUESTION.search(row['question']):return None
    if not kind:
        first=SPLIT_QUESTION.split(row['question'].strip().rstrip('?!'),maxsplit=1)
        if len(first)>1 and key(question)==key(first[0]):kind='source_clause'
        else:return None
    if kind=='decision':
        if not re.search(r'\b(?:không nên|nên|cần|có thể|phụ thuộc|tùy theo)\b|^(?:có|không)(?:\s*[,.:!]|$)',parts[0]['text'],re.I):return None
        if re.search(r'\bco the (?:nhan thay|thay rang)\b',norm(parts[0]['text'])):return None
        direct=[parts[0]];extra=parts[1:]
    elif kind=='source_clause':
        direct=[parts[0]];extra=parts[1:]
    elif kind in ('frequency','onset'):
        direct=[p for p in parts if p['facet']==kind]
        extra=[p for p in parts if p not in direct]
        if not direct:return None
        if re.match(r'^(?:điều|đó|nó|chúng|vì vậy|do đó|tuy nhiên)\b',direct[0]['text'],re.I):return None
    else:
        if parts[0]['facet']!=kind:return None
        cut=next((i for i,p in enumerate(parts) if p['facet']!=kind),len(parts))
        direct=parts[:cut];extra=parts[cut:]
        if len(text_of(direct,polished=False))<30 or all(p['text'].endswith(':') for p in direct):return None
        if any(p['facet']==kind for p in extra):return None
    # A heading or an untyped remainder does not establish an extra fact.
    if not extra or not any(p['facet'] in LABELS and len(p['text'])>18 for p in extra):return None
    # Introducing a new ingredient combination is not a useful expansion of
    # a definition. Keep warnings, but do not initiate a different regimen.
    from .rules import entities
    known={norm(term) for kind,term in entities(row['question']) if kind=='ingredient'}
    for p in extra:
        added={norm(term) for kind,term in entities(p['text']) if kind=='ingredient'}-known
        if added and p['facet']!='precautions' and re.search(r'\b(?:ket hop|dung chung|su dung chung|phoi hop)\b',norm(p['text'])):return None
    # Do not lift a dependent sentence ahead of its antecedent.
    if direct[0] is not parts[0] and re.match(r'^(?:điều|đó|nó|chúng|vì vậy|do đó|tuy nhiên)\b',direct[0]['text'],re.I):return None
    # Each span is used once. Conditions and warnings in the source remain.
    return dict(version=VERSION,source_id=row['id'],question=question,kind=kind,
                direct=copy.deepcopy(direct),supplement=copy.deepcopy(extra))

def catalogue(rows):
    result=[]
    for row in rows:
        views=question_views(row)
        plans=[p for q in views if (p:=plan(row,q))]
        result.append(dict(source_id=row['id'],source_question=row['question'],
                           views=views,plans=plans,status='applicable' if plans else 'insufficient_structure'))
    return result

def index(rows):
    result={}
    for entry in catalogue(rows):
        for p in entry['plans']:
            result.setdefault(key(p['question']),[]).append(p)
    return result

def compatible(state,row):
    from .excel_language import constraint_reason
    from .lexical_constraints import missing
    from .rules import entities
    from .scope import unsupported_terms
    from .relevance import condition_reason
    q=state['effective_query']
    if region_reason(q,row) or condition_reason(q,row) or constraint_reason(q,row) or missing(state,row):return False
    if unsupported_terms(state['question'],{'evidence_tokens':set(norm(row['question']+' '+row['answer']).split())},row):return False
    skins=lambda text:{norm(term) for kind,term in entities(text) if kind=='skin'}
    # An omitted skin condition is not permission to generalize it.
    if skins(q)!=skins(row['question']):return False
    return True

def text_of(parts,polished=True):
    texts=[source_wording.polish(p['text'])[0] if polished else p['text'] for p in parts]
    return '\n'.join(text.strip().rstrip('; ,')+('' if text.endswith(('.',':','!','?')) else '.') for text in texts)

def answer_text(p):
    polished=p.get('version')!=LEGACY_VERSION
    main=text_of(p['direct'],polished=polished);extra=[];previous=None
    if p['kind']=='frequency':
        main=re.sub(r'^(?:với )?tần suất (?:hợp lý )?','',main,flags=re.I)
        main='Về tần suất thực hiện: '+main
    for item in p['supplement']:
        text=source_wording.polish(item['text'])[0] if polished else item['text']
        label=LABELS.get(item['facet'],'Thông tin liên quan')
        if item['facet']=='frequency':
            text=re.sub(r'^(?:với )?tần suất (?:hợp lý )?','',text,flags=re.I)
        # A source heading already introduces the following list. Never turn
        # every list item into a new paragraph with a repeated generic label.
        if text.endswith(':'):
            extra.append(text);previous='heading';continue
        if previous=='heading' or re.match(r'^(?:\d+[.)]|[-•])',text):
            extra.append(text);previous='heading';continue
        rendered=text.rstrip(' ,;')+('' if text.endswith(('.',':','!','?')) else '.')
        if previous==label:
            extra[-1]+=' '+rendered
        else:
            # Avoid duplicating an explicit source label such as "Nguyên nhân:".
            labelled=bool(re.match(r'^(?:Lưu ý|Nguyên nhân|Công dụng|Tác dụng|Cách dùng)\s*:',text,re.I))
            extra.append(rendered if labelled else label+': '+rendered)
        previous=label
    return main+'\n'+'\n'.join(extra)

def select(state,model):
    matches=state.get('supplement_matches',[])
    if not matches:return None
    candidates=[];allowed={r['id']:r for r in model['rows']};params=model['params']
    ranked={c['row']['id']:c for c in state.get('ranked',[])}
    for projection in matches:
        row=allowed.get(projection['source_id']);candidate=ranked.get(projection['source_id'])
        if not row or not candidate or not compatible(state,row):continue
        if candidate['score']<params['threshold'] or candidate['cosine']<params['min_cosine']:continue
        p=plan(row,state['effective_query'])
        if p:candidates.append((candidate,p))
    if not candidates:return None
    # Conflicting parents for the same shortened intent remain ambiguous.
    if len({c['row']['answer'] for c,p in candidates})>1:return None
    candidate,p=max(candidates,key=lambda cp:cp[0]['score']);row=candidate['row']
    parts=p['direct']+p['supplement']
    return dict(answer=answer_text(p),source_id=row['id'],source_ids=[row['id']],candidate_id=row['id'],
                source_answers=[dict(row)],claims=[dict(text=s['text'],sources=[dict(source_id=row['id'],start=s['start'],end=s['end'])],facets=[s['facet']]) for s in parts],
                supplement_plan=p,accepted=True,status='answered',reason='short_question_with_related_source',
                source_edits=source_wording.source_edits(row['id'],parts),
                selection_proof=dict(method='train_question_projection',key=list(key(state['effective_query'])),source_id=row['id'],source_checks='passed',thresholds=dict(params)),
                score=candidate['score'],answer_mode='rule-grounded-v1',requested_facets=[],missing_facets=[],supported_facets=[],
                components={k:candidate[k] for k in ('cosine','keyword','graph')})

def verify(result,rows):
    p=result.get('supplement_plan');allowed={r['id']:r for r in rows}
    if not p or p.get('version') not in (VERSION,LEGACY_VERSION):return False
    row=allowed.get(p['source_id'])
    expected_plan=plan(row,p['question']) if row else None
    if expected_plan:expected_plan['version']=p['version']
    if not row or expected_plan!=p or answer_text(p)!=result['answer']:return False
    if result.get('source_ids')!=[row['id']] or result.get('source_answers')!=[row]:return False
    parts=p['direct']+p['supplement']
    expected=[dict(text=s['text'],sources=[dict(source_id=row['id'],start=s['start'],end=s['end'])],facets=[s['facet']]) for s in parts]
    edits=source_wording.source_edits(row['id'],parts) if p['version']==VERSION else []
    return (result.get('claims')==expected and result.get('source_edits',[])==edits
            and all(row['answer'][s['start']:s['end']]==s['text'] for s in parts))
