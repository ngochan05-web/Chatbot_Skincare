"""Grammar-only equivalent forms; subjects come solely from loaded fitting rows."""
import re
import unicodedata
from .exact import question_key

FORMS={
 'causes':(r'^(?:tại sao|vì sao|do đâu) (.+)$',r'^nguyên nhân (?:gì khiến|gì gây ra|gì|dẫn đến|gây ra|gây|của) (.+?)(?: là gì)?$',r'^(.+?) (?:là )?(?:do đâu|vì sao|tại sao|nguyên nhân gì)$'),
 'classification_count':(r'^(.+?) có (?:bao nhiêu|mấy) (loại|nhóm|dạng|kiểu)$',),
 'benefits':(r'^(.+?) có (?:tác dụng|công dụng|lợi ích) gì$',r'^(.+?) (?:giúp gì|mang lại lợi ích gì)$',r'^(?:công dụng|tác dụng|lợi ích)(?: nổi bật| chính)? của (.+?)(?: là gì)?$'),
 'ingredient_purpose':(r'^(?:chất )?([a-z][a-z0-9-]{4,} trong mỹ phẩm) (?:được )?dùng để làm gì$',),
 'definition':(r'^(?:định nghĩa|khái niệm) (.+?)(?: là gì)?$',r'^(.+?) là (?:sản phẩm |thành phần |chất )?gì(?: vậy)?$'),
 'usage':(r'^(?:hướng dẫn )?cách (?:sử dụng|dùng) (.+?)(?: như thế nào)?$',r'^(.+?) (?:sử dụng|dùng) (?:như thế nào|ra sao)$'),
 'recognition':(r'^cách (?:nhận biết|nhận diện) (.+)$',r'^(?:nhận biết|nhận diện) (.+?) (?:như thế nào|ra sao)$'),
 'precautions':(r'^(?:những |các )?lưu ý khi (?:sử dụng|dùng) (.+)$',r'^(?:sử dụng|dùng) (.+?) cần lưu ý gì$'),
 'procedure':(r'^(.+?) hoạt động như thế nào$',r'^(?:hãy )?hướng dẫn (?:các bước|quy trình)(?: thực hiện)? (.+)$'),
}

def fold(text):
    """Accent folding only: retain numbers, punctuation, polarity and order."""
    return ''.join(c for c in unicodedata.normalize('NFD',text.casefold().replace('đ','d')) if unicodedata.category(c)!='Mn')

def causal_proposition(text):
    """Remove only a complete causal interrogative at a clause boundary."""
    raw=surface(text)
    for pattern in FORMS['causes']:
        match=re.fullmatch(fold(pattern),fold(raw))
        if match:
            # The folded and accented strings need not have equal code lengths.
            # Return the folded clause; callers use lexical evidence, not offsets.
            return match[1].strip()
    return None

def event_subject(subject,folded=False):
    """Canonicalize explicit after-event syntax, never swap the main action.

    Keep every word inside the event and phenomenon, including negation,
    quantities, skin types and additional symptoms. No bag-of-words identity.
    """
    xong=fold('xong'); after=fold('sau khi') if folded else 'sau khi'
    body=fold('da|môi|tóc|mắt') if folded else 'da|môi|tóc|mắt'
    match=re.fullmatch(r'(.+?) '+xong+r' ((?:'+body+r')\b.+)',subject)
    if match:return match[2]+' '+after+' '+match[1]
    return subject

def structural_key(text):
    """Unaccented grammar fallback. Ambiguous folded sources are rejected."""
    sig=signature(text)
    if sig:return sig[0],fold(sig[1])
    raw=fold(surface(text))
    for kind,patterns in FORMS.items():
        for pattern in patterns:
            match=re.fullmatch(fold(pattern),raw)
            if not match:continue
            subject=match[1].strip()
            if kind=='causes':subject=event_subject(subject,folded=True)
            if kind=='classification_count':subject+=' | '+match[2]
            if kind=='definition' and re.search(r'\b(?:co tac dung|cong dung|cach dung|su dung|khac|bao nhieu|may|va|hay)\b',subject):return None
            if subject:return kind,subject
    return None

