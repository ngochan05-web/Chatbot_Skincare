'''Scoped continuation of explicit questions and clarification choices.'''
import re
from .data import search_normalize as normalize

_CANCEL = re.compile(r'(?:thoi|bo qua|huy(?: lam ro)?|khong can nua|thoi bo qua)(?: nhe)?')
_CORRECT = re.compile(r'(?:khong phai |(?:minh |toi )?sua lai |minh nham |y minh khong phai )')
_CONFIRM = re.compile(r'^(?:y (?:minh|toi) la |(?:minh|toi) (?:chon|hoi ve|noi ve) |dung la |la )')
_AFFIRM_PENDING = re.compile(r'(?:(?:da|vang) )?(?:dung(?: roi)?|phai(?: roi)?|chinh xac)(?: a)?|(?:da|vang|co)(?: a)?')
_DENY_PENDING = re.compile(r'(?:(?:da|vang) )?khong(?: phai)?(?: a)?')
_ORDINALS = ('mot', 'hai', 'ba', 'tu')
_CONTINUATION = re.compile(r'^(?:vay|the|con)\b')
_ACTION_ONLY = re.compile(r'(?:vay |the )?(?:gio |bay gio )?(?:nen |phai )?(?:lam gi|xu ly the nao|lam sao)')
_REACTION = re.compile(r'\b(?:nong rat|do rat|rat va do|cham chich|kich ung|da rat|da do|bi rat|bong rat)\b')
_TOPICAL_START = re.compile(r'\b(?:dung|boi|thoa|dap)\b')
_DECLARATION = re.compile(r'(?i)^(?:mình|tôi|em) (?:đang )?dùng ([^?\n]{2,90})[.!]?$')


def clarification_prompt(choices):
    labels = [item['subject'] for item in choices]
    if len(labels) == 1:
        return f'Bạn có đang hỏi về {labels[0]} không? Hãy xác nhận để mình tìm đúng thông tin.'
    return 'Bạn muốn hỏi về ' + ' hay '.join(labels) + '? Hãy xác nhận để mình tìm đúng thông tin.'


def _resolution(question, reason, *, query=None, reply=None, **metadata):
    return dict(query=query or question, context_used=bool(query), context_reason=reason,
                context_source_id=None, bare_product=False, scoped_reply=reply, **metadata)


def _choice_key(text, choices):
    text = re.sub(r'^chon ', '', _CONFIRM.sub('', text))
    for index, item in enumerate(choices):
        ordinal = index + 1
        aliases = {normalize(item['subject']), f'loai thu {ordinal}', f'thu {ordinal}'}
        if index == 0:
            aliases.update(('loai dau', 'dau tien', 'loai dau tien', 'loai thu nhat', 'thu nhat'))
        if index < len(_ORDINALS):
            aliases.update((f'loai thu {_ORDINALS[index]}', f'thu {_ORDINALS[index]}'))
        if text in aliases:
            return item['subject']
    return None


def confirm(question, previous):
    state = previous.get('subject_confirmation')
    if not state or not state.get('choices'):
        return None
    text = normalize(question)
    if state.get('selected') and not _CORRECT.match(text) and not _CANCEL.fullmatch(text):
        return None
    if _CANCEL.fullmatch(text):
        return _resolution(question, 'subject_clarification_cancelled',
                           reply='Mình đã bỏ câu hỏi đang chờ làm rõ.')
    choices = state['choices']
    rejected = state.get('excluded', [])
    visible = [choice for choice in choices if choice['subject'] not in rejected]
    correction = _CORRECT.match(text)
    if correction:
        tail = text[correction.end():]
        old, _, new = tail.partition(' ma la ')
        if not new and correction[0] not in ('khong phai ', 'y minh khong phai '):
            new = old
        if new:
            if correction[0] in ('khong phai ', 'y minh khong phai ') and not _choice_key(old, choices):
                return None
            chosen = _choice_key(new, choices)
        else:
            removed = _choice_key(old, choices)
            if not removed:
                return None
            remaining = [choice for choice in visible if choice['subject'] != removed]
            if not remaining:
                return _resolution(question, 'subject_clarification_cancelled',
                                   reply='Mình đã bỏ câu hỏi đang chờ làm rõ. Bạn có thể nêu lại chủ thể nếu muốn.')
            state = {**state, 'excluded': [*rejected, removed], 'selected': None}
            return _resolution(question, 'reference_subject_spelling_ambiguous',
                               reply=clarification_prompt(remaining), subject_confirmation=state)
    elif visible and (_AFFIRM_PENDING.fullmatch(text) or _DENY_PENDING.fullmatch(text)):
        if len(visible) > 1:
            return _resolution(question, 'reference_subject_spelling_ambiguous',
                               reply=clarification_prompt(visible), subject_confirmation=state)
        if _DENY_PENDING.fullmatch(text):
            return _resolution(question, 'subject_clarification_cancelled',
                               reply='Mình đã bỏ câu hỏi đang chờ làm rõ. Bạn có thể nêu lại chủ thể nếu muốn.')
        chosen = visible[0]['subject']
    else:
        chosen = _choice_key(text, visible)
    if not chosen:
        return None
    choice = next(item for item in choices if item['subject'] == chosen)
    return _resolution(question, 'subject_clarification_confirmed', query=choice['query'],
                       expected_reference=choice['reference'],
                       subject_confirmation={**state, 'selected': chosen, 'excluded': []})



