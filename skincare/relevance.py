"""Literal evidence gates, derived only from the current fitting partition.

These rules do not infer product properties. A mention inside a catalogue is
not evidence that the catalogue answers a question about that named product.
"""
import re
import unicodedata
from .data import search_normalize
from .lexical_constraints import intent_terms

PROPER=re.compile(r'(?<![\w])(?:[A-Z][A-Za-z0-9]+)(?:[ \t-]+[A-Z][A-Za-z0-9]+)+')
COMMON=set('kem sua rua mat san pham cho da kho dau nhay cam cac loai nhung nao gi chi tiet ve thanh phan cong dung tac dung cach dung su tot khong cua va la co toi minh ban hay vui long gia bao nhieu tai sao nen khi dung thong tin huong dan'.split())
DETAIL=re.compile(r'\b(?:chi tiet|cu the|danh gia|review|thanh phan|cach dung|cach su dung|gia bao nhieu)\b')
AVOID_ACTION = r'(?:khong nen|khong duoc|can tranh) (?:dung|su dung|dap|boi|thoa)'
AVOID_WHEN = (
    rf'\b(?:khi nao|truong hop nao) (?:thi )?{AVOID_ACTION}\b'
    rf'|\b{AVOID_ACTION} .+? (?:khi nao|trong truong hop nao)\b'
)
FACETS={
 'ordering':(r'\b(?:truoc hay sau|truoc .+ hay .+ truoc)\b',r'\b(?:truoc|sau|thu tu|tiep theo)\b'),
 'quantity':(r'\b(?:luong .+ bao nhieu|bao nhieu .+ (?:du|boi|thoa)|thoa .+ bao nhieu)\b',r'\d|\b(?:ngon tay|dot ngon|hat dau|thia|muong|giot)\b'),
 'classification':(r'\b(?:phan loai|bao nhieu (?:loai|nhom|dang|kieu)|may (?:loai|nhom|dang|kieu)|co nhung (?:loai|nhom|dang|kieu)|chia (?:thanh|lam)|cac loai .+ la gi)\b',r'\b(?:phan (?:thanh|lam)|chia (?:thanh|lam)|phan loai|bao gom|gom (?:cac|nhung)|(?:co|gom) (?:\d+|hai|ba|bon|nam|sau|bay|tam|chin|muoi) (?:loai|nhom|dang|kieu))\b'),
 'count':(r'\b(?:bao nhieu|may) (?:loai|nhom|dang|kieu)\b',r'\b(?:\d+|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi) (?:loai|nhom|dang|kieu)\b'),
 'definition':(r'\b(?:la gi|dinh nghia)\b',r'\bla\b'),
 'recognition':(
     r'\b(?:cach nhan biet|nhan biet (?:nhu )?the nao|dau hieu nhan biet)\b',
     r'\b(?:cach nhan biet|dau hieu|bieu hien|co dac diem|kich thuoc|nhan ho)\b'),
 'adverse':(r'\b(?:tac dung phu|tac hai|rui ro|nguy co|gay kich ung|gay di ung)\b',r'\b(?:tac dung phu|tac hai|rui ro|nguy co|kich ung|di ung|bong troc|kho rat|do rat|man do)\b'),
 'benefits':(r'\b(?:cong dung|loi ich|co tac dung gi|tac dung cua|giup gi)\b',r'\b(?:giup|cong dung|tac dung|cai thien|duong am|lam sang|bao ve|giam|ho tro)\b'),
 'contraindication':(r'\b(?:chong chi dinh|ai khong nen|khong duoc dung|tranh dung cho|(?:can|nen) tranh (?:nhung|cac) (?:loai|thanh phan|san pham))\b' + '|' + AVOID_WHEN,r'\b(?:chong chi dinh|khong nen|khong duoc|tranh|than trong|khong phu hop)\b'),
 'price':(r'\b(?:gia bao nhieu|gia tien|gia ban|bao nhieu tien)\b',r'\b(?:vnd|dong|gia ban|gia tien)\b|\d[\d., ]*\s*(?:₫|đ|vnd|dong|usd)'),
 'usage':(r'\b(?:cach dung|cach su dung|dung nhu the nao|boi nhu the nao)\b',r'\b(?:cach dung|cach su dung|huong dan|boi|thoa|su dung|dung vao|lan moi ngay|buoi sang|buoi toi)\b'),
 'composition':(r'\b(?:bang thanh phan|thanh phan cua|gom nhung thanh phan|chua nhung thanh phan)\b',r'\b(?:thanh phan|chua|cong thuc|ket hop)\b'),
}
FACET_LABELS={'classification':'phân loại','count':'số lượng loại/nhóm','definition':'định nghĩa','adverse':'tác dụng phụ/rủi ro','benefits':'công dụng','contraindication':'chống chỉ định','price':'giá','usage':'cách sử dụng','composition':'thành phần'}
FACET_LABELS.update(causes='nguyên nhân',ordering='thứ tự sử dụng',quantity='lượng sử dụng')
FACET_LABELS['recognition'] = 'cách nhận biết'

