"""Literal answer contracts fitted only from the loaded 520 records.

An answer heading supplies evidence for an intent; a similar question alone
does not. Main actions and before/after circumstances are separate slots.
No pretrained model, API, held-out text, source-ID exception or new domain fact.
"""
import re,unicodedata
from functools import lru_cache
from .data import search_normalize as norm
from .question_forms import signature,surface
from . import source_wording
from .lexical_constraints import intent_terms

VERSION='explicit-answer-contract-v1'
VERBS=r'thay the|su dung|ket hop|nan|dap|boi|thoa|dung|rua|tay|chon|uong|duong|massage|lot|chai|liem|cham'
COMBINATION = re.compile(r'\b(?:ket hop|phoi hop|(?:dung|boi|thoa) chung|cung luc)\b')
ORDER_QUESTION = re.compile(
 r'\b(?:thu tu (?:dung|su dung|boi|thoa|cac buoc)|truoc(?: .{1,65})? hay sau|sau(?: .{1,65})? hay truoc)\b'
)
DECISION_ACTIONS = (
 (r'\bthay (?:the|cho|duoc|kem|sua|toner|xit)\b', r'\bthay (?!doi\b|vi\b)\w+'),
 (r'\btay trang\b', r'\b(?:tay trang|lam sach)\b'),
 (r'\b(?:rua (?:mat |lai |sach )?bang nuoc|rua (?:mat )?lai)\b',
  r'\b(?:rua (?:mat |lai |sach )?bang nuoc|rua (?:mat )?lai)\b'),
 (r'\b(?:(?:thay doi|doi|thay) (?:cach|quy trinh)|quy trinh .{1,20} co can thay doi)\b',
  r'\b(?:(?:thay doi|doi|thay|giu) (?:cach|quy trinh)|khong doi hoi .{0,15}quy trinh)\b'),
)


def combination_request(question):
 """Distinguish combining items from using the same item at multiple sites."""
 from .relevance import application_regions, product_categories
 normalized = norm(question)
 shared_across_sites = (
  bool(re.search(r'\bdung chung .{1,70} cho (?:ca )?', normalized))
  and len(product_categories(normalized)) == 1
  and len(application_regions(question)) >= 2
 )
 return bool(not shared_across_sites and not ORDER_QUESTION.search(normalized)
             and COMBINATION.search(normalized) and not re.search(
  r'\b(?:dung chung (?:mot (?:loai|san pham)|cung mot)|(?:cung mot|mot loai) .{1,75} cho ca)\b', normalized) and not re.search(
  r'\b(?:co (?:can|nen) (?:thay doi|doi|thay) (?:cach|quy trinh)|quy trinh .{1,20} co can thay doi)\b', normalized))


def combination_subjects(question):
 """Identify separately named ingredients or product categories, keeping unknowns unresolved."""
 from .rules import entities
 from .relevance import PRODUCT_CATEGORIES, product_categories
 query = norm(question)
 ingredients = {norm(term) for kind, term in entities(question) if kind == 'ingredient'}
 if len(ingredients) >= 2:
  return tuple(r'\b'+re.escape(term)+r'\b' for term in sorted(ingredients))
 categories = product_categories(query)
 if len(categories) >= 2:
  return tuple(r'\b(?:'+PRODUCT_CATEGORIES[index]+r')\b' for index in sorted(categories))
 return ()
HEADINGS={
 'definition':r'khái niệm|định nghĩa','recognition':r'cách nhận biết|dấu hiệu|biểu hiện',
 'causes':r'nguyên nhân|lý do','benefits':r'công dụng(?: chính)?|tác dụng(?: chính)?|lợi ích',
 'usage':r'cách (?:dùng|sử dụng)|hướng dẫn(?: sử dụng)?|quy trình(?: phổ biến)?',
 'precautions':r'lưu ý|chống chỉ định|nhược điểm','composition':r'thành phần(?: nổi bật| chính)?',
 'frequency':r'tần suất(?: sử dụng)?','location':r'vị trí(?: thường gặp)?'}
