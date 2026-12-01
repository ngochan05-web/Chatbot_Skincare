"""Source-backed revisions dispatched by subject and intent."""
import json
import re
import unicodedata
from decimal import Decimal
from contextvars import ContextVar
from functools import lru_cache, wraps

from .data import ROOT, partitions, search_normalize
from .integrity import require
from .lexical_constraints import intent_terms
from .question_forms import fold, request_key, signature, structural_key, surface

PATH = ROOT / 'dataset/reference_updates.json'
fitting_ids = ContextVar("reference_fitting_ids", default=None)


def _reference_rows():
    rows, _ = partitions()
    allowed = fitting_ids.get()
    return rows if allowed is None else [row for row in rows if row["id"] in allowed]


def _scope_cache(size):
    def decorate(fn):
        @lru_cache(maxsize=size)
        def cached(scope, args):
            return fn(*args)

        @wraps(fn)
        def get(*args):
            return cached(fitting_ids.get(), args)
        return get
    return decorate


# Each rule requires one marker from every group. Markers can appear in any
# order. Other content words are treated as unverified constraints.
SURFACES = {
    'pore_strip_examples': (
        (('miếng dán', 'mặt nạ'), ('lột',), ('mụn đầu đen',),
         ('loại', 'ví dụ', 'gợi ý', 'dành cho')),
        ('mụn cám', 'mũi', 'da'),
    ),
    'tinted_lip_balm_removal': (
        (('son dưỡng có màu', 'son dưỡng màu'), ('tẩy trang', 'làm sạch'),
         ('cần', 'nên', 'phải')),
        ('môi',),
    ),
    'silicone_cosmetic_precautions': (
        (('silicone',), ('mỹ phẩm',), ('lưu ý', 'chú ý', 'lời khuyên')),
        ('chứa',),
    ),
    'cosmetic_reaction_response': (
        (('silicone',), ('dị ứng',), ('xử lý', 'làm gì')),
        ('nghi', 'bị', 'mỹ phẩm'),
    ),
    'vitamin_e_diy_mask_limits': (
        (('mặt nạ',), ('vitamin e',), ('công thức', 'cách làm', 'tự làm')),
        ('tại nhà', 'hiệu quả', 'cách'),
    ),
    'native_collagen_mask_evidence': (
        (('mặt nạ',), ('collagen',), ('tác dụng', 'công dụng', 'lợi ích', 'giúp gì')),
        ('thành phần', 'chứa'),
    ),
    'clay_mask_oily_face_effect': (
        (('đất sét',), ('mặt nạ', 'clay mask'), ('da dầu', 'da mặt dầu', 'da mặt đang nhiều dầu'),
         ('tác dụng', 'công dụng', 'lợi ích', 'giúp gì')),
        ('thành phần', 'lỗ chân lông bít tắc', 'đối với', 'làn'),
    ),
    'cosmetic_fragrance_reactivity': (
        (('hương liệu',), ('mỹ phẩm',), ('tác hại', 'rủi ro', 'có hại', 'gây dị ứng')),
        (),
    ),
    'mask_time_of_day': (
        (('mặt nạ',), ('thời điểm', 'khi nào', 'lúc nào', 'ban đêm', 'ban ngày')),
        ('đắp', 'giấy', 'da khô', 'tốt hơn', 'thích hợp', 'ngày', 'vào'),
    ),
    'mask_contact_time': (
        (('mặt nạ', 'đắp mặt có thành phần collagen'), ('bao lâu', 'bao nhiêu phút', 'mấy phút')),
        ('đắp', 'trên da', 'giấy', 'đất sét', 'da dầu mụn', 'hiệu quả', 'tốt', 'phù hợp cho da', 'chứa collagen', 'có thành phần collagen'),
    ),
    'mask_frequency': (
        (('mặt nạ',), ('hàng ngày', 'mỗi ngày', 'bao nhiêu lần', 'mấy lần', 'tần suất')),
        ('đắp', 'giấy', 'đất sét', 'mặt nạ ngủ', 'ngủ', 'da dầu mụn', 'một tuần', 'trong tuần', 'hợp lý', 'cho da', 'chứa collagen', 'có thành phần collagen', 'được không'),
    ),
    'after_pore_strip_skin_care': (
        (('sau khi', 'sau'), ('lột mụn', 'dùng miếng dán lột mụn'),
         ('chăm sóc', 'sai lầm', 'dưỡng ẩm')),
        ('da', 'đúng', 'phổ biến', 'cách', 'lưu ý'),
    ),
    'mask_after_pore_strip': (
        (('mặt nạ',), ('sau khi', 'sau'), ('lột mụn',),
         ('nên', 'phù hợp', 'vì sao', 'tại sao')),
        ('đắp', 'dùng', 'loại', 'những loại', 'đất sét'),
    ),
    'lip_balm_frequency': (
        (('son dưỡng môi', 'son dưỡng'), ('thường xuyên', 'bao nhiêu lần', 'mấy lần', 'tần suất')),
        ('một tuần', 'mỗi ngày', 'trong ngày', 'thoa', 'môi khô', 'môi nứt'),
    ),
    'hydrating_mist_serum_precautions': (
        (('xịt khoáng',), ('serum',), ('lưu ý', 'chú ý', 'cần biết')),
        ('phối hợp', 'kết hợp'),
    ),
    'snail_mask_evidence': (
        (('mặt nạ',), ('snail mucin', 'dịch tiết ốc sên', 'dịch lọc ốc sên', 'ốc sên'),
         ('tác dụng', 'công dụng', 'lợi ích', 'giúp gì')),
        ('thành phần', 'chứa'),
    ),
    'body_lotion_application': (
        (('sữa dưỡng thể', 'lotion dưỡng thể', 'kem dưỡng thể'),
         ('cách dùng', 'cách thoa', 'thời điểm', 'khi nào', 'bao lâu một lần', 'tần suất')),
        ('đúng chuẩn', 'tốt nhất', 'da khô', 'dưỡng', 'sau tắm'),
    ),
}