# Product categories observed in fitting questions. Match objects independently
# of ingredients: an ingredient in a face mask does not describe a lip balm.
PRODUCT_CATEGORIES=(r'(?:sua|gel) rua mat',r'toner|nuoc hoa hong',r'xit khoang',r'mat na',r'son duong',r'sua duong the',r'kem (?:duong )?mat',r'kem chong nang',r'kem duong am',r'serum',r'(?:sua|gel) tam',r'kem (?:duong )?tay')
def product_categories(text):
    return {i for i,pattern in enumerate(PRODUCT_CATEGORIES) if re.search(r'\b(?:'+pattern+r')\b',text)}


def fallback_scope_reason(question, row):
    """Keep explicit request slots when a nearby workbook row supplies the answer."""
    from .answer_contracts import frame, primary_supported
    query = search_normalize(question)
    source = search_normalize(row["question"])
    if query == source:
        return None
    asked = product_categories(query)
    offered = product_categories(source)
    if asked and offered and not asked <= offered:
        return "fallback_product_category_mismatch"
    acne_type = re.search(r"\bmun (?:dau den|dau trang|viem nang|viem|boc|nang)\b", query)
    if acne_type and f" {acne_type[0]} " not in f" {source} ":
        return "fallback_acne_type_missing"
    answer = search_normalize(row["answer"])
    brands = {
        search_normalize(token) for token in re.findall(
            r"\b[A-Z][a-z]+[A-Z][A-Za-z]+\b", question
        )
    }
    if any(f" {brand} " not in f" {source} {answer} " for brand in brands):
        return "fallback_named_subject_mismatch"
    if re.search(r"\bmat na (?:cho|danh cho) (?:da )?mat\b", query) and "lips" in application_regions(row["answer"]):
        if not re.search(r"\b(?:da mat|khuon mat|toan mat)\b", answer):
            return "fallback_application_region_mismatch"
    if re.search(r"\bkhac nhau\b", query):
        acids = set(re.findall(r"\b(?:aha|bha|pha)\b", query))
        if not acids <= set(re.findall(r"\b(?:aha|bha|pha)\b", answer)):
            return "fallback_comparison_subject_missing"
    definition = re.fullmatch(r"(?:the nao la (.+)|(.+) the nao thi goi la (.+))", query)
    if definition:
        subject = definition[1] or definition[3]
        if not primary_supported(row, f"{subject} là gì?"):
            return "fallback_definition_missing"
    elif frame(question)["intent"] == "definition" and not primary_supported(row, question):
        return "fallback_definition_missing"
    if re.search(r"\b(?:mai mai|vinh vien)\b", query) and not re.search(r"\b(?:mai mai|vinh vien|tam thoi)\b", answer):
        return "fallback_duration_missing"
    if re.search(r"^dung .+ the nao cho dung$", query) and not re.search(r"\b(?:huong dan|cach dung|boi|thoa|tan suat|theo nhan)\b", answer):
        return "fallback_usage_missing"
    if re.search(r"\bkhong nen lam gi\b", query) and "khong nen" not in source and not re.search(r"\b(?:tranh|khong nen|khong duoc)\b", answer):
        return "fallback_avoidance_missing"
    return condition_reason(question, row)