LABELS={k:re.compile(r'^\s*(?:[-•]\s*)?(?:'+v+r')\s*:\s*',re.I) for k,v in HEADINGS.items()}
DISPLAY={'definition':'Khái niệm','recognition':'Cách nhận biết','causes':'Nguyên nhân',
         'benefits':'Công dụng','usage':'Cách dùng','precautions':'Lưu ý',
         'composition':'Thành phần','frequency':'Tần suất','location':'Vị trí'}

def subject_key(text):
 text=unicodedata.normalize('NFD',text.casefold().replace('đ','d'))
 return ' '.join(''.join(c for c in text if unicodedata.category(c)!='Mn').split()).rstrip('?!')

@lru_cache(maxsize=16384)
def frame(text):
 raw=surface(text);q=intent_terms(norm(raw));sig=signature(text);kind='lookup';subject=None
 from .question_forms import causal_proposition
 causal=causal_proposition(text)
 if causal:
  kind='causes';subject=sig[1] if sig and sig[0]=='causes' else causal
 elif re.match(r'^(?:tai sao|vi sao|nguyen nhan)\b',q):
  kind='causes'
  m=re.match(r'^(?:nguyen nhan(?: (?:gay ra|gay|cua|lam|khien))?|tai sao|vi sao)\s+(.+)',raw)
  if sig:subject=re.sub(r'\s+là gì$','',sig[1])
  # Accent-preserving grammar for the common "nguyên nhân của X là gì".
  m=re.match(r'^(?:nguyên nhân(?: (?:gây ra|gây|của|làm|khiến))?|tại sao|vì sao)\s+(.+?)(?: là gì)?$',raw)
  if m:subject=m[1]
 elif re.search(r'\bco the\b.*\b(?:bang cach nao|nhu the nao|the nao)$',q):kind='usage'
 elif ORDER_QUESTION.search(q):kind='usage'
 elif re.search(r'\bbao lau mot lan\b',q):kind='frequency'
 elif re.search(r'\b(?:co the )?gay (?:kich ung|di ung)\b',q) and not re.search(r'\bco (?:nen|can)\b',q):kind='adverse'
 elif re.search(r'\b(?:co (?:nen|can|duoc)|co bat buoc|co can thiet|co thay the)\b|^(?:can|nen)\b.+\bkhong$|\b(?:co )?(?:dung|boi|thoa|ket hop|thay)\b.+\bduoc khong$',q) or re.search(r'\bco the (?:'+VERBS+r')\b',q):kind='decision'
 elif re.search(r'\b(?:tan suat|bao nhieu lan|may lan)\b',q):kind='frequency'
 elif re.search(r'\b(?:tac dung phu|tac hai|rui ro|nguy co)\b',q):kind='adverse'
 elif re.search(r'\b(?:chong chi dinh|ai khong nen)\b',q):kind='contraindication'
 elif sig:kind,subject=sig
 else:
  m=re.match(r'^(.+?) là (?:da )?như thế nào$',raw)
  if m:kind='definition';subject=m[1]
 # A question ending in "là gì" can ask for a procedure or mistakes,
 # rather than a definition of its whole preceding clause.
 if kind in ('definition','lookup') and re.search(r'\b(?:sai lam|loi can tranh)\b',q):kind='precautions';subject=None
 elif kind in ('definition','lookup','usage') and re.search(r'^(?:cach (?:xu ly|bao quan)|.*\b(?:cac buoc|thu tu)\b)',q):kind='usage';subject=None
 if kind=='recognition' and sig:subject=sig[1]
 if kind=='lookup':
  for intent,pattern in [('precautions',r'\b(?:luu y|chong chi dinh)\b'),('benefits',r'\b(?:cong dung|loi ich|tac dung)\b'),('composition',r'\bthanh phan\b'),('usage',r'^cach (?:dung|su dung)\b')]:
   if re.search(pattern,q):kind=intent;break
 actions=[]
 if kind=='decision':
  m=re.search(r'\b(?:co (?:nen|can|the|duoc)|co bat buoc)(?: thiet)?(?: phai| duoc)?\s+(.+)',q)
  predicate=m[1] if m else q
  verb=re.search(r'\b('+VERBS+r')\b',predicate)
  if verb:actions=[verb[1].replace('su dung','dung').replace('thoa','boi')]
 stage='after' if re.search(r'\b(?:sau khi|sau .{0,45} xong|vua .{0,45} xong|moi .{0,45} xong)\b',q) else 'before' if re.search(r'\btruoc khi\b',q) else None
 event=re.fullmatch(r'(.+?) sau khi (.+)',norm(subject or ''))
 if causal and event:stage='after'
 return dict(intent=kind,subject=subject,key=(kind,subject_key(subject)) if subject else None,actions=actions,stage=stage,
             phenomenon=event[1] if event else None,condition_event=event[2] if event else None,
             negations=re.findall(r'\b(?:khong|chua|chang|tranh)\b',norm(subject or '')))

