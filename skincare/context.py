"""Conservative, explicit per-request context. No global conversation memory."""
import re
from .data import search_normalize as normalize
from .scope import classify,skin_followup
from .rules import entities
from .relevance import FACETS,COMMON

ALTERNATIVE_REFERENCE = re.compile(
    r'(?:con |vay )?(?:(?:loai|san pham|thanh phan) (?:kia|khac|thu hai)|cai kia)'
    r'(?: thi)? (?:sao|the nao|ra sao|nhu the nao)(?: a| nhe)?'
)

def missing_aspect(question):
    """A conditional fragment is not an instruction to guess an answer facet."""
    from .question_forms import surface
    text=normalize(surface(question))
    if not re.search(r'\bthi sao$',text):return False
    body=re.sub(r'\s*thi sao$','',text)
    explicit=r'\b(?:tai sao|vi sao|nguyen nhan|la gi|cong dung|tac dung|loi ich|thanh phan gi|cach|nhu the nao|the nao|ra sao|bao lau|khi nao|luc nao|bao nhieu|co nen|co duoc|duoc khong|co tot|co an toan|gia|luu y|than trong|thu tu|tan suat|thoi diem|dau hieu|bieu hien|nhan biet|phan loai|quy trinh|luong dung|gi|nao)\b'
    if re.search(explicit,body):return False
    return bool(entities(body) or re.search(r'\b(?:san pham|thanh phan|nong do|su dung|dung|boi|thoa|da)\b',body))


def product_index(rows):
    """Index literal names in numbered source lists, not inferred properties."""
    result={}
    generic=COMMON|{'serum','gel','toner','cream','sunscreen','dung','lam','giup'}
    for row in rows:
        for name in re.findall(r'^\s*\d+[.)]\s+(.+)',row['answer'],re.M):
            name=name.strip().rstrip('.;')
            proper={normalize(t) for t in re.findall(r'\b[A-Z][A-Za-z0-9-]{2,}\b',name)}-generic
            if len(proper)<2 or not re.match(r'^(?:kem|serum|sữa|sua|nước|nuoc|gel|toner|neutrogena)\b',normalize(name)):
                continue
            key=normalize(name)
            item=result.setdefault(key,dict(name=name,source_ids=[]))
            if row['id'] not in item['source_ids']:item['source_ids'].append(row['id'])
    return result


def product_matches(question,index):
    text=' '+normalize(question)+' '
    matches=[]
    for key in sorted(index,key=len,reverse=True):
        if ' '+key+' ' in text and not any(key in prior for prior in matches):matches.append(key)
    return matches