def catalogue_focus(query):
    """Literal product category and purpose; no product facts or held-out text."""
    match=re.search(r'\b(?:cac|nhung) loai\s+(son duong(?: moi)?|sua rua mat|kem duong(?: am)?|kem chong nang|serum|toner|mat na(?: giay| ngu| dat set)?|san pham)\b(.*)',query)
    if not match:return None
    criterion=re.sub(r'^(?:de |giup |ho tro )','',match.group(2).strip())
    return dict(product=match.group(1),criterion=criterion)


def requested_facets(query):
    query=intent_terms(query)
    requested=[name for name,(pattern,_) in FACETS.items() if re.search(pattern,query)]
    if 'classification' in requested and 'definition' in requested:
        requested.remove('definition')
    if 'definition' in requested and 'dinh nghia' not in query:
        prefix=query.split(' la gi')[0]
        if any(re.search(FACETS[f][0],prefix) for f in requested if f!='definition'):
            requested.remove('definition')
    return requested


def query_subject(query):
    query=intent_terms(query)
    patterns=[r'^(.+?)\s+(?:co|duoc chia thanh|chia thanh)\s+(?:bao nhieu|may)\s+(?:loai|nhom|dang|kieu)\b',
              r'\b(?:bao nhieu|may) (?:loai|nhom|dang|kieu) (.+)',
              r'^(?:cong dung|loi ich|tac dung phu|tac dung|cach su dung|cach dung|dinh nghia|phan loai|thanh phan)(?: (?:noi bat|chinh|thuong gap|pho bien))? (?:cua )?(.+)',
              r'^(.+?) (?:la gi|co tac dung gi|co cong dung gi|duoc phan loai|co nhung loai)\b']
    for pattern in patterns:
        match=re.search(pattern,query)
        if match:
            subject=re.split(r'\b(?:trong|duoc|nhu the nao|the nao|ra sao|la gi|va|co)\b',match.group(1))[0].strip()
            if subject and subject not in ('san pham','my pham','thanh phan'):return subject
    return None

def facet_coverage(state,row):
    requested=requested_facets(state['normalized'])
    # The question is not evidence that its answer actually covers that intent.
    answer=intent_terms(search_normalize(row['answer']))
    missing=[name for name in requested if not re.search(FACETS[name][1],answer)]
    if 'classification' in requested and not re.search(r'\b(?:loai|nhom|dang|kieu|phan loai)\b',answer):
        if 'classification' not in missing:missing.append('classification')
    subject=query_subject(state['normalized'])
    if 'classification' in requested and subject:
        linked=(r'\b'+re.escape(subject)+r'\b\s+(?:(?:duoc|thuong|co the)\s+)*(?:chia|phan loai|phan thanh|gom cac (?:loai|nhom|dang|kieu)|bao gom cac (?:loai|nhom|dang|kieu)|co (?:\d+|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi) (?:loai|nhom|dang|kieu))\b|\b(?:loai|nhom|dang|kieu)\s+'+re.escape(subject)+r'\b')
        if not re.search(linked,answer) and 'classification' not in missing:missing.append('classification')
    # A number of skin types/steps elsewhere is not a count of the asked subject.
    if 'count' in requested:
        subject=query_subject(state['normalized'])
        if subject:
            number=r'(?:\d+|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi) (?:loai|nhom|dang|kieu)'
            folded=''.join(c for c in unicodedata.normalize('NFD',row['answer'].lower().replace('đ','d')) if unicodedata.category(c)!='Mn')
            linked=(r'\b'+number+' '+re.escape(subject)+r'\b|\b'+re.escape(subject)+r'\b\s+(?:(?:duoc|co the|thuong)\s+)*(?:(?:chia|phan)\s+(?:thanh|lam)\s+'+number+r'\b|(?:co|gom|bao gom)\s+'+number+r'(?:\s+(?:chinh|khac nhau))?\s*(?:[:.;\n]|$))')
            focused=(subject in search_normalize(row['question']) and 'count' in requested_facets(search_normalize(row['question'])) and re.search(r'^\s*(?:co|gom|bao gom)\s+'+number+r'\s*[:.;\n]',folded))
            if not (re.search(linked,folded) or focused) and 'count' not in missing:missing.append('count')
    if 'definition' in requested:
        from .answer_contracts import definition_supported
        explicit=definition_supported(row,query_subject(state['normalized']))
        if explicit:
            return requested,[f for f in missing if f!='definition']
        first=re.split(r'[.!?\n]',row['answer'],maxsplit=1)[0]
        normalized=search_normalize(first)
        if not re.search(r'\bla\b',normalized) or re.search(r'\b(?:cong dung|tac dung)\b.*\bla\b',normalized):
            if 'definition' not in missing:missing.append('definition')
        subject=query_subject(state['normalized'])
        source_definition='definition' in requested_facets(search_normalize(row['question']))
        linked=subject and re.search(r'\b'+re.escape(subject)+r'\s+la\b',normalized)
        if not linked and not source_definition and 'definition' not in missing:missing.append('definition')
    return requested,missing