def sections(row):
 parts=[];current=None;offset=0
 for line in row['answer'].splitlines(keepends=True):
  hit=next(((kind,pattern.match(line)) for kind,pattern in LABELS.items() if pattern.match(line)),None)
  if hit:
   if current:parts.append(current)
   kind,match=hit
   current=dict(intent=kind,start=offset+match.end(),end=offset+len(line.rstrip()),proof='explicit_answer_heading')
  elif current:current['end']=offset+len(line.rstrip())
  offset+=len(line)
 if current:parts.append(current)
 for part in parts:part['text']=row['answer'][part['start']:part['end']]
 return [p for p in parts if p['text'].strip()]

def named_definitions(row):
 """Independent X-is-Y assertions whose X is literal in the source question.

This is useful for multi-object sources. Unlabeled cross-paragraph warnings or
skin/temporal conditions make such extraction unsafe, so those stay manual.
"""
 from .rules import entities
 if frame(row['question'])['stage'] or any(k=='skin' for k,t in entities(row['question'])):return []
 if re.search(r'(?im)^\s*(?:tuy nhiên|nếu|không nên|tránh)\b',row['answer']):return []
 result=[];offset=0;question=' '+norm(row['question'])+' '
 for line in row['answer'].splitlines(keepends=True):
  for m in re.finditer(r'(?<!\w)([A-ZÀ-Ỹ][\w -]{0,80}?)\s+là\s+',line):
   subject=m[1].strip();key=norm(subject)
   if not subject[:1].isupper() or len(key.split())>8:continue
   if re.search(r'\b(?:nguyen nhan|tac dung|cong dung|loi ich|dieu nay|day|no|chung|neu|khi|vi|nen|can)\b',key):continue
   if re.match(r'(?:đối tượng|nhóm người|người có|thành phần chính (?:của|trong))\b',line[m.end():],re.I):continue
   if not re.search(r'(?<![\w+/%-])'+re.escape(subject_key(subject))+r'(?![\w+/%-])',subject_key(row['question'])):continue
   end=len(line.rstrip());start=m.start(1)
   result.append(dict(subject=subject,intent='definition',start=offset+start,end=offset+end,
                      text=line[start:end],proof='literal_named_definition_in_answer_and_question'))
  offset+=len(line)
 return result

@lru_cache(maxsize=2048)
def _profile(question,answer):
 row=dict(question=question,answer=answer)
 f=frame(row['question']);parts=sections(row)
 first=row['answer'].split('\n',1)[0]
 if f['intent']=='definition' and not any(p['intent']=='definition' for p in parts) and definition_clause(first,f['subject']):
  end=row['answer'].rfind('\n',0,parts[0]['start']) if parts else len(row['answer'])
  if end<0:end=0
  if end:
   text=row['answer'][:end].rstrip()
   parts.insert(0,dict(intent='definition',start=0,end=len(text),text=text,proof='literal_definition_in_answer'))
 return dict(frame=f,parts=parts,named_definitions=named_definitions(row))