# A shared catalogue intent with product and ingredient slots. Keep the
# formula evidence in the correction resource rather than matching by row ID.
LABEL_EXAMPLES = {
    'cleanser_vitamin_c_yuzu_label': (
        ('vitamin c',), ('yuzu', 'chanh yuzu', 'tinh chất chanh yuzu'),
    ),
    'cleanser_green_tea_amino_label': (
        ('trà xanh', 'chiết xuất trà xanh'), ('amino acid', 'axit amin'),
    ),
}
for label, ingredients in LABEL_EXAMPLES.items():
    SURFACES[label] = (
        (('sữa rửa mặt', 'gel rửa mặt', 'bọt rửa mặt'), *ingredients, ('chứa', 'có', 'thành phần')),
        ('chiết xuất', 'giúp làm trắng da', 'ví dụ', 'tinh chất'),
    )
CONNECTORS = frozenset(
    'có các nào gì là không hay khi dùng sử dụng thoa bôi cho và của với trong '
    'sau nếu thì ở ra sao thế nào như đây xin hỏi mình tôi bạn giúp nên cần '
    'vui lòng giải thích muốn biết thật sự nhé ạ vậy thể để'.split()
)
DEACCENTED_CONNECTORS = frozenset(search_normalize(word) for word in CONNECTORS)


@_scope_cache(5)
def correction_lexicon():
    from .excel_language import load
    return load(_reference_rows())


def uncovered_words(question, phrases):
    # Locate every phrase against the same original text. Consuming one phrase
    # must not erase the shared word of another literal match.
    remainder = list(question)
    for phrase in phrases:
        for match in re.finditer(rf'\b{re.escape(phrase)}\b', question):
            start, end = match.span()
            remainder[start:end] = ' ' * (end - start)
    return set(''.join(remainder).split())