def derive_names(rows):
    names=set()
    for row in rows:
        for phrase in PROPER.findall(row['question']+'\n'+row['answer']):
            n=search_normalize(phrase)
            if len(set(n.split())-COMMON)>=2: names.add(n)
    return sorted(names,key=lambda s:(-len(s),s))

def named_subjects(question,model):
    n=' '+search_normalize(question)+' '
    found=[]
    for name in model['named_phrases']:
        if ' '+name+' ' in n and not any(name in prior for prior in found): found.append(name)
    # Unknown, explicitly capitalized product/ingredient words must not disappear
    # just because the TF-IDF vectorizer lacks them. No vocabulary from test140.
    unknown=[]
    for token in re.findall(r'(?<!\w)[A-Z][A-Za-z0-9]{2,}(?!\w)',question):
        t=search_normalize(token)
        if t not in COMMON and t not in model['evidence_tokens']: unknown.append(t)
    return found,sorted(set(unknown))

def application_regions(text):
    """Explicit application sites, independent of shared treatment vocabulary."""
    # Accent folding conflates môi/mới/mỗi and mặt/mắt. Detect unambiguous
    # Vietnamese forms before using narrowly contextualized unaccented forms.
    raw=unicodedata.normalize('NFC',text).casefold()
    patterns={'face':r'\b(?:da mặt|khuôn mặt|rửa mặt|toàn mặt|vùng mặt|da mat|khuon mat|rua mat|toan mat)\b',
              'lips':r'\b(?:môi(?!\s+(?:trường|giới|sinh)\b)|lip balm|lip scrub)\b',
              'body':r'\b(?:cơ thể|toàn thân|dưỡng thể|da tay|da chân|toan than|body|duong the|da chan|(?:cho|tren|da) co the)\b',
              'eyes':r'\b(?:vùng mắt|quanh mắt|mí mắt|kem mắt|quanh mat|mi mat|kem mat)\b'}
    found={site for site,pattern in patterns.items() if re.search(pattern,raw)}
    if re.search(r'\bmoi\b',raw) and (re.search(r'\b(?:son duong|duong|da|cho) moi\b|\bmoi (?:kho|nut|tham)\b',raw) or re.fullmatch(r'(?:con |vay )?moi(?: thi sao)?[?!.]*',raw)):
        found.add('lips')
    return found


def region_reason(query,row):
    if re.search(r'\bmồi\b', unicodedata.normalize('NFC', query), re.I) and (
            'lips' in application_regions(row['question']) | application_regions(row['answer'])):
        return 'application_region_mismatch'
    asked=application_regions(query)
    if not asked:return None
    question_sites=application_regions(row['question'])
    answer_sites=application_regions(row['answer'])
    if question_sites and asked.isdisjoint(question_sites):return 'application_region_mismatch'
    if asked <= question_sites and (not answer_sites or asked <= answer_sites):return None
    # A passing mention in another site's answer is insufficient. Require a
    # complete sentence explicitly focused on the requested site.
    sentences=re.split(r'[.!?\n]+',row['answer'])
    comparison=r'\b(?:khác|so với|so sánh|phân biệt|giống)\b'
    if (len(asked)>1 and asked <= question_sites and asked <= answer_sites
            and re.search(comparison,query,re.I) and re.search(comparison,row['question'],re.I)
            and any(asked <= application_regions(s) and re.search(comparison,s,re.I) for s in sentences)):
        return None
    if all(any(application_regions(s)=={site} for s in sentences) for site in asked):return None
    return 'application_region_mismatch'