def profile(row):return _profile(row['question'],row['answer'])

def definition_clause(text,subject):
 first=norm(re.sub(r'\([^)]*\)','',text))
 if re.match(r'^(?:day la|la|con goi|hay con goi)\b',first):return True
 if not subject:return False
 if re.search(r'[+/%]',subject):
  literal=subject_key(re.sub(r'\([^)]*\)','',text))
  if not literal.startswith(subject_key(subject)+' '):return False
 core=re.sub(r'^(?:ky thuat|phuong phap|quy trinh|khai niem)\s+','',norm(subject))
 core=re.sub(r'\s+trong (?:my pham|cham soc da|skincare)$','',core)
 prefix=r'(?<!\w)(?:(?:ky thuat|phuong phap|quy trinh|khai niem)\s+)?'+re.escape(core)
 relation=re.search(prefix+r'\s+(?:cho da\s+)?(?:(?:chinh|cung)\s+)?(?:hay [\w -]{1,45}\s+)?(?:la|bao gom|gom|co ten goi|co y nghia la|duoc hieu la|hay con goi|con goi|duoc tao thanh tu|duoc cau tao tu)\b',first)
 if relation:
  pre=first[:relation.start()]
  role_prefix=re.search(r'\b(?:tac dung|cong dung|loi ich|nguyen nhan|vai tro)\b.*\bcua\s*$',pre)
  role_predicate=re.match(r'\s*(?:doi tuong|thanh phan chinh (?:cua|trong))\b',first[relation.end():])
  if not role_prefix and not role_predicate:return True
 # A contrastive definition needs its positive explanation as well as what
 # the concept is not. Negated classification alone is insufficient.
 return bool(re.search(prefix+r'\s+khong phai la\b',first) and re.search(r'\b(?:trai lai day la|thuc chat .{0,25} la|ma la)\b',first))

def application_action_equivalent(left,right,left_text,right_text):
 if left==right:return True
 if not left or not right:return False
 if not set(left+right)<={'dung','boi','dap'}:return False
 from .relevance import product_categories
 a=product_categories(norm(left_text));b=product_categories(norm(right_text))
 return bool(a and a==b)

def fit(rows):
 profiles={row['id']:profile(row) for row in rows};index={};subjects=set()
 for row in rows:
  p=profiles[row['id']];f=p['frame']
  if f['subject'] and f['intent'] in ('recognition','definition'):
   subject=norm(f['subject'])
   if len(subject.split())<=8:subjects.add(subject)
  if f['subject']:
   for part in p['parts']:
    index.setdefault((part['intent'],subject_key(f['subject'])),[]).append(row['id'])
   definition=[part for part in p['parts'] if part['intent']=='definition']
   if f['intent']=='definition' and definition_procedure(p['parts'],definition):
    for label in ('phương pháp', 'quy trình', 'kỹ thuật'):
     index.setdefault(('definition',subject_key(label+' '+f['subject'])),[]).append(row['id'])
  for part in p['named_definitions']:
   index.setdefault(('definition',subject_key(part['subject'])),[]).append(row['id'])
 return dict(profiles=profiles,index={k:sorted(set(v)) for k,v in index.items()},subjects=sorted(subjects,key=len,reverse=True))

def matches(question,resource):
 key=frame(question)['key']
 return resource['index'].get(key,[]) if key else []

def definition_supported(row,subject):
 p=profile(row)
 return bool(subject and p['frame']['subject'] and subject_key(subject)==subject_key(p['frame']['subject'])
             and any(part['intent']=='definition' and definition_clause(part['text'],subject) for part in p['parts']))