def _order_categories(text):
    from .relevance import product_categories
    categories = set(product_categories(re.sub(r'kem duong da', 'kem duong am', text)))
    if re.search(r'\b(?:tam|mieng) dan mun\b', text):
        categories.add('mieng dan mun')
    return categories


def _order_intent(text):
    from .answer_contracts import ORDER_QUESTION
    if re.search(r'\bkhong (?:hoi|noi ve|can biet)\b', text):
        return False
    return (ORDER_QUESTION.search(text) or
            re.search(r'\b(?:thu tu|trinh tu)\b', text))


def order_fallback(question):
    text = normalize(question)
    if _order_intent(text) and len(_order_categories(text)) >= 2:
        return ('Bạn cho mình tên hoặc hướng dẫn trên nhãn của hai sản phẩm vừa nêu nhé. '
                'Mình cần biết đúng sản phẩm để xác định thứ tự.')


def linked_order(question, history):
    from .relevance import application_regions
    text = normalize(question)
    current = _order_categories(text)
    if len(current) >= 2:
        return None
    elliptical = (_CONTINUATION.match(text) or
                  re.match(r'^(?:(?:dung|boi|thoa|dap) )?(?:truoc|sau)\b', text))
    product_fragment = (not current and re.match(r'^(?:mieng|chai|hop|lo|loai|san pham) (?:nay|do|kia)\b', text)
                        and re.search(r'\b(?:nhan|hop|ten|bao bi)\b', text)
                        and not re.search(r'\b(?:bao quan|han dung|thanh phan|cong dung|gia)\b', text))
    deictic = re.search(r'\b(?:buoc|san pham|loai|mieng) (?:kia|do|nay|con lai)\b', text)
    if not (product_fragment or (elliptical and _order_intent(text) and (current or deictic))):
        return None

    supplied = None
    for turn in reversed(history[-2:]):
        previous = turn['question']
        old = normalize(previous)
        match = _DECLARATION.fullmatch(previous.strip())
        if match and supplied is None:
            supplied = match[1].rstrip('.!')
            continue
        if (turn.get('reason') == 'linked_order_needs_instructions' or
                turn.get('context_reason') == 'linked_order_reference'):
            previous = turn.get('effective_query') or previous
            old = normalize(previous)
        categories = _order_categories(old)
        if _order_intent(old) and len(categories) >= 2 and current <= categories:
            if application_regions(question) - application_regions(previous):
                break
            if supplied is None and elliptical and not product_fragment and current:
                from . import reference_updates
                from .relevance import PRODUCT_CATEGORIES
                residue = re.sub(r'\b(?:' + '|'.join(PRODUCT_CATEGORIES) +
                                 r'|kem duong da|(?:tam|mieng) dan mun)\b', ' ', text)
                order_words = {'vay', 'the', 'thi', 'con', 'nen', 'thoa', 'boi', 'dung', 'dap',
                               'truoc', 'hay', 'sau', 'buoc', 'do', 'kia', 'nay', 'a', 'nhe'}
                reference = turn.get('reference_update')
                if (set(residue.split()) <= order_words and reference and turn.get('accepted')
                        and reference_updates.reference(previous) == reference):
                    return _resolution(question, 'linked_order_reference', query=previous,
                                       expected_reference=reference)
            if supplied:
                reply = (f'Mình đã ghi nhận {supplied}. Để xác định thứ tự của hai bước, '
                         'bạn có thể cho mình tên sản phẩm còn lại hoặc chép hướng dẫn trên nhãn về thứ tự không?')
            else:
                reply = ('Để xác định thứ tự của hai bước bạn đang hỏi, '
                         'mình cần hướng dẫn trên nhãn về thứ tự hoặc tên sản phẩm còn thiếu.')
            return _resolution(question, 'linked_order_needs_instructions', query=previous, reply=reply)
        break
    if not product_fragment:
        return _resolution(question, 'order_subject_missing',
                           reply='Bạn đang hỏi thứ tự giữa hai sản phẩm hoặc hai bước nào?')