def label_quantity_surface(question, quantity):
    """Canonicalize one exact, unsigned percentage owned by the cited subject."""
    folded = fold(question)
    percentage = r'(?<![\d.,])([=+−–—‒﹣－≤≥<>~≈±-]?\s*[0-9]+(?:[.,][0-9]+)?)\s*(?:%|phan tram\b)'
    matches = tuple(re.finditer(percentage, folded))
    if not matches:
        has_bare_quantity = re.search(rf'\b{re.escape(quantity["value"])}\b', folded)
        return None if quantity['required'] or has_bare_quantity else question
    if len(matches) != 1:
        return None
    match, = matches
    amount = match[1].strip()
    if not amount[0].isdigit() or Decimal(amount.replace(',', '.')) != Decimal(quantity['value']):
        return None
    subject = '|'.join(r'[\s‐‑–-]+'.join(map(re.escape, search_normalize(name).split()))
                       for name in quantity['subjects'])
    before = folded[:match.start(1)].rstrip()
    after = folded[match.end():]
    if not (re.search(rf'\b(?:{subject})(?:\s+(?:la|o nong do))?$', before)
            or re.match(rf'\s*(?:{subject})\b', after)):
        return None
    start = match.start(1) + len(match[1]) - len(amount)
    return folded[:start] + quantity['value'] + folded[match.end(1):]


ADVERSE_REQUEST = re.compile(
    r'(?:tac dung phu|phan ung phu)(?: co the gap)? khi (dung|su dung|boi) (.+)'
)


def structured_reference(query, *, allow_adverse_alias=False):
    from .excel_language import analyze
    accented = unicodedata.normalize('NFC', surface(query)).lower()
    if re.search(r'\b(?:mồi|chưa)\b', accented):
        return None
    question = search_normalize(accented)
    if question.startswith('co nen '):
        question = re.sub(r'\bkhong(?= va (?:luu y|can chu y)\b)', '', question)
    if re.search(r'\bchua (?:dung|boi|thoa|dap|thu|tung|rua|tay)\b', question):
        return None
    lexical = analyze(accented, correction_lexicon())
    excel_phrases = set(lexical['phrases'])
    options = []
    adverse_request = ADVERSE_REQUEST.fullmatch(question) if allow_adverse_alias else None
    scoped_records = {
        key: (record['bounded_scope']['required'], record['bounded_scope'].get('optional', ()))
        for key, record in records().items() if 'bounded_scope' in record
    }
    require(not SURFACES.keys() & scoped_records.keys(), 'A correction has two structured scopes')
    for key, (groups, optional) in (SURFACES | scoped_records).items():
        if fitting_ids.get() is not None and key not in records():
            continue
        quantity = records().get(key, {}).get('label_quantity')
        candidate_question = question
        if adverse_request and not quantity:
            record = records().get(key, {})
            precaution_terms = {'luu y', 'than trong'}
            scope_has_precautions = any(
                precaution_terms.intersection(map(search_normalize, group))
                for group in groups
            )
            # Reuse a precaution scope only when its lead actually states a
            # possible adverse effect. All subject and condition checks below
            # still apply to the remainder of the user's question.
            lead = re.split(r'[.!?\n]', record.get('answer', ''), maxsplit=1)[0]
            if scope_has_precautions and re.search(
                r'\bco the gay\b.*\b(?:kho|kich ung|di ung|do rat|bong troc)\b',
                search_normalize(lead),
            ):
                action, subject = adverse_request.groups()
                candidate_question = f'luu y khi {action} {subject}'
        if quantity:
            quantity_surface = label_quantity_surface(accented, quantity)
            if quantity_surface is None:
                continue
            candidate_question = search_normalize(quantity_surface)
        # An explicit request for what to avoid is covered by this record.
        # Other negated actions remain out of scope for the positive rules.
        scoped = re.sub(r'\bkhong nen (?:dung|dap)\b', 'nen', candidate_question) if key == 'mask_after_pore_strip' else candidate_question
        # "trước" must be consumed by a declared sequence phrase. Leaving it
        # in the remainder still rejects a change to an unsupported order.
        action_scope = re.sub(r'\bkhong deu mau\b', '', scoped)
        for topic in records().get(key, {}).get('bounded_scope', {}).get('negated_topics', ()):
            action_scope = re.sub(rf'\b{re.escape(search_normalize(topic))}\b', '', action_scope)
        # A negative condition can be the subject of a correction. Consume
        # only full phrases declared as required evidence scope for that record.
        # An unqualified negation of the requested action still blocks it.
        for group in groups:
            for term in group:
                normalized = search_normalize(term)
                words = normalized.split()
                if "khong" in words and len(words) >= 3:
                    action_scope = re.sub(rf'\b{re.escape(normalized)}\b', '', action_scope)
        if re.search(r'\b(?:khong(?!$)|chua tung|ngoai tru)\b', action_scope):
            continue
        # Comparisons that ask about replacement need an explicit intent slot.
        if re.search(r'\bthay the\b', action_scope) and not any(
                'thay the' in {search_normalize(term) for term in group} for group in groups):
            continue
        terms = {search_normalize(term) for group in groups for term in group}
        terms.update(search_normalize(term) for term in optional)
        present = {
            term for term in terms
            if term in excel_phrases or re.search(rf'\b{re.escape(term)}\b', candidate_question)
        }
        if not all(any(search_normalize(term) in present for term in group) for group in groups):
            continue
        if uncovered_words(scoped, present) <= DEACCENTED_CONNECTORS:
            options.append(key)
    return options[0] if len(options) == 1 else None