def resolve(question,history,model,scope,products):
    result=dict(query=question,context_used=False,context_reason='current_turn_only',context_source_id=None,bare_product=False)
    if scope['scope'] in ('outside','professional','emergency'):
        result['context_reason']='current_scope_blocks_context';return result
    normalized=normalize(question)
    if ALTERNATIVE_REFERENCE.fullmatch(normalized):
        result.update(
            context_reason='ambiguous_alternative_subject',
            context_clarification='Bạn đang hỏi về loại sản phẩm hoặc thành phần nào? Bạn cho mình tên cụ thể nhé.',
        )
        return result
    from .relevance import application_regions
    current_regions=application_regions(question)
    bare=len(products)==1 and normalized==products[0]
    if bare:result['bare_product']=True
    if not history:return result
    # A new explicit application site wins over every previous referent.
    # Elliptical site switches may inherit the action, never the old site.
    if current_regions:
        previous_question=history[-1].get('question','')
        if re.fullmatch(r'(?:con |vay )?(?:da mat|moi|co the|toan than|vung mat)(?: thi sao)?',normalized):
            previous_regions=application_regions(previous_question)
            if len(previous_regions)==1:
                site=re.sub(r'^(?:con |vay )| thi sao$', '',normalized)
                prior=normalize(previous_question)
                switched=re.sub(r'\b(?:da mat|moi|(?:da |cho |tren )?co the|toan than|vung mat)\b',lambda m:site,prior)
                if switched!=prior:
                    result.update(query=switched,context_used=True,context_reason='explicit_region_action_followup')
        return result
    previous=history[-1]  # Never look past a topic change or an unanswered turn.
    if previous.get('local_presentation'):
        from .local_ollama import restore_base
        previous = restore_base(previous) or previous
    previous_question=previous.get('question','')
    previous_scope=classify(previous_question)['scope']
    if previous.get('reason')=='clinical_review_required' and re.fullmatch(r'(?:can luu y gi ve dieu do|(?:con |vay )?(?:phan )?(?:dinh nghia|tan suat|nguyen nhan|cong dung)(?: la gi| thi sao))',normalized):
        result.update(query=previous_question,context_used=True,context_reason='protected_topic_reference',protected_scope='professional')
        return result
    if previous_scope in ('outside','professional','emergency'):
        if previous_scope in ('professional','emergency') and re.fullmatch(r'(?:can luu y gi ve dieu do|(?:con |vay )?(?:phan )?(?:dinh nghia|tan suat|nguyen nhan|cong dung)(?: la gi| thi sao))',normalized):
            result.update(query=previous_question,context_used=True,context_reason='protected_topic_reference',protected_scope=previous_scope)
        return result
    # A request to repeat the immediately preceding information preserves that
    # actual question, including its conditions. An unrelated turn is a barrier.
    if re.fullmatch(r'(?:ban )?nhac lai (?:thong tin|cau tra loi) (?:vua roi|do)(?: giup (?:minh|toi))?(?: nhe)?',normalized):
        result.update(query=previous_question,context_used=True,context_reason='immediate_question_repeat',context_source_id=previous.get('source_id'))
        return result
    from .reference_updates import reference,verify
    if (previous.get('reason')=='cited_reference_update'
            and re.fullmatch(r'(?:nang vay )?co (?:can|nen) (?:boi|thoa) lai khong',normalized)
            and reference(previous_question) in ('sunscreen_duration','sunscreen_reapplication')
            and verify(previous)):
        result.update(query='Có cần thoa lại kem chống nắng không?',context_used=True,context_reason='cited_sunscreen_followup')
        return result
    source=next((r for r in model['rows'] if str(r['id'])==str(previous.get('source_id'))),None)
    from .grounded import verify_claims
    verified_render=(previous.get('answer_mode')=='rule-grounded-v1' and bool(previous.get('claims')) and source is not None and source['id'] in previous.get('source_ids',[]) and verify_claims(previous,model['rows']))
    grounded=source is not None and (previous.get('answer')==source['answer'] or verified_render) and (previous.get('accepted') or previous.get('status')=='answered')
    topic_source=source
    if source is not None:
        from .answer_contracts import reason as contract_reason
        from .relevance import region_reason,condition_reason
        if contract_reason(previous_question,source,model.get('answer_contracts')) or region_reason(previous_question,source) or condition_reason(previous_question,source):
            grounded=False;topic_source=None
    if topic_source is None:
        from .exact import question_key
        literal=[r for r in model['rows'] if question_key(r['question'])==question_key(previous_question)]
        # Only the user's explicit prior question supplies the subject here.
        # No refused answer is treated as factual evidence; the new query must
        # pass retrieval and the safety gate again.
        if literal and len({r['answer'] for r in literal})==1:topic_source=literal[0]
    # Facet-only followups use only sections actually evidenced by the last
    # verified source. Do not inherit the source when a new subject is explicit.
    if grounded or topic_source is not None:
        from . import answer_contracts
        followups={
            'definition':r'(?:vay )?(?:phan )?dinh nghia (?:la gi|thi sao)',
            'recognition':r'(?:con )?cach nhan biet thi sao',
            'causes':r'(?:con )?nguyen nhan thi sao',
            'benefits':r'(?:con )?cong dung thi sao',
            'frequency':r'(?:con )?tan suat thi sao',
            'precautions':r'can luu y gi ve dieu do',
        }
        for facet,pattern in followups.items():
            if not re.fullmatch(pattern,normalized):continue
            prior_frame=answer_contracts.frame(previous_question)
            active_subject=(previous.get('contract_plan') or {}).get('subject')
            if not active_subject and prior_frame['intent'] not in ('causes','decision','lookup'):
                active_subject=prior_frame['subject']
            query=answer_contracts.alias_for_subject(active_subject,facet) if active_subject else answer_contracts.alias_question(topic_source,facet)
            if query and answer_contracts.make_plan(topic_source,query):
                result.update(query=query,context_used=True,context_reason='verified_source_facet_followup' if grounded else 'explicit_prior_question_facet',context_source_id=topic_source['id'])
                return result
            # Compound sources may expose frequency without a heading.
            from . import supplemental
            plans=[supplemental.plan(topic_source,q) for q in supplemental.question_views(topic_source)]
            candidate=next((p for p in plans if p and p['kind']==facet),None)
            if candidate:
                result.update(query=candidate['question'],context_used=True,context_reason='verified_compound_facet_followup' if grounded else 'explicit_prior_question_facet',context_source_id=topic_source['id'])
                return result
            if grounded and active_subject and query:
                # The referent is clear even if this source lacks the requested
                # facet. Retrieve that explicit query afresh; do not ask the
                # user to supply knowledge the corpus is missing.
                result.update(query=query,context_used=True,context_reason='explicit_verified_subject_new_facet',context_source_id=topic_source['id'])
                return result
            names=sorted({p['subject'] for p in answer_contracts.profile(topic_source)['named_definitions']})
            if len(names)>1:
                result.update(context_reason='ambiguous_facet_subject',context_clarification='Bạn muốn hỏi về '+', '.join(names[:-1])+' hay '+names[-1]+'?')
                return result
    if bare:
        # A supplied name can complete an immediately preceding explicit intent,
        # but a generic product recommendation does not establish that intent.
        facets=[name for name,(pattern,_) in FACETS.items() if re.search(pattern,normalize(previous_question))]
        clarifying=previous.get('status')=='clarification' and previous.get('reason') in ('unclear_scope','unclear','product_intent_missing','ambiguous')
        same_product=grounded and products[0] in normalize(previous_question+' '+source['answer'])
        if len(facets)==1 and (clarifying or same_product):
            prefixes={'benefits':'Công dụng của','usage':'Cách sử dụng','composition':'Thành phần của','adverse':'Tác dụng phụ của','contraindication':'Ai không nên dùng','price':'Giá của'}
            result.update(query=prefixes[facets[0]]+' '+model['product_mentions'][products[0]]['name']+' là gì?',bare_product=False,context_used=True,context_reason='explicit_previous_intent',context_source_id=previous.get('source_id'))
        return result
    # Only a specific reapplication action plus a verified sunscreen turn can
    # supply the omitted subject. Weather chatter alone is never enriched.
    explicit_current=bool(products or re.search(r'\b(?:toner|serum|kem|sua rua mat|retinol|niacinamide|chong nang)\b',normalized))
    explicit_current=explicit_current or any(kind=='ingredient' for kind,term in entities(question))
    if not explicit_current and skin_followup(question) and grounded:
        if 'chong nang' in normalize(previous_question+' '+source['question']):
            result.update(query=question+' (kem chống nắng)',context_used=True,context_reason='grounded_sunscreen_followup',context_source_id=source['id'])
    if not explicit_current and grounded and re.fullmatch(r'(?:su dung|dung|boi|thoa) (?:nhu the nao|ra sao)',normalized):
        from .relevance import query_subject
        subject=query_subject(normalize(source['question']))
        if subject:
            result.update(query='Cách dùng '+subject+'?',context_used=True,context_reason='verified_subject_usage_followup',context_source_id=source['id'])
    # A demonstrative plus an application question can refer to exactly one
    # subject in the immediately preceding, verified skincare turn. Do not
    # borrow context for general personal, food, or other-topic questions.
    referent=re.search(r'\b(?:loai (?:do|nay)|san pham (?:do|nay)|thanh phan (?:do|nay)|cai (?:do|nay)|no)\b',normalized)
    usage=re.search(r'\b(?:dung|boi|thoa)\b',normalized)
    previous_products=product_matches(previous_question,model['product_mentions'])
    ingredients=[term for kind,term in entities(previous_question) if kind=='ingredient']
    subject=None
    if len(previous_products)==1:
        subject=model['product_mentions'][previous_products[0]]['name']
    elif len(ingredients)==1:
        subject=ingredients[0]
    elif re.fullmatch(r'(?:toner|serum|kem chong nang)(?: la gi)?',normalize(previous_question)):
        subject=previous_question
    literal_previous_product=len(previous_products)==1 and previous.get('reason')=='product_intent_missing'
    if not explicit_current and referent and usage and subject:
        verified_reference = (
            previous.get('reason')=='cited_reference_update'
            and previous.get('accepted') is True
            and previous.get('status')=='answered'
            and all(normalize(value)==normalize(subject) for value in ingredients)
            and len(previous_products)<=1
            and reference(previous_question)==previous.get('reference_update')
            and verify(previous)
        )
    else:
        verified_reference = False
    if not explicit_current and referent and usage and subject and (grounded or literal_previous_product or verified_reference):
        result.update(query=question+' ('+subject+')',context_used=True,context_reason='explicit_product_usage_followup',context_subject=subject,context_source_id=source['id'] if source else None)
    elif not explicit_current and referent and subject and grounded:
        from .relevance import requested_facets
        if requested_facets(normalized) or re.search(r'\b(?:tai sao|vi sao|nguyen nhan|so sanh|khac gi)\b',normalized):
            result.update(query=question+' ('+subject+')',context_used=True,context_reason='explicit_subject_intent_followup',context_subject=subject,context_source_id=source['id'])
    if result['context_used'] and subject:
        # Carry only literal conditions, and let an explicit new condition win.
        old_skins=[term for kind,term in entities(previous_question) if kind=='skin']
        new_skins=[term for kind,term in entities(question) if kind=='skin']
        if old_skins and not new_skins:result['query']+=' ('+', '.join(old_skins)+')'
        old_strengths=re.findall(r'\d+(?:[.,]\d+)?\s*%',previous_question)
        if old_strengths and not re.search(r'\d+(?:[.,]\d+)?\s*%',question):result['query']+=' ('+', '.join(old_strengths)+')'
    return result