def application_events(normalized):
    """Extract an explicit stage and its event without equating different stages."""
    actions = r'rua mat|tay trang|tay te bao chet|dap mat na|cao rau|tam'
    events = set(re.findall(rf'\b(truoc|sau)\s+(?:khi\s+)?({actions})\b', normalized))
    events.update(('sau', action) for action in re.findall(rf'\b({actions})\s+xong\b', normalized))
    return events


def condition_reason(query,row):
    """Explicit skin states cannot disappear in a generic, nearby answer."""
    from .question_forms import causal_proposition
    q=search_normalize(causal_proposition(query) or query)
    source_question=search_normalize(causal_proposition(row['question']) or row['question'])
    source=source_question+' '+search_normalize(row['answer'])
    if q != source_question:
        requested_events = application_events(q)
        supported_events = application_events(source)
        if len({stage for stage, _ in requested_events}) == 1 and not requested_events <= supported_events:
            return 'application_event_evidence_missing'
    if re.search(AVOID_WHEN,q) and q!=source_question and not re.search(FACETS['contraindication'][0],source_question):
        return 'avoidance_circumstances_missing'
    # These are proposition-level conditions. A trailing yes/no "không"
    # does not negate them. Opposite or absent evidence cannot answer them.
    for condition in (
        r'\bkhong chua [a-z0-9]+\b',
        r'\b(?:khong )?boi (?:\w+ ){1,5}qua dem\b',
        r'^(?:neu )?khong (?:liem|can|boc|nan|cay) (?:moi|mun)\b',
    ):
        explicit=re.search(condition,q)
        if explicit:
            target=source_question if 'qua dem' in explicit[0] else source
            if explicit[0].removeprefix('neu ') not in {
                match[0].removeprefix('neu ') for match in re.finditer(condition,target)
            }:
                return 'explicit_action_condition_missing'
    for match in re.finditer(r'\b(?:da(?: mat)?|vung da) (?:(?:dang|vua|moi|bi)\s+)+([^?.,;]+)',q):
        condition=re.split(r'\b(?:thi|co|can|nen|duoc|khong|hay)\b',match[1])[0].strip()
        if condition and ' '+condition+' ' not in ' '+source+' ':
            return 'explicit_skin_state_missing'
    return None