@lru_cache(maxsize=1)
def payload():
    payload = json.loads(PATH.read_text(encoding='utf-8'))
    require(payload['schema_version'] == 1, 'Unknown correction record schema')
    return payload


@lru_cache(maxsize=1)
def _all_records():
    from .source_links import valid_url
    train, _ = partitions()
    train_by_row = {int(row['id'].rsplit('_', 1)[1]): row['id'] for row in train}
    records = payload()['records']
    for record in records.values():
        if 'coverage_limit' in record:
            limit = record['coverage_limit']
            require(isinstance(limit, str) and bool(limit.strip()),
                    'Correction coverage_limit must be non-empty text')
        if 'count_coverage_limit' in record:
            limit = record['count_coverage_limit']
            require(isinstance(limit, str) and bool(limit.strip()),
                    'Correction count_coverage_limit must be non-empty text')
        require(record['original_clean_rows'] and all(i in train_by_row for i in record['original_clean_rows']),
                'Correction must link only to serving corpus records')
        require(record['evidence'] and all(valid_url(item['url']) and item['supports'] for item in record['evidence']),
                'Correction is missing supporting evidence')
        if quantity := record.get('label_quantity'):
            require(type(quantity.get('required')) is bool and quantity.get('subjects')
                    and re.fullmatch(r'[0-9]+(?:[.,][0-9]+)?', quantity.get('value', '')),
                    'Invalid ownership of label percentage')
        for item in record['evidence']:
            if label := item.get('label'):
                require(label.get('market') and label.get('product')
                        and label.get('claim') in {'composition', 'explicit_absence'},
                        'Missing product, market or claim type for label evidence')
        for clause in record.get('source_clauses', ()):
            require(clause['text'] and clause['evidence_indexes']
                    and all(type(i) is int and 0 <= i < len(record['evidence']) for i in clause['evidence_indexes']),
                    'Invalid correction clause citations')
        for section in (*record.get('answer_sections', ()), *record.get('retained_points', ())):
            require(section['conditions'] and section['answer'] and section['evidence_indexes']
                    and all(type(i) is int and 0 <= i < len(record['evidence']) for i in section['evidence_indexes']),
                    'Invalid scoped correction section')
        record['original_source_ids'] = [train_by_row[i] for i in record['original_clean_rows']]
    return records


@_scope_cache(5)
def records():
    all_records = _all_records()
    allowed = fitting_ids.get()
    if allowed is None:
        return all_records
    return {key: record for key, record in all_records.items()
            if set(record["original_source_ids"]) <= allowed}


def legacy_slots(query):
    """Use the shared grammar while keeping the complete proposition."""
    return tuple(key for key in (signature(query), request_key(query)) if key)


