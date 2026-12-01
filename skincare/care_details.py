"""Collect only the details needed by a reviewed care answer."""
import json
import re

from .data import search_normalize as norm


MARKER = '\nThông tin đã nêu: '
SLOTS = {
    'serum_breakout_cause_scope': ('serum', 'onset', 'symptoms'),
    'acne_serum_current_treatment': ('treatment', 'serum'),
    'sheet_mask_storage_by_package': ('seal', 'label'),
    'mask_rinse_temperature_by_label': ('mask_label',),
    'cosmetic_acid_pairing_limits': ('aha', 'bha'),
    'cosmetic_retinol_bha_pairing_limits': ('retinol', 'bha'),
    'retinol_strength_formula_scope': ('retinol', 'tolerance'),
    'child_paraben_use_scope': ('child_age', 'child_label'),
}
FIELDS = {
    'serum': 'tên serum',
    'onset': 'khoảng thời gian từ lúc dùng serum đến khi nổi mụn',
    'symptoms': 'có đỏ, ngứa, rát hay bong da không',
    'treatment': 'tên thuốc hoặc sản phẩm đang dùng trị mụn',
    'seal': 'gói còn niêm hay đã mở',
    'label': 'tên biến thể hoặc nguyên văn mục bảo quản trên gói',
    'mask_label': 'tên mặt nạ hoặc nguyên văn mục rửa lại trên nhãn',
    'aha': 'tên, dạng dùng hoặc hướng dẫn trên nhãn AHA',
    'bha': 'tên, dạng dùng hoặc hướng dẫn trên nhãn BHA',
    'retinol': 'tên, dạng dùng hoặc hướng dẫn trên nhãn retinol',
    'tolerance': 'bạn đã dùng đúng sản phẩm này chưa và da phản ứng thế nào',
    'child_age': 'tuổi của trẻ',
    'child_label': 'tên hoặc nhãn đầy đủ, thị trường và cách dùng của sản phẩm',
}
DETAILS = re.compile(
    r'^(?:(?:mình|tôi|em|gói|túi)\s+)?(?:(?:đang|mới)\s+)?'
    r'(?P<label>serum(?: là| tên)?|thuốc(?: trị mụn)?(?: là| tên)?|trị mụn bằng|'
    r'nhãn(?: ghi)?|trên nhãn ghi|mặt nạ(?: tên| là)?|tên sản phẩm(?: là)?|tên biến thể(?: là)?|'
    r'(?:AHA|BHA|retinol)(?: ghi| là| dùng| tên)?)'
    r'\s*[:=]?\s+(?P<value>(?:[^?!.;\n]|\.(?=\d)){2,100})$', re.I
)
ONSET = re.compile(r'(?:mình |tôi |em )?(?:nổi mụn |bắt đầu nổi mụn )?(?:sau |dùng (?:được )?)(?:khoảng )?\d+\s*(?:phút|giờ|ngày|tuần|tháng)(?: thì nổi mụn| mới nổi mụn| rồi)?', re.I)
SYMPTOM = re.compile(r'(?:(?:mình|tôi|em|da) )?(?:(?:có|bị|không|không bị) )?(?:đỏ|ngứa|rát|châm chích|bong da)(?:(?: và |, | hoặc )(?:(?:có|bị|không|không bị) )?(?:đỏ|ngứa|rát|châm chích|bong da))*', re.I)
SEALED = re.compile(r'(?:(?:gói|túi|bao bì) )?(?:của mình )?(?:vẫn )?(?:còn niêm(?: phong)?|chưa mở|còn nguyên(?: bao bì)?)', re.I)
OPENED = re.compile(r'(?:(?:gói|túi|bao bì) )?(?:của mình )?(?:đã mở|mở rồi|vừa mở|đã xé|đã bóc)(?: rồi)?', re.I)
TREATMENT = re.compile(r'(?:(?:mình|tôi|em) )?(?:đang )?(?:bôi|dùng|uống) (?P<name>(?:adapalene|tretinoin|isotretinoin|benzoyl peroxide|clindamycin|azelaic acid)(?:\s+\d+(?:[.,]\d+)?\s*(?:%|mg))?)', re.I)
TOLERANCE = re.compile(r'(?:(?:mình|tôi|em|da) )?(?:đã dung nạp(?: tốt)?|dùng không (?:bị )?rát|chưa dùng|chưa từng dùng|mới dùng|da bị rát|bị rát|không dung nạp)(?: (?:retinol|sản phẩm này))?', re.I)
CHILD_AGE = re.compile(r'(?:(?:bé|trẻ|con mình) )?\d{1,3} (?:tuổi|tháng)(?: tuổi)?', re.I)