def request_key(text):
    """Conservative request/predicate slots for shortened natural questions.

    Move the request operator only, keeping its entire argument in order.
    Negation, object, conditions, frequency and additional clauses survive.
    This is not keyword-set identity and supplies no new domain knowledge.
    """
    raw=surface(text)
    raw=re.sub(r'[,;]', ' ',raw)
    raw=re.sub(r'\s+',' ',raw).strip()
    if re.search(r'\b(?:và|trước|thay thế|so sánh|thứ tự)\b',raw):return None
    # An explicit request verb carries the intent at either end of the clause.
    request=re.search(r'\b(hạn chế|khắc phục|xử lý|kiểm soát)\b',raw)
    if request and re.search(r'\b(?:cách|làm sao|thế nào|ra sao)\b',raw):
        argument=raw[:request.start()]+' '+raw[request.end():]
        argument=re.sub(r'\b(?:làm cách nào|làm thế nào|làm sao|như thế nào|thế nào|ra sao|tình trạng|hiện tượng)\b',' ',argument)
        argument=re.sub(r'\b(?:cách|để|thì|phải|bị|được)\b',' ',argument)
        return 'request',request[1],' '.join(argument.split())
    if 'nhiệt độ' in raw and re.search(r'\bnước\b',raw) and re.search(r'\b(?:nào|sao)\b',raw):
        argument=re.sub(r'\b(?:nhiệt độ|nước|như thế nào|lý tưởng nhất|trong chu trình chăm sóc da)\b',' ',raw)
        argument=re.sub(r'\b(?:là|để|thì|nên|ở|nào)\b',' ',argument)
        return 'attribute','nhiệt độ nước',' '.join(argument.split())
    if 'bao lâu' in raw:
        argument=re.sub(r'\b(?:khoảng thời gian vàng tốt nhất để|bao lâu|là|thì)\b',' ',raw)
        # An explicit completed event already encodes "after"; retain xong.
        argument=re.sub(r'\bsau khi (.+?) xong\b',r'\1 xong',argument)
        return 'duration',' '.join(argument.split())
    return None

def surface(text):
    """Remove conversational scaffolding without discarding any proposition."""
    text=question_key(text)
    text=re.sub(r'^(?:vậy|thế thì)\s+','',text)
    text=re.sub(r'^(?:cho (?:mình|tôi) (?:hỏi|biết)|xin hỏi|bạn (?:giải thích|cho biết)|(?:mình|tôi) muốn (?:biết|hỏi))(?:\s*,\s*|\s+)','',text)
    text=re.sub(r'\s+(?:giúp (?:mình|tôi)(?: nhé)?|vậy bạn|với|nhé|ạ)$','',text)
    text=re.sub(r'\bsử dụng\b','dùng',text)
    text=re.sub(r'\bra sao\b','như thế nào',text)
    text=re.sub(r'\bmấy (loại|nhóm|dạng|kiểu)\b',r'bao nhiêu \1',text)
    return text