def evidence_reason(state,row,check_facets=True):
    condition=condition_reason(state.get('effective_query',state['normalized']),row)
    if condition:return condition
    region=region_reason(state.get('effective_query',state['normalized']),row)
    if region:return region
    query=search_normalize(state.get('effective_query',state['normalized']))
    # Advice conditioned on another action is not a general necessity answer.
    condition=r'\b(?:truoc khi|sau khi)\b'
    if re.search(condition,search_normalize(row['question'])) and not re.search(condition,query) and query!=search_normalize(row['question']):
        return 'application_circumstance_missing'
    from .excel_language import constraint_reason
    constraint=constraint_reason(state.get('effective_query',state['normalized']),row)
    if constraint:return constraint
    q=state['normalized']; rq=search_normalize(row['question'])
    # Necessity/recommendation needs an explicit conclusion, not a product
    # description that merely contains the same treatment words.
    decision=bool(re.search(r'\bco (?:can|nen)\b|^(?:can|nen)\b.+\bkhong$',q))
    conclusion=re.search(r'\b(?:cần|nên|phụ thuộc|tùy theo)\b|^\s*(?:có|không)\s*[,.:!]',row['answer'],re.I)
    if q!=rq and decision and not conclusion:
        return 'decision_conclusion_missing'
    if q!=rq and decision:
        from .rules import entities
        topics=[search_normalize(term) for kind,term in entities(q) if kind=='topic']
        # A "cần/nên" about cleansing elsewhere in a paragraph does not
        # establish that exfoliation is necessary. Link conclusion and action
        # inside the same source sentence, retaining that sentence's conditions.
        sentences=re.split(r'[.!?;\n]',row['answer'])
        concluded=[search_normalize(s) for s in sentences if re.search(r'\b(?:cần|nên|phụ thuộc|tùy theo)\b|^\s*(?:có|không)\s*[,.:!]',s,re.I)]
        if any(not any(' '+topic+' ' in ' '+sentence+' ' for sentence in concluded) for topic in topics):
            return 'decision_action_missing'
    if q!=rq and not state.get('exact_match_ids'):
        from .lexical_constraints import missing
        if missing(state,row):return 'query_content_constraint_missing'
    asked_products=product_categories(q);source_products=product_categories(rq)
    if q!=rq and asked_products and source_products and not asked_products<=source_products:
        return 'product_category_mismatch'
    # A causal question needs causal evidence, rather than advice on what to do
    # afterwards. Exact QA identity is preserved; no test-specific answers.
    from .question_forms import causal_proposition
    causal=bool(causal_proposition(state.get('effective_query',q)) or re.search(r'^(?:tai sao|vi sao|nguyen nhan)\b|\bla do dau\b',q))
    if q!=rq and causal:
        from .question_forms import signature
        query_key=signature(state.get('question',q));source_key=signature(row['question'])
        # "Why use a product?" and "Why does it cause a symptom?" are both
        # causal grammar, but explain different propositions. Only equivalent
        # propositions qualify for a full answer. Other explicit source causal
        # excerpts still use causal_evidence.select with their partial limit.
        if not query_key or query_key!=source_key:return 'causal_evidence_missing'
    listing=catalogue_focus(q)
    if listing and q!=rq:
        source=' '+search_normalize(row['question']+' '+row['answer'])+' '
        if ' '+listing['product']+' ' not in source:return 'catalogue_product_mismatch'
        if listing['criterion'] and ' '+listing['criterion']+' ' not in source:return 'catalogue_purpose_missing'
        if not catalogue_focus(rq) or not re.search(r'^\s*\d+[.)]\s+',row['answer'],re.M):return 'product_catalogue_missing'
    subject=query_subject(q)
    if subject and ' '+subject+' ' not in ' '+search_normalize(row['question']+' '+row['answer'])+' ':
        return 'question_subject_mismatch'
    # Composition evidence is inappropriate for a free ingredient definition,
    # but not for a question explicitly about that product category itself.
    product_subject=subject and re.search(r'\b(?:san pham|my pham|mat na|kem|serum|toner|sua rua mat|son|xit khoang|tay trang|duong the)\b',subject)
    if q!=rq and subject and re.search(r'\b(?:chua|co chua)\b',rq) and not product_subject and not re.search(r'\bchua\b',subject):
        return 'subject_only_in_product_composition'
    # General sunscreen necessity does not answer whether to reapply it.
    reapply=r'\b(?:(?:boi|thoa|dung)\s+lai|re apply|reapply)\b'
    if re.search(reapply,q) and not re.search(reapply,search_normalize(row['answer'])):
        return 'reapplication_evidence_missing'
    if check_facets and facet_coverage(state,row)[1]: return 'intent_evidence_missing'
    if q==rq: return None  # Original text remains immutable; intent gate still applies.
    names=state.get('named_subjects',[])
    if state.get('unknown_named_terms'): return 'unknown_named_subject'
    text=' '+search_normalize(row['question']+' '+row['answer'])+' '
    if any(' '+name+' ' not in text for name in names): return 'named_subject_mismatch'
    for kind,term in state.get('entities',[]):
        if kind in ('skin','ingredient') and ' '+search_normalize(term)+' ' not in text:
            return kind+'_evidence_missing'
    entries=re.findall(r'^\s*\d+[.)]\s+(.+)',row['answer'],re.M)
    if names and len(entries)>=2 and not all(' '+name+' ' in ' '+rq+' ' for name in names):
        # A product appearing in only one entry of a multi-product list is not
        # a focused answer about its properties, even when its name matches.
        hits=[i for i,line in enumerate(entries) if any(' '+name+' ' in ' '+search_normalize(line)+' ' for name in names)]
        if len(hits)==1: return 'named_subject_only_listed'
    if not names and DETAIL.search(q) and len(entries)>=2 and not DETAIL.search(rq):
        # Detail requests cannot be satisfied by a bare product catalogue.
        if all(not re.search(r'[:;]',line) for line in entries) and sum(bool(PROPER.search(line)) for line in entries)>=2:
            return 'details_not_in_catalogue'
    return None