# Product identity supplies missing fields, never storage instructions.
_MIST_CATEGORY = re.compile(r'\b(?:xit khoang|nuoc khoang dang xit)\b')
_OTHER_STORAGE_CATEGORY = re.compile(r'\b(?:toner|serum|mat na|sua duong the|kem chong nang|thuoc)\b')
_STORAGE_QUESTION = re.compile(r'\b(?:bao quan|cat(?: o dau)?|tu lanh)\b')
_BOTTLE_SIZE = re.compile(r'\b(\d{1,4})\s*ml\b')
_MIST_NAMES = {
    'avene thermal spring water': 'Avène Thermal Spring Water',
    'la roche posay thermal spring water': 'La Roche-Posay Thermal Spring Water',
    'uriage repairing thermal water': 'Uriage Repairing Thermal Water',
    'clinique moisture surge face spray thirsty skin relief': 'Clinique Moisture Surge Face Spray Thirsty Skin Relief',
}
_MIST_BRANDS = ('avene', 'la roche posay', 'uriage', 'clinique')
_LABEL_STORAGE = ('tranh anh nang truc tiep', 'bao quan noi kho rao', 'khong de trong tu lanh',
                  'bao quan duoi', 'bao quan o nhiet do')
_CORRECTION = re.compile(r'\b(?:khong phai|minh nham|sua lai|doi chai|doi sang|khong dung .+? nua)\b')
_AFFIRMING = re.compile(r'\b(?:ma la|ma dung|dung la|chai moi la|gio dung|thanh)\b')
_IDENTITY_FIELDS = ('name', 'name_given', 'brand', 'size', 'label')