def legacy_pattern_matches(pattern, question):
    # In an anchored pattern, these clauses must be stated explicitly rather
    # than treated as conversational wording or swallowed by a broader match.
    constraints = re.findall(
        r'\b(?:khong (?:nen|dung|boi|thoa|dap|chua)|chua (?:dung|tung)|truoc khi|sau khi)\b',
        question,
    )
    return all(clause in pattern for clause in constraints) and re.fullmatch(pattern, question) is not None


@_scope_cache(5)
def legacy_slot_index():
    train = _reference_rows()
    by_id = {row['id']: row['question'] for row in train}
    index = {}
    for name, record in records().items():
        if name in SURFACES or 'bounded_scope' in record or not record.get('query_patterns'):
            continue
        for source_id in record['original_source_ids']:
            query = by_id[source_id]
            normalized = search_normalize(surface(query))
            if not any(legacy_pattern_matches(pattern, normalized) for pattern in record['query_patterns']):
                continue
            for slot in legacy_slots(query):
                index.setdefault(slot, set()).add(name)
    return index


@_scope_cache(5)
def legacy_folded_slots():
    train = _reference_rows()
    signatures = {}
    for row in train:
        query = row['question']
        if (signed := signature(query)) and (key := structural_key(query)):
            signatures.setdefault(key, set()).add(signed)
    signed_index = legacy_slot_index()
    return {
        key: signed_index.get(next(iter(forms)), set())
        for key, forms in signatures.items() if len(forms) == 1
    }


def legacy_equivalent(query):
    index = legacy_slot_index()
    matches = {name for slot in legacy_slots(query) for name in index.get(slot, ())}
    raw = surface(query)
    if not matches and raw == fold(raw):
        matches = legacy_folded_slots().get(structural_key(query), set())
    return next(iter(matches)) if len(matches) == 1 else None


@_scope_cache(256)
def bounded_subject_candidates(query):
    text = surface(query)
    tokens = list(re.finditer(r'[^\W_]+', text))
    raw_words = [token[0] for token in tokens]
    words = [fold(word) for word in raw_words]
    candidates = set()
    for key, record in records().items():
        scope = record.get('bounded_scope', {})
        approved = scope.get('one_letter_subjects', ())
        for subject in (*approved, *scope.get('spelling_competitors', ())):
            expected = search_normalize(subject).split()
            width = len(expected)
            for start in range(len(words) - width + 1):
                span = slice(start, start + width)
                observed = words[span]
                if [len(word) for word in observed] != [len(word) for word in expected]:
                    continue
                edits = sum(a != b for left, right in zip(observed, expected)
                            for a, b in zip(left, right))
                written = ' '.join(raw_words[span])
                if edits > 1 or (edits == 0 and written in (subject, fold(subject))):
                    continue
                corrected = text[:tokens[start].start()] + subject + text[tokens[start + width - 1].end():]
                matched = structured_reference(corrected) == key
                if not matched and scope.get('recognition_location_context'):
                    plain = re.sub(r'\b(dấu hiệu) của\b', r'\1', corrected)
                    plain = re.sub(r'\s+(?:ở|trên)\s+(?:vùng\s+)?(?:ngón tay|ngón chân|mu bàn tay|mí mắt|má|cằm|trán|mũi|lưng|ngực)(?=\s|$)', '', plain)
                    matched = plain != corrected and structured_reference(plain) == key
                if matched:
                    allow_correction = structured_reference(corrected) == key and edits == 1 and subject in approved
                    candidates.add((key, subject, allow_correction, corrected))
    return tuple(sorted(candidates))


def bounded_subject_options(query):
    candidates = bounded_subject_candidates(query)
    if not candidates:
        return []
    direct = structured_reference(query)
    if direct and all(key != direct for key, _, _, _ in candidates):
        return []
    if len(candidates) == 1 and candidates[0][2]:
        return []
    # A choice must correspond to a unique edit of the original request.
    options = []
    for subject in sorted({subject for _, subject, _, _ in candidates}):
        rewrites = {(key, rewrite) for key, name, _, rewrite in candidates if name == subject}
        if len(rewrites) == 1:
            key, rewritten = rewrites.pop()
            options.append(dict(subject=subject, query=rewritten, reference=key))
    return options