def decision_conclusion(row, question):
 """Require a directive about the requested action, including a pair for combinations."""
 q = norm(question)
 actions = frame(question)['actions']
 operation = next((evidence for pattern, evidence in DECISION_ACTIONS if re.search(pattern, q)), None)
 pair = combination_request(question)
 if pair:
  subjects = combination_subjects(question)
  if len(subjects) < 2:
   return False
 modal = r'\b(?:khong (?:nen|can|duoc|the)|nen|can|co the|phai|tranh|hay)\b'
 action_forms = {'dung':r'(?:dung|su dung)', 'boi':r'(?:boi|thoa)', 'ket hop':r'(?:ket hop|phoi hop|dung chung)'}
 if not actions and operation is None:
  return False
 for sentence in re.split(r'[.!?;\n]', row['answer']):
  clause = norm(sentence)
  if pair and not all(re.search(subject, clause) for subject in subjects):
   continue
  match = re.search(modal, clause)
  if operation and re.search(operation, clause):
   if match or re.search(r'\bkhong (?:thay duoc|doi duoc|doi hoi)\b', clause):
    return True
  if operation:
   continue
  if not match:
   continue
  predicate = clause[match.end():].strip()
  if pair and not re.search(r'\b(?:ket hop|phoi hop|(?:dung|boi|thoa) chung|cung luc)\b', predicate):
   continue
  if any(re.match(action_forms.get(action, re.escape(action))+r'\b', predicate) for action in actions):
   return True
 return False


def primary_supported(row,question):
 """Do not let literal QA identity stand in for absent answer evidence."""
 q=frame(question);answer=row['answer'];first=re.split(r'\n|(?<=[.!?])\s+(?=[A-ZÀ-Ỹ])',answer,1)[0]
 if q['intent']=='definition':
  return definition_supported(row,q['subject'])
 if q['intent']=='decision':
  if not re.search(r'\b(?:cần|nên|có thể|phải|không thể|không bắt buộc|phụ thuộc|tùy theo|tránh)\b|\b(?:dùng|sử dụng) được\b|\bkhông (?:tự ý )?(?:nặn|dùng|bôi|thoa|đắp|tẩy|rửa)\b|^\s*(?:có|không)\s*[,.:!]',answer,re.I):return False
  if re.match(r'^\s*(?:có thể|có|không)\s*[,.:!]',answer,re.I):return True
  # Link the actual answer's directive to the asked action, not an action
  # occurring earlier as a temporal antecedent (e.g. after performing it).
  if q['actions']:
   conclusion=re.search(r'\b(?:nên|cần|có thể|phải|tránh)\s+(.+)',first,re.I)
   if conclusion:
    clause=norm(re.split(r'[,.!;]',conclusion[1],1)[0]);verb=re.match(r'(?:(?:duoc|thuong|chi)\s+)*('+VERBS+r')\b',clause)
    if verb and not application_action_equivalent(q['actions'],[verb[1].replace('su dung','dung').replace('thoa','boi')],question,answer):return False
  return True
 if q['intent']=='recognition':
  return any(p['intent']=='recognition' for p in profile(row)['parts']) or bool(re.search(r'\b(?:nhận biết|dấu hiệu|biểu hiện)\b',answer,re.I))
 return True

def definition_benefit_request(question):
 """Recognize two requested facets about one explicitly named subject."""
 from .relevance import query_subject
 normalized=norm(question)
 if not re.fullmatch(r'.+ la gi va co (?:tac dung|cong dung) gi',normalized):return None
 return query_subject(normalized)