def _mentions_token(text, token):
    return f' {token} ' in f' {text} '


def _mist_identity(question):
    text = normalize(question)
    if _OTHER_STORAGE_CATEGORY.search(text):
        return {}
    correction = _CORRECTION.search(text)
    corrected = _AFFIRMING.split(text[correction.end():], maxsplit=1) if correction else []
    if correction and correction[0] == 'doi sang' and len(corrected) == 1 and corrected[0].strip():
        corrected.insert(0, '')
    clear_product = bool(correction and re.search(r'\b(?:doi|khong dung)\b', correction[0]))
    rejected = len(corrected) == 1 and (clear_product or correction[0] == 'khong phai')
    old = corrected[0] if corrected else ''
    size_correction = bool(_BOTTLE_SIZE.search(old)
                           and not (_MIST_CATEGORY.search(old) or any(_mentions_token(old, x) for x in _MIST_BRANDS)))
    if len(corrected) == 2:
        text = corrected[1]
    elif rejected:
        text = ''
    names = [name for alias, name in _MIST_NAMES.items() if _mentions_token(text, alias)]
    name = names[0] if len(names) == 1 else None
    brands = [brand for brand in _MIST_BRANDS if _mentions_token(text, brand)]
    brand = brands[0] if len(brands) == 1 else None
    sizes = set(_BOTTLE_SIZE.findall(text))
    size = next(iter(sizes)) if len(sizes) == 1 else None
    explicit_name = bool(_MIST_CATEGORY.search(text) and re.search(r'\bten(?: day du)? (?:la|ghi la)\b', text))
    label_match = re.search(r'(?i)\bnhãn ghi\s*[:“"]*\s*([^?\n]{1,240})$', question.strip())
    label = label_match[1].strip(' “”.\"') if label_match else ''
    if rejected or not normalize(label).startswith(_LABEL_STORAGE):
        label = ''
    return dict(name=name, name_given=bool(name or explicit_name), brand=brand, size=size, label=label,
                ambiguous=len(names) > 1 or len(brands) > 1 or len(sizes) > 1,
                correction=bool(correction), size_correction=size_correction,
                reset_product=clear_product or (bool(correction and correction[0] == 'khong phai') and not size_correction))