def missing_input(question, scope):
    if scope['scope'] in ('emergency', 'professional'):
        return None
    text = normalize(question)
    incomplete = (re.search(r'\b(?:chi (?:co|thay|chep|doc|biet)|chua day du|thieu|mot phan|khong thay het|(?:mot )?vai dong)\b', text)
                  and re.search(r'\b(?:nhan|thanh phan|inci|dong tren bao bi)\b', text))
    absence = (re.search(r'\b(?:khong (?:chua|co)|vang mat)\b', text) and
               re.search(r'\b(?:kem|my pham|serum|son|toner|gel|dau goi|duong|huong lieu|chat tao mui)\b', text))
    if incomplete and absence:
        return _resolution(question, 'ingredient_list_incomplete',
                           reply=('Phần nhãn bạn mô tả chưa đủ để kết luận sản phẩm không chứa chất đang hỏi. '
                                  'Thông tin bạn chép chưa được xác minh độc lập. Bạn có thể nhập nguyên văn danh sách '
                                  'thành phần đầy đủ hoặc công bố trên nhãn của đúng sản phẩm, biến thể và thị trường không?'))
    omega = re.search(r'\bomega[ -]?3\b', text)
    frequency_or_amount = re.search(r'\b(?:hang ngay|moi ngay|thuong xuyen|lieu|bao nhieu|tan suat)\b', text)
    if omega and frequency_or_amount and not re.search(r'\b(?:khong hoi|khong phai|khong noi ve)\b', text):
        oral = re.search(r'\b(?:uong|vien|thuc pham|bo sung)\b', text)
        topical = re.search(r'\b(?:boi|thoa|my pham)\b', text)
        if not (oral or topical):
            from .reference_updates import reference
            if reference(question) == "omega3_use_route_and_label_scope":
                return None
            reply = 'Bạn đang hỏi omega-3 dạng uống hay sản phẩm bôi, và muốn dùng cho mục đích gì?'
            return _resolution(question, 'omega_use_needs_context', reply=reply)
        if oral and not topical:
            purpose_given = re.search(r'\b(?:de|nham|voi muc dich) (?:cham soc|duong|giam|cai thien|ho tro|bo sung|tri|phong|bao ve) \w', text)
            dose_given = re.search(r'\b(?:epa|dha)\s+(?:la\s+)?\d+|\b\d+\s*(?:mg|g)\s*(?:epa|dha)\b', text)
            missing = []
            if not purpose_given:
                missing.append('mục đích bạn dùng')
            if not dose_given:
                missing.append('hàm lượng EPA hoặc DHA ghi trên nhãn')
            prompt = 'Bạn có thể cho mình biết ' + ' và '.join(missing) + ' không? ' if missing else ''
            reply = prompt + 'Mình có thể giúp giải thích thông tin phổ thông trên nhãn. Liều phù hợp với cá nhân nên hỏi chuyên môn.'
            return _resolution(question, 'omega_use_needs_context', reply=reply)
        if topical and not oral:
            return _resolution(question, 'omega_use_needs_context',
                               reply=('Tần suất dùng omega-3 dạng bôi phụ thuộc công thức và hướng dẫn của sản phẩm. '
                                      'Bạn có thể cho biết tên hoặc chép hướng dẫn dùng trên nhãn không?'))