def reason(question,row,resource=None):
 q=frame(question);source=frame(row['question'])
 if subject_key(surface(question))==subject_key(surface(row['question'])):return None
 # A shared cleansing topic does not license swapping the action or the event
 # that conditions the requested answer. Apply this to every request kind,
 # including duration and unclassified short questions, and again at persist.
 action_set=lambda text:set(re.findall(r'\b(?:rua mat|tay trang)\b',norm(text)))
 asked_actions=action_set(question);source_actions=action_set(row['question'])
 if asked_actions and source_actions and not asked_actions<=source_actions:return 'cleansing_action_mismatch'
 categories=lambda text:set(re.findall(r'\b(?:sua|gel|kem|dau|nuoc) (?:rua mat|tay trang)\b',norm(text)))
 asked_categories=categories(question);source_categories=categories(row['question'])
 if asked_categories and source_categories and not asked_categories<=source_categories:return 'cleansing_product_category_mismatch'
 def events(text):
  text=norm(text)
  result=set(re.findall(r'\b(sau|truoc)(?: khi)? (rua mat|tay trang)\b',text))
  result.update(('sau',action) for action in re.findall(r'\b(rua mat|tay trang) xong\b',text))
  return result
 asked_events=events(question);source_events=events(row['question'])
 if asked_events and source_events and not asked_events<=source_events:return 'cleansing_event_mismatch'
 if q['subject'] and re.search(r'[+/%]',q['subject']):
  names={subject_key(p['subject']) for p in named_definitions(row)}
  if source['subject']:names.add(subject_key(source['subject']))
  if subject_key(q['subject']) not in names:return 'symbolic_subject_mismatch'
 from .rules import entities
 skins=lambda text:{norm(term) for kind,term in entities(text) if kind=='skin'}
 asked_skins=skins(question);source_skins=skins(row['question'])
 if asked_skins and source_skins and asked_skins.isdisjoint(source_skins):return 'skin_subject_mismatch'
 if q['intent']=='decision':
  if q['actions'] and source['actions'] and not application_action_equivalent(q['actions'],source['actions'],question,row['question']):return 'main_action_mismatch'
  if source['stage'] and source['stage']!=q['stage']:return 'action_stage_mismatch'
 if resource:
  query=' '+norm(question)+' ';text=' '+norm(row['question']+' '+row['answer'])+' '
  asked=[]
  for subject in resource['subjects']:
   if ' '+subject+' ' in query and not any(subject in prior for prior in asked):asked.append(subject)
  if any(' '+subject+' ' not in text for subject in asked):return 'explicit_subject_missing'
 # Same topic is not evidence for a different main request. Explicit answer
 # sections/projections can prove a partial question, otherwise require the
 # source question to ask the same recognized intent.
 if q['intent'] not in ('lookup','decision') and source['intent'] not in ('lookup',q['intent']):
  p=profile(row)
  from . import supplemental
  if not any(part['intent']==q['intent'] for part in p['parts']) and not make_plan(row,question) and not supplemental.plan(row,question):
   subject=definition_benefit_request(question)
   if not (subject and q['intent']=='benefits' and source['intent']=='definition'
           and subject_key(source['subject'] or '')==subject and definition_supported(row,subject)):
    return 'primary_intent_mismatch'
 return None

def alias_question(row,intent):
 f=frame(row['question']);subject=f['subject']
 if not subject:return None
 return alias_for_subject(subject,intent)

def alias_for_subject(subject,intent):
 templates={'definition':'{s} là gì?','recognition':'Cách nhận biết {s}?',
            'causes':'Nguyên nhân của {s} là gì?','benefits':'Công dụng của {s} là gì?',
            'usage':'Cách dùng {s}?','precautions':'Lưu ý khi dùng {s}?','composition':'Thành phần của {s} là gì?'}
 return templates[intent].format(s=subject) if intent in templates else None