def split(query):
    topic, marker, encoded = query.partition(MARKER)
    if not marker:
        return query, {}
    try:
        facts = json.loads(encoded)
    except ValueError:
        return query, {}
    if not isinstance(facts, dict) or any(key not in FIELDS or not isinstance(value, str) or not value
                                          or len(value) > 100 or '\n' in value for key, value in facts.items()):
        return query, {}
    return topic, facts


def starting_facts(topic, key):
    if key != 'sheet_mask_storage_by_package':
        return {}
    text = norm(topic)
    sealed = re.search(r'\b(?:goi|tui) (?:con niem|chua mo)\b', text)
    opened = re.search(r'\b(?:goi|tui) da mo\b', text)
    if bool(sealed) != bool(opened):
        return {'seal': 'còn niêm' if sealed else 'đã mở'}
    return {}


def reference_topic(query):
    topic, _ = split(query)
    words = norm(topic)
    if (re.search(r'\b(?:mat na (?:giay|tam|dang tam)|sheet mask)\b', words)
            and re.search(r'\b(?:bao quan|luu tru|cat|de o dau|giu o dau)\b', words)):
        return re.sub(r'\b((?:gói|túi) )chưa mở\b', r'\1còn niêm', topic, flags=re.I)
    return topic


def update(section, facts, slots):
    section = section.strip().rstrip('.!').strip()
    if not section or '?' in section:
        return False
    section = re.sub(r'^(?:mình sửa lại|sửa lại|thực ra)[:,]?\s*', '', section, flags=re.I)
    if re.search(r'\b(?:hỏi về|đổi chủ đề|bỏ qua|dùng thế nào|là gì|tại sao|có nên|hãy|bạn)\b', section, re.I):
        return False
    if not section:
        return False
    correction = re.fullmatch(r'không phải (.+?) mà (?:là )?(.+)', section, re.I)
    if correction:
        old, new = correction.groups()
        for slot in slots:
            if slot in facts and norm(facts[slot]) == norm(old):
                if slot == 'seal':
                    return update(new, facts, slots)
                if slot in {'serum', 'treatment', 'label', 'mask_label', 'aha', 'bha', 'retinol', 'child_label'} and len(new) <= 100:
                    if slot == 'retinol' and 'tolerance' in slots and norm(new) != norm(old):
                        facts.pop('tolerance', None)
                    facts[slot] = new
                    return True
        return False
    if 'seal' in slots and re.fullmatch(r'(?:không phải |không còn )(?:đã mở|còn niêm|nguyên niêm)', section, re.I):
        facts.pop('seal', None)
        return True
    if 'seal' in slots and (SEALED.fullmatch(section) or OPENED.fullmatch(section)):
        facts['seal'] = 'còn niêm' if SEALED.fullmatch(section) else 'đã mở'
        return True
    for slot, pattern in (('onset', ONSET), ('symptoms', SYMPTOM)):
        if slot in slots and pattern.fullmatch(section):
            facts[slot] = section
            return True
    for slot, pattern in (('tolerance', TOLERANCE), ('child_age', CHILD_AGE)):
        if slot in slots and pattern.fullmatch(section):
            facts[slot] = section
            return True
    if 'treatment' in slots and (treatment := TREATMENT.fullmatch(section)):
        facts['treatment'] = treatment['name']
        return True
    match = DETAILS.fullmatch(section)
    if not match:
        return False
    prefix = norm(match['label'])
    subject = prefix.split()[0]
    if subject in {'serum', 'aha', 'bha', 'retinol'}:
        slot = subject
    else:
        slot = 'treatment' if prefix.startswith(('thuoc', 'tri mun')) else 'label'
    if slot == 'label' and 'mask_label' in slots:
        slot = 'mask_label'
    if slot == 'label' and 'child_label' in slots:
        slot = 'child_label'
    if slot not in slots:
        return False
    value = match['value'].strip()
    if not value or norm(value) in {'gi', 'nao', 'khong'}:
        return False
    if slot == 'retinol' and 'tolerance' in slots and slot in facts and norm(value) != norm(facts[slot]):
        facts.pop('tolerance', None)
    facts[slot] = value
    return True