def signature(text):
    text=surface(text)
    text=re.sub(r'\s+(?:nghĩa là gì|được hiểu là gì)$',' là gì',text)
    skin_composition=re.fullmatch(r'(da (?:khô|dầu|nhạy cảm|hỗn hợp(?: thiên khô| thiên dầu)?|thường)) (?:chọn|dùng|nên chọn|nên dùng) (.+?) (?:chứa những gì|có thành phần gì)(?: thì tốt| là tốt| cho phù hợp)?',text)
    if skin_composition:return 'composition_for_skin',skin_composition.group(1)+' | '+skin_composition.group(2)
    popularity=re.fullmatch(r'tại sao (.+?)(?: lại)? phổ biến( trong .+)?',text)
    if popularity:return 'benefits',popularity.group(1)+(popularity.group(2) or '')
    for kind,patterns in FORMS.items():
        for pattern in patterns:
            match=re.fullmatch(pattern,text)
            if match:
                subject=match.group(1).strip()
                if kind=='causes':
                    # Normalize word order while retaining the negated action,
                    # frequency and explicit skin condition as separate slots.
                    skin=None
                    condition=re.search(r' (?:đối với|cho|với) (da (?:dầu|khô|nhạy cảm|thường|hỗn hợp))$',subject)
                    if condition:
                        skin=condition.group(1);subject=subject[:condition.start()]
                    else:
                        condition=re.match(r'(da (?:dầu|khô|nhạy cảm|thường|hỗn hợp)) (không nên .+)',subject)
                        if condition:skin=condition.group(1);subject=condition.group(2)
                    subject=re.sub(r'\blấy tay chạm mặt\b','chạm tay vào mặt',subject)
                    frequency=re.fullmatch(r'không nên thường xuyên (.+)',subject)
                    if frequency:subject='không nên '+frequency.group(1)+' thường xuyên'
                    if skin:subject+=' | '+skin
                    subject=event_subject(subject)
                if kind=='classification_count':subject+=' | '+match.group(2)
                # A named method can be explained by its own process definition.
                # Learn only the literal method name from fitting question text.
                if kind=='definition' and subject.startswith('quy trình của phương pháp '):
                    subject=subject[len('quy trình của phương pháp '):]
                    gloss=re.fullmatch(r'([a-z]+(?: [a-z]+)+)\s+\(([^()]+)\)',subject)
                    if gloss and not re.search(r'\d|\b(?:da|mụn|không|chưa|nếu|cho)\b',gloss.group(2)):
                        subject=gloss.group(1)
                # A multi-intent sentence must not collapse into a bare definition.
                if kind=='definition' and re.search(r'\b(?:có tác dụng|công dụng|cách dùng|sử dụng|khác|bao nhiêu|mấy|và|hay)\b',subject):return None
                if subject:return kind,subject
    return None

def index(rows):
    result={}
    for row in rows:
        result.setdefault(('surface',surface(row['question'])),[]).append(row)
        result.setdefault(('folded_surface',fold(surface(row['question']))),[]).append(row)
        request=request_key(row['question'])
        if request:result.setdefault(('request',request),[]).append(row)
        key=signature(row['question'])
        if key and re.fullmatch(r'tại sao (.+?)(?: lại)? phổ biến( trong .+)?',question_key(row['question'])):
            # Popularity alone is not evidence of useful effects. Require the
            # fitting answer to explicitly discuss multiple benefits/functions.
            if len(re.findall(r'\b(?:giúp|ưu điểm|công dụng|lợi ích)\b',row['answer'],re.I))<2:continue
        if key and key[0]=='procedure':
            steps=re.findall(r'\b(?:bước|đêm|ngày)\s+(\d+)\s*[:.)]',row['answer'],re.I)
            if len(set(steps))<2:continue
        if key:
            result.setdefault(key,[]).append(row)
            result.setdefault(('structure',structural_key(row['question'])),[]).append(row)
    return {key:sorted(values,key=lambda r:r['id']) for key,values in result.items()}

def match(text,questions):
    raw=surface(text)
    rows=questions.get(('surface',raw),[]) or questions.get(signature(text),[])
    if not rows:rows=questions.get(('request',request_key(text)),[])
    # Accents themselves distinguish mặt/mắt and môi/mồi. Use folded identity
    # only for a genuinely unaccented input, with collision checks below.
    if not rows and raw==fold(raw):
        rows=(questions.get(('folded_surface',fold(raw)),[])
              or questions.get(('structure',structural_key(text)),[]))
    # Never hide contradictory answers behind a paraphrase shortcut.
    return rows if rows and len({r['answer'] for r in rows})==1 else []