def supplementary_parts(parts, question, source, *, projected=False):
 """Keep linked sections only when their scope is supported by the request."""
 from .relevance import application_regions
 from .rules import entities
 request=frame(question)
 original=frame(source)
 related={'definition':{'recognition'},'recognition':{'definition'},
          'usage':{'frequency'}}.get(request['intent'],set())
 if request['stage']!=original['stage']:
  return []
 def skin_types(text):
  text=re.sub(r'\bda (?:mặt|toàn thân|cơ thể)\s+', 'da ', text, flags=re.I)
  return {term for kind,term in entities(text) if kind=='skin'}
 requested_skins=skin_types(question)
 requested_regions=application_regions(question)
 result=[]
 for part in parts:
  if part['intent'] not in related|{'precautions'}:
   continue
  text=part['text']
  if projected:
   # A heading in a comparison does not identify which item it refers to.
   key=surface(request['subject'])
   if not re.match(r'^'+re.escape(key)+r'(?:\s|[:,])',surface(text)):
    continue
  skins=skin_types(text)
  regions=application_regions(text)
  if requested_skins and skins and not skins<=requested_skins:
   continue
  if requested_regions and regions and not regions<=requested_regions:
   continue
  if request['stage'] and re.search(r'\b'+('truoc' if request['stage']=='after' else 'sau')+r' khi\b',norm(text)):
   continue
  result.append(part)
 return result

def definition_procedure(parts, direct):
 """Preserve a complete source sequence when the definition names its step count."""
 if len(direct)!=1:
  return []
 definition=norm(direct[0]['text'])
 count=re.search(r'\b(?:gom|co|theo) ([2-9]) buoc\b',definition)
 if not count or not re.search(r'\b(?:phuong phap|quy trinh|ky thuat)\b',definition):
  return []
 sequences=[]
 for part in parts:
  if part['intent']!='usage':
   continue
  text=part['text'].strip().rstrip('.')
  steps=re.split(r'\s*(?:➔|→)\s*',text)
  if len(steps)!=int(count[1]) or any(not step or re.search(r'[.!?;\n]',step) for step in steps):
   continue
  if any(re.search(r'\b(?:neu|truoc khi|sau khi|khong|ngan ngua|dieu tri)\b',norm(step)) for step in steps):
   continue
  sequences.append(part)
 return sequences if len(sequences)==1 else []

def make_plan(row,question):
 p=profile(row);q=frame(question)
 if not q['subject']:return None
 same_subject=bool(p['frame']['subject'] and subject_key(q['subject'])==subject_key(p['frame']['subject']))
 if not same_subject and q['intent']=='definition' and p['frame']['intent']=='definition' and p['frame']['subject']:
  wrapped=re.fullmatch(r'(?:phương pháp|quy trình|kỹ thuật) (.+)',surface(q['subject']))
  definition=[part for part in p['parts'] if part['intent']=='definition']
  same_subject=bool(wrapped and subject_key(wrapped[1])==subject_key(p['frame']['subject'])
                    and definition_procedure(p['parts'],definition))
 if not same_subject:
  named=[part for part in p['named_definitions'] if q['intent']=='definition' and subject_key(part['subject'])==subject_key(q['subject'])]
  if not named:return None
  direct=named[:1]
  extra=supplementary_parts(p['parts'],question,row['question'],projected=True)
  return dict(version=VERSION,source_id=row['id'],question=question,intent='definition',subject=direct[0]['subject'],direct=direct,supplement=extra,
              subject_reference=dict(source_id=row['id'],field='question',start=0,end=len(row['question']),text=row['question']))
 direct=[part for part in p['parts'] if part['intent']==q['intent']]
 if not direct:return None
 if q['intent']=='definition' and not all(definition_clause(part['text'],p['frame']['subject']) for part in direct):return None
 extra=supplementary_parts([part for part in p['parts'] if part not in direct],question,row['question'])
 if q['intent']=='definition' and q['stage']==p['frame']['stage']:
  extra+=definition_procedure(p['parts'],direct)
 return dict(version=VERSION,source_id=row['id'],question=question,intent=q['intent'],
             subject=p['frame']['subject'],direct=direct,supplement=extra,
             subject_reference=dict(source_id=row['id'],field='question',start=0,end=len(row['question']),text=row['question']))