def recover_bounded_subject(query):
    candidates = bounded_subject_candidates(query)
    if len(candidates) == 1 and candidates[0][2]:
        return candidates[0][0]
    return None


def reference(query):
    key = _reference(query)
    if key and (fitting_ids.get() is None or key in records()):
        return key
    if ADVERSE_REQUEST.fullmatch(search_normalize(surface(query))):
        return structured_reference(query, allow_adverse_alias=True)
    return None


def _reference(query):
    from .care_details import reference_topic
    query = reference_topic(query)
    raw = surface(query)
    if re.search(r'\bmồi\b', raw):
        # The folded form collides with the application site “môi”.
        return None
    pattern = r'(.+?) có (?:(?:bao nhiêu|mấy) (?:loại|nhóm|dạng|kiểu)|những (?:loại|nhóm|dạng|kiểu) nào)'
    inventory = re.fullmatch(pattern, raw) or (raw == fold(raw) and re.fullmatch(fold(pattern), raw))
    if inventory:
        subject = inventory[1]
        matches = []
        for key, record in records().items():
            names = record.get('classification_subjects', ())
            if subject in names or (subject == fold(subject) and any(fold(name) == subject for name in names)):
                matches.append(key)
        if matches:
            return matches[0] if len(matches) == 1 else None
        return structured_reference(query)
    structured = structured_reference(query) or recover_bounded_subject(raw)
    if structured:
        return structured
    structure = structural_key(query)
    if structure in {('definition', 'toner'), ('definition', 'nuoc can bang da')}:
        return 'toner_definition'
    question = intent_terms(search_normalize(surface(query)))
    mist = r'(?:nuoc )?xit khoang'
    substitute = r'thay(?: the)?(?: hoan toan)?(?: cho)?'
    routine = r'(?: (?:trong|o) (?:quy trinh|chu trinh) (?:duong|cham soc) da)?'
    toner_name = r'(?:nuoc (?:can bang da|hoa hong)|toner)'
    # Search normalization turns slash and parenthesized aliases into spaces.
    toner_aliases = rf'{toner_name}(?: {toner_name})?'
    targets = (
        (r'kem chong nang', 'mist_sunscreen_substitution'),
        (toner_aliases, 'mist_toner_substitution'),
    )
    for target, key in targets:
        step = rf'(?:buoc )?{target}{routine}'
        if re.fullmatch(
            rf'(?:{mist} (?:co )?(?:the )?(?:dung )?{substitute} {step} (?:duoc )?khong'
            rf'|(?:co the |co nen )?(?:dung )?{mist} {substitute} {step} (?:duoc )?khong'
            rf'|{step} co the (?:duoc )?{substitute} bang {mist} (?:duoc )?khong)',
            question,
        ):
            return key
    definition_subject = structure[1] if structure and structure[0] == 'definition' else None
    if definition_subject is None:
        explicit_definition = re.fullmatch(r'(.+?) (?:duoc )?dinh nghia (?:nhu the nao|ra sao)', question)
        if explicit_definition:
            definition_subject = explicit_definition[1]
    # Opt-in by verified subject and facet. Extra qualifiers stay in the
    # structural subject and cannot be inherited from an unqualified record.
    valid_facets = {
        "definition": "definition_subjects",
        "precautions": "precaution_subjects",
        "causes": "cause_subjects",
        "recommendation": "recommendation_subjects",
        "cleaning_components": "cleaning_component_subjects",
        "finger_application": "finger_application_subjects",
        "prevention": "prevention_subjects",
        "population_limit": "population_limit_subjects",
    }
    facet = ("definition", definition_subject) if definition_subject else structure
    if not facet:
        recommendation = re.fullmatch(r'(?:co )?nen (.+?) (?:duoc )?khong', question)
        recommendation = recommendation or re.fullmatch(r'(.+?) duoc khong', question)
        if recommendation:
            facet = ("recommendation", recommendation[1])
    if not facet:
        components = re.fullmatch(
            r'(?:cac )?(?:thanh phan|chat) lam sach (?:chinh )?(?:cua|trong) (.+?)(?: la gi| gom nhung gi)?',
            question,
        )
        finger = re.fullmatch(
            r'(?:(?:co )?nen )?(?:dung )?ngon(?: tay)? nao (?:de )?(?:thoa|boi|tan) (.+)',
            question,
        )
        if components:
            facet = ("cleaning_components", components[1])
        elif finger:
            facet = ("finger_application", finger[1])
    if not facet:
        prevention = re.fullmatch(
            r'(?:lam cach nao de |lam sao de |cach )?(?:ngan ngua|phong ngua|han che|giam|chong)(?: chong)? (.+)',
            question,
        )
        population = re.fullmatch(
            r'(?:ai|nhung ai|doi tuong nao) (?:khong nen|can tranh) (?:su dung|dung|boi|thoa) (.+)', question,
        )
        if prevention:
            facet = ("prevention", prevention[1])
        elif population:
            facet = ("population_limit", population[1])
    if facet and facet[0] in valid_facets:
        metadata = valid_facets[facet[0]]
        matches = [key for key, record in records().items() if facet[1] in record.get(metadata, ())]
        if len(matches) == 1:
            return matches[0]
    for key, record in records().items():
        if key not in SURFACES and 'bounded_scope' not in record and any(legacy_pattern_matches(pattern, question) for pattern in record.get('query_patterns', [])):
            return key
    toner = r'(?:toner|nuoc can bang da)'
    if re.fullmatch(
        rf'(?:(?:nhung |cac )?luu y khi dung {toner} cho da kho'
        rf'|da kho dung {toner} can luu y gi|dung {toner} cho da kho can luu y gi)', question
    ):
        return 'dry_skin_toner_precautions'
    cleanser = r'sua rua mat'
    if re.fullmatch(
        rf'(?:da kho co (?:nen|can) dung {cleanser}(?: khong)?'
        rf'|co (?:nen|can) dung {cleanser} cho da kho(?: khong)?'
        rf'|da kho nen chon {cleanser} (?:nao|nhu the nao))', question
    ):
        return 'dry_skin_cleanser'
    if re.fullmatch(r'(?:co (?:can|nen) )?(?:boi|thoa) lai kem chong nang(?: khong)?', question):
        return 'sunscreen_reapplication'
    if re.fullmatch(
        r'(?:kem chong nang (?:co tac dung|bao ve(?: da)?|phat huy tac dung|dung duoc|keo dai)(?: trong| duoc)? bao lau'
        r'|(?:thoi gian|thoi luong) (?:bao ve|phat huy tac dung|tac dung) cua kem chong nang(?: la)? bao lau)',
        question,
    ):
        return 'sunscreen_duration'
    return legacy_equivalent(query)