def collect(question, previous=None):
    from .reference_updates import reference

    parts = [part.strip() for part in re.split(r'(?<=[?.!])\s+|[;\n]', question) if part.strip()]
    topic = parts[0] if parts else question
    key = reference(topic) if len(parts) > 1 or (
        previous and previous.get('reference_update') == 'retinol_strength_formula_scope'
    ) else None
    if (key == 'retinol_strength_formula_scope' and len(parts) == 1
            and previous and previous.get('reference_update') == key):
        prior, facts = split(previous.get('effective_query') or previous['question'])
        if facts and reference(prior) == key:
            return topic + MARKER + json.dumps(facts, ensure_ascii=False, sort_keys=True), key
        return None
    if key in SLOTS:
        facts = starting_facts(topic, key)
        evidence = parts[1:]
    elif previous and previous.get('reference_update') in SLOTS:
        prior = previous.get('effective_query') or previous['question']
        topic, facts = split(prior)
        key = previous['reference_update']
        if reference(topic) != key:
            return None
        if prior == topic:
            facts = starting_facts(topic, key)
        evidence = parts
    else:
        return None
    slots = SLOTS[key]
    if not evidence or not all(update(part, facts, slots) for part in evidence):
        return None
    return topic + MARKER + json.dumps(facts, ensure_ascii=False, sort_keys=True), key


def clarification(key, query):
    topic, facts = split(query)
    if query == topic:
        facts = starting_facts(topic, key)
    text = ''
    if key == 'sheet_mask_storage_by_package':
        if facts.get('seal') == 'đã mở':
            text = 'Bạn đã cho biết gói mở rồi. Nếu gói dùng một lần, dùng theo chỉ dẫn khi mở; đừng giữ lại cho lần sau khi nhãn không hướng dẫn.'
        elif facts.get('seal') == 'còn niêm':
            text = 'Bạn đã cho biết gói còn niêm. Hãy giữ nguyên bao bì và áp điều kiện bảo quản của đúng nhãn.'
        if 'label' in facts:
            text += ' Thông tin về nhãn hoặc biến thể bạn cung cấp chưa được xác minh độc lập.'
    elif key == 'retinol_strength_formula_scope' and 'tolerance' in facts:
        text = 'Đã ghi nhận thông tin dung nạp bạn nêu. Dung nạp với một công thức chưa chứng minh sẽ dung nạp công thức khác hoặc khi thoa chồng.'
    elif key == 'child_paraben_use_scope' and 'child_label' in facts:
        text = 'Nội dung nhãn bạn cung cấp chưa được xác minh độc lập.'
    missing = [label for slot, label in FIELDS.items() if slot in SLOTS[key] and slot not in facts]
    if missing:
        context = 'Nếu bạn đang hỏi về trường hợp của mình, ' if not facts and key != 'sheet_mask_storage_by_package' else ''
        paired = key in {'cosmetic_acid_pairing_limits', 'cosmetic_retinol_bha_pairing_limits'}
        question = context + 'bạn cho mình biết ' + (' và ' if paired else '; ').join(missing) + '.'
        text += ' ' + question[0].upper() + question[1:]
    if not missing and key == 'mask_rinse_temperature_by_label':
        text = 'Hướng dẫn bạn cung cấp chưa được xác minh độc lập. Hãy dùng đúng loại nước và thao tác ghi trên nhãn của sản phẩm đó.'
    elif not missing and key in {'cosmetic_acid_pairing_limits', 'cosmetic_retinol_bha_pairing_limits'}:
        text = 'Mình đã ghi nhận hai thông tin bạn nêu. Nội dung bạn chép chưa được xác minh độc lập. Làm theo nhãn của từng sản phẩm và chưa suy ra thứ tự hoặc lịch phối chỉ từ tên hoạt chất.'
    elif not missing and key in {'retinol_strength_formula_scope', 'child_paraben_use_scope'}:
        text += ' Cần đối chiếu đúng công thức, cách dùng và nhãn trước khi kết luận.'
    elif not missing and key != 'sheet_mask_storage_by_package':
        text = 'Mình đã ghi nhận các dữ kiện bạn nêu. Những thông tin này giúp đối chiếu nhãn hoặc trao đổi với chuyên môn, chưa đủ để kết luận nguyên nhân hoặc tự đổi cách điều trị.'
    return text.strip()