def render(plan):
 def text(part):return source_wording.polish(part['text'])[0].strip()
 direct=[text(part) for part in plan['direct']]
 if plan['intent']=='definition' and re.match(r'^(?:là|còn gọi)\b',direct[0],re.I):
  subject=plan['subject'];subject=subject[:1].upper()+subject[1:]
  direct[0]=subject+' '+direct[0][:1].lower()+direct[0][1:]
 extras=[DISPLAY.get(part['intent'],'Thông tin liên quan')+': '+text(part) for part in plan['supplement']]
 return '\n'.join(direct+extras)

def respond(state,model,resource):
 ids=state.get('contract_match_ids',[])
 if not ids:return None
 from .relevance import region_reason,condition_reason
 from .excel_language import constraint_reason
 allowed={r['id']:r for r in model['rows']};ranked={c['row']['id']:c for c in state.get('ranked',[])};eligible=[]
 for sid in ids:
  row=allowed.get(sid);candidate=ranked.get(sid)
  if not row or not candidate:continue
  if state.get('exact_match_ids') and sid not in state['exact_match_ids']:continue
  if candidate['score']<model['params']['threshold'] or candidate['cosine']<model['params']['min_cosine']:continue
  query=state['effective_query']
  # This route requires an exact intent+subject projection backed by an actual
  # answer section. Cross-boundary n-grams such as "dùng <subject>" are grammar,
  # not extra evidence requirements; subject/condition gates remain mandatory.
  if reason(query,row,resource) or region_reason(query,row) or condition_reason(query,row) or constraint_reason(query,row):continue
  plan=make_plan(row,query)
  if plan:eligible.append((candidate,plan))
 if not eligible:return None
 if len({tuple(p['text'] for p in plan['direct']) for c,plan in eligible})>1:
  from .grounded import conflicts
  # Different wording is not itself conflicting evidence. Compare only the
  # proven direct clauses, preserving the original score/margin requirements.
  if any(conflicts(dict(id=left['source_id'],answer='\n'.join(p['text'] for p in left['direct'])),dict(id=right['source_id'],answer='\n'.join(p['text'] for p in right['direct'])))
         for i,(_,left) in enumerate(eligible) for _,right in eligible[i+1:]):return None
  scores=sorted((c['score'] for c,_ in eligible),reverse=True)
  if scores[0]-scores[1]<model['params']['min_margin']:return None
 candidate,plan=max(eligible,key=lambda pair:pair[0]['score']);row=candidate['row'];parts=plan['direct']+plan['supplement']
 return dict(answer=render(plan),source_id=row['id'],source_ids=[row['id']],source_answers=[dict(row)],
             claims=[dict(text=p['text'],sources=[dict(source_id=row['id'],start=p['start'],end=p['end'])],facets=[p['intent']]) for p in parts],
             contract_plan=plan,source_edits=source_wording.source_edits(row['id'],parts),answer_mode='rule-grounded-v1',
             selection_proof=dict(method='explicit_answer_section',key=list(frame(state['effective_query'])['key']),
                                  source_id=row['id'],subject_reference=plan['subject_reference']),
             accepted=True,status='answered',reason='explicit_answer_contract',score=candidate['score'],
             requested_facets=[plan['intent']],supported_facets=[plan['intent']],missing_facets=[])

def verify(result,rows):
 p=result.get('contract_plan');allowed={r['id']:r for r in rows}
 if not p or p.get('version')!=VERSION:return False
 row=allowed.get(p['source_id'])
 if not row or make_plan(row,p['question'])!=p or render(p)!=result['answer']:return False
 parts=p['direct']+p['supplement']
 claims=[dict(text=s['text'],sources=[dict(source_id=row['id'],start=s['start'],end=s['end'])],facets=[s['intent']]) for s in parts]
 return (result.get('source_ids')==[row['id']] and result.get('source_answers')==[row]
         and result.get('claims')==claims and result.get('source_edits',[])==source_wording.source_edits(row['id'],parts)
         and all(row['answer'][s['start']:s['end']]==s['text'] for s in parts))