@lru_cache(maxsize=1)
def evidence_clarification_rules():
    data = json.loads(PATH.read_text(encoding="utf-8-sig"))
    return [(re.compile(pattern), reply) for pattern, reply in data.get("evidence_clarifications", ())]


def evidence_clarification(query):
    if fitting_ids.get() is not None:
        # These patterns lack record-level provenance.
        return None
    normalized = search_normalize(surface(query))
    return next((reply for pattern, reply in evidence_clarification_rules() if pattern.fullmatch(normalized)), None)


def source_clause_plan(record, query):
    """Build only reviewed clauses with their own source metadata."""
    clauses = record.get("source_clauses", ())
    conditions = record.get("source_clause_conditions", ())
    q = search_normalize(surface(query))
    if conditions and not any(re.search(rf"\b{re.escape(search_normalize(term))}\b", q) for term in conditions):
        return []
    plan = [(clause["text"], [record["evidence"][i]["url"] for i in clause["evidence_indexes"]])
            for clause in clauses]
    if key := record.get('detail_slot_key'):
        from .care_details import clarification
        if prompt := clarification(key, query):
            plan.append((prompt, plan[-1][1]))
    return plan


def respond_single(query):
    key = reference(query)
    if key is None:
        return None
    record = records()[key]
    answer, evidence = record['answer'], record['evidence']
    clauses = source_clause_plan(record, query)
    if clauses:
        answer = '\n\n'.join(text for text, _ in clauses)
    sections = record.get('answer_sections', [])
    retained = record.get('retained_points', [])
    if sections or retained:
        question = search_normalize(surface(query))
        def mentions(term):
            return re.search(rf'\b{re.escape(search_normalize(term))}\b', question) is not None
        def applicable(section):
            return (any(mentions(term) for term in section['conditions'])
                    and not any(mentions(term) for term in section.get('excludes', ()))
                    and all(any(mentions(term) for term in group)
                            for group in section.get('requires', ())))
        selected = [section for section in sections if applicable(section)]
        additions = [point for point in retained if applicable(point)]
        indexes = ({index for section in selected for index in section['evidence_indexes']}
                   if selected else set(record.get('base_evidence_indexes', range(len(evidence)))))
        parts = [section['answer'] for section in selected] if selected else [answer]
        for point in additions:
            if point['answer'] not in parts:
                parts.append(point['answer'])
            indexes.update(point['evidence_indexes'])
        answer = '\n\n'.join(parts)
        evidence = [item for index, item in enumerate(evidence) if index in indexes]
    if clauses and answer == '\n\n'.join(text for text, _ in clauses):
        urls = dict.fromkeys(url for _, links in clauses for url in links)
        by_url = {item["url"]: item for item in record["evidence"]}
        evidence = [by_url[url] for url in urls]
    coverage_limit = record.get('coverage_limit')
    if not coverage_limit and record.get('count_coverage_limit'):
        from .relevance import requested_facets
        if 'count' in requested_facets(search_normalize(query)):
            coverage_limit = record['count_coverage_limit']
    if coverage_limit:
        answer = answer + '\n\n' + coverage_limit
    return dict(
        answer=answer, status='clarification' if coverage_limit else 'answered', accepted=not coverage_limit,
        reason='cited_reference_update', reference_update=key,
        original_source_ids=list(record['original_source_ids']),
        source_id=None, source_ids=[], claims=[], source_answers=[],
        source_links=[dict(source_id=key, urls=[item['url'] for item in evidence], issue=None,
                           cell=None, invalid_urls=[], origin='external_reference_update')],
        **({'partial_reference': True} if coverage_limit else {}),
    )