def mist_storage_request(question, history, scope):
    if scope['scope'] in ('outside', 'professional', 'emergency'):
        return None
    text = normalize(question)
    if _OTHER_STORAGE_CATEGORY.search(text):
        return None
    current = _mist_identity(question)
    previous_questions = [turn.get('question', '') for turn in history[-4:]]
    previous_text = normalize(previous_questions[-1]) if previous_questions else ''
    continuation = bool(_BOTTLE_SIZE.fullmatch(text) or current.get('label') or current.get('correction')
                        or (current.get('name') and text == normalize(current['name'])))
    storage_topic = bool(_STORAGE_QUESTION.search(previous_text) and not _OTHER_STORAGE_CATEGORY.search(previous_text))
    if not (_STORAGE_QUESTION.search(text) or (continuation and storage_topic)):
        return None
    previous = {}
    previous_mist = False
    for raw in reversed(previous_questions):
        prior_text = normalize(raw)
        prior = _mist_identity(raw)
        if _OTHER_STORAGE_CATEGORY.search(prior_text) or prior.get('ambiguous'):
            break
        explicit_mist = bool(_MIST_CATEGORY.search(prior_text) or prior.get('name'))
        if not (explicit_mist or prior.get('correction') or _BOTTLE_SIZE.fullmatch(prior_text) or
                (_STORAGE_QUESTION.search(prior_text) and re.search(r'\b(?:chai|lo)\b', prior_text))):
            break
        if any(previous.get(field) and prior.get(field) and previous[field] != prior[field]
               for field in ('name', 'brand')):
            break
        different_size = previous.get('size') and prior.get('size') and previous['size'] != prior['size']
        if different_size and not previous.get('size_correction'):
            break
        if previous.get('label') and prior.get('label') and normalize(previous['label']) != normalize(prior['label']) and not different_size:
            previous['label_conflict'] = True
        for field, value in prior.items():
            if field == 'label' and (different_size or previous.get('size_correction')):
                continue
            if field == 'size' and previous.get('size_correction') and not previous.get('size'):
                continue
            if value and not previous.get(field):
                previous[field] = value
        previous_mist = previous_mist or explicit_mist
        if prior.get('reset_product'):
            break
    mist_turn = bool(_MIST_CATEGORY.search(text) or current.get('name'))
    if not mist_turn and not (previous_mist and
                               (continuation or re.search(r'\b(?:chai(?: nay| do)?|lo(?: nay| do)?|vay|con)\b', text))):
        return None
    same_named_product = current.get('name') and current['name'] == previous.get('name')
    same_product = (not current.get('ambiguous') and not previous.get('ambiguous') and previous_mist
                    and not current.get('reset_product')
                    and not _OTHER_STORAGE_CATEGORY.search(previous_text)
                    and (same_named_product or (not current.get('name_given') and not current.get('brand'))))
    size_changed = bool(previous.get('size') and current.get('size') and current['size'] != previous['size'])
    if size_changed and not (same_named_product or current.get('size_correction')):
        same_product = False
    identity = {**current}
    if same_product:
        for field in _IDENTITY_FIELDS:
            if field == 'label' and (size_changed or current.get('size_correction')):
                continue
            if field == 'size' and current.get('size_correction') and not current.get('size'):
                continue
            identity[field] = current.get(field) or previous.get(field)
        if not size_changed and not current.get('size_correction'):
            identity['label_conflict'] = previous.get('label_conflict') or bool(
                current.get('label') and previous.get('label') and normalize(current['label']) != normalize(previous['label']))
    imported = not mist_turn or any(identity.get(field) and not current.get(field)
                   for field in ('name', 'name_given', 'brand', 'size', 'label'))
    return dict(query='Bảo quản xịt khoáng ở đâu?', storage_identity=identity, context_used=imported,
                context_reason='user_supplied_mist_storage_identity' if imported else 'current_turn_only')