def linked_reaction(question, previous):
    from .relevance import application_regions, product_categories
    from .rules import entities
    text = normalize(question)
    prior = previous['question']
    anchor = previous.get('reaction_anchor')
    reaction_reference = 'topical_cosmetic_reaction_first_steps'
    if _ACTION_ONLY.fullmatch(text) and anchor:
        return _resolution(question, 'linked_topical_reaction', query=anchor['query'],
                           expected_reference=reaction_reference, reaction_anchor=anchor)
    if not (_REACTION.search(text) and re.match(r'^(?:(?:minh|toi|em) )?moi (?:dung|thoa|boi)\b', text)):
        return None
    prior_text = normalize(prior)
    if not (_TOPICAL_START.search(prior_text) and re.search(r'\b(?:purging|day mun|kich ung)\b', prior_text)):
        return None
    current_actives = [term for kind, term in entities(question) if kind == 'ingredient']
    prior_actives = [term for kind, term in entities(prior) if kind == 'ingredient']
    changed_site = application_regions(question) - application_regions(prior)
    new_category = product_categories(text) - product_categories(prior_text)
    if changed_site or new_category or len(current_actives) > 1:
        return _resolution(question, 'reaction_subject_needs_confirmation',
                           reply='Bạn đang nói tới sản phẩm nào đã dùng ở vùng da vừa nêu?')
    ingredients = current_actives or prior_actives
    if len(ingredients) != 1 or re.search(r'\b(?:thuoc|ke don|uong)\b', text + ' ' + prior_text):
        return _resolution(question, 'reaction_subject_needs_confirmation',
                           reply='Bạn đang nói tới mỹ phẩm bôi hay thuốc, và tên sản phẩm là gì?')
    query = f'Xử lý đỏ rát sau khi dùng mỹ phẩm bôi {ingredients[0]}'
    anchor = dict(query=query, prior_question=prior, observation=question)
    return _resolution(question, 'linked_topical_reaction', query=query,
                       expected_reference=reaction_reference, reaction_anchor=anchor)


def linked_under_eye_appearance(question, previous):
    """Accept only a stated side for the immediately preceding concern."""
    from . import reference_updates

    key = 'under_eye_dark_circle_product_scope'
    prior_query = previous.get('effective_query') or previous.get('question', '')
    if previous.get('reference_update') != key or reference_updates.reference(prior_query) != key:
        return None
    text = normalize(question)
    if _CANCEL.fullmatch(text):
        return _resolution(question, 'under_eye_detail_cancelled',
                           reply='Mình đã bỏ phần hỏi thêm về quầng thâm.')
    side = r'(?:ca hai ben|hai ben|ca hai mat|hai mat|mot ben|mot mat|ben trai|ben phai|mat trai|mat phai)'
    match = re.fullmatch(rf'(?:(?:y minh la|minh sua lai|sua lai|thuc ra) )?'
                         rf'(?:khong phai {side} ma (?:la )?)?'
                         rf'(?:minh |toi |em )?(?:chi )?(?:bi |tham |thay )?(?P<side>{side})(?: thoi| a| nhe)?', text)
    if not match:
        if re.fullmatch(rf'khong phai {side}', text):
            return _resolution(question, 'under_eye_side_withdrawn',
                               query='Ví dụ sản phẩm cho quầng thâm mắt', expected_reference=key)
        return None
    return _resolution(question, 'under_eye_side_confirmed',
                       query=f'Ví dụ sản phẩm cho quầng thâm mắt {match["side"]}',
                       expected_reference=key)


def resolve(question, history, scope):
    if scope['scope'] in ('emergency', 'professional'):
        return None
    if scope['scope'] != 'outside':
        from .care_details import collect
        if details := collect(question, history[-1] if history else None):
            query, key = details
            return _resolution(question, 'reviewed_care_details', query=query, expected_reference=key)
    if not history:
        return None
    previous = history[-1]
    return (confirm(question, previous) or linked_order(question, history)
            or ((linked_under_eye_appearance(question, previous) or linked_reaction(question, previous))
                if scope['scope'] != 'outside' else None))