def respond(query):
    single = respond_single(query)
    if single:
        return single
    from .answer_contracts import ORDER_QUESTION, frame
    from .scope import classify
    # Keep a reviewed order answer and an independent decision separate.
    # A conjunction inside a product list does not qualify.
    parts = re.split(r'\s+v[aà]\s+', unicodedata.normalize("NFC", query), flags=re.I)
    matches = []
    for boundary in range(1, len(parts)):
        left = " và ".join(parts[:boundary])
        right = " và ".join(parts[boundary:])
        left_order = bool(ORDER_QUESTION.search(search_normalize(left)))
        right_order = bool(ORDER_QUESTION.search(search_normalize(right)))
        if left_order == right_order:
            continue
        decision = right if left_order else left
        if frame(decision)['intent'] != 'decision':
            continue
        if any(classify(part)['scope'] != 'skincare' for part in (left, right)):
            continue
        first, second = respond_single(left), respond_single(right)
        if (first and second and first['reference_update'] != second['reference_update']
                and all(result['accepted'] for result in (first, second))):
            matches.append((first, second))
    if len(matches) != 1:
        return None
    first, second = matches[0]
    return {
        **first,
        'answer': first['answer'] + '\n\n' + second['answer'],
        'reference_update': 'compound_reviewed_references',
        'original_source_ids': list(dict.fromkeys(first['original_source_ids'] + second['original_source_ids'])),
        'source_links': first['source_links'] + second['source_links'],
    }


def verify(result):
    expected = respond(result.get('effective_query', ''))
    return expected is not None and all(result.get(key) == value for key, value in expected.items())