_STORAGE_RENDER_FIELDS = ('answer', 'reason', 'source_links')


def _render_storage_identity(base, identity):
    result = dict(base)
    fields = []
    if not identity.get('name_given'):
        fields.append('tên đầy đủ' if identity.get('brand') else 'hãng và tên đầy đủ')
    if not identity.get('size'):
        fields.append('dung tích')
    known = identity.get('name')
    if known and identity.get('size'):
        known += f" {identity['size']} ml"
    if known:
        result['answer'] += f'\n\nMình đã ghi nhận {known}.'
    if identity.get('label_conflict'):
        result['answer'] += ('\n\nBạn đã cung cấp các dòng bảo quản khác nhau. '
                             'Ứng dụng chưa đọc được ảnh. Bạn có thể nhập nguyên văn phần hướng dẫn bảo quản trên nhãn của đúng chai đang dùng.')
        result.update(reason='user_supplied_storage_label_conflict', source_links=[])
        return result
    if identity.get('label'):
        result['answer'] = ('Dòng nhãn bạn đã cung cấp ghi “' + identity['label']
                            + '”. Mình chưa xác minh độc lập nhãn của chai.')
        result.update(reason='user_supplied_storage_label', source_links=[])
        return result
    if fields:
        result['answer'] += '\n\nBạn cho mình ' + ' và '.join(fields) + ' nếu nhãn có nhiều biến thể.'
    result['answer'] += '\n\nỨng dụng chưa đọc được ảnh. Bạn có thể nhập nguyên văn phần hướng dẫn bảo quản trên nhãn của đúng chai đang dùng.'
    return result


def append_storage_identity(state):
    result = state['result']
    if result.get('reference_update') != 'face_mist_storage_identity':
        return
    identity = state['context_resolution'].get('storage_identity') or {}
    base = {key: result[key] for key in _STORAGE_RENDER_FIELDS}
    result.update(_render_storage_identity(base, identity),
                  storage_identity_render=dict(base=base, identity=identity))


def verify_storage_identity_render(result, train, verify_base):
    if result.get('reference_update') != 'face_mist_storage_identity':
        return False
    restored = dict(result)
    proof = restored.pop('storage_identity_render')
    if not isinstance(proof, dict):
        return False
    base, identity = proof.get('base'), proof.get('identity')
    if not isinstance(base, dict) or set(base) != set(_STORAGE_RENDER_FIELDS) or not isinstance(identity, dict):
        return False
    expected = _render_storage_identity(base, identity)
    return all(result.get(key) == value for key, value in expected.items()) and verify_base({**restored, **base}, train)
