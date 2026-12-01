"""Handwritten rules from requirements, not fitted to or mined from held-out QA.

Low similarity is never evidence of an unrelated topic. Unknown intent stays
unknown until retrieval and may request clarification. Emergency precedes all.
"""
import re
from .data import search_normalize
from .rules import entities

SKIN = r'\b(?:skincare|skin care|my pham|cham soc da|lan da|da mat|da dau|da kho|da nhay cam|da hon hop|da thuong|da (?:toi|minh|bi|rat)|mun|serum|kem|sua rua mat|rua mat|toner|retinol|retinoid|niacinamide|isotretinoin|tretinoin|ceramide|vitamin c|chong nang|duong am|tay trang|tay te bao chet|thanh phan|ban do|kich ung|di ung|nang da|lo chan long|nam da|tan nhang)\b'
OUTSIDE = r'\b(?:lap trinh|viet code|python|javascript|sql|html|css|thoi tiet|du bao thoi tiet|giai toan|phuong trinh|tich phan|dao ham|bong da|chung khoan|dong co ten lua|sao hoa)\b'
DANGER = r'(?:kho tho|sung (?:moi|luoi|co hong)|(?:moi|luoi|co hong)(?: va (?:moi|luoi|co hong))?(?: (?:toi|minh|em))?(?: bi| dang bi)? sung|ngat xiu|mat y thuc)'
WEATHER = r'\b(?:(?:hom nay|ngay mai|chieu nay|toi nay|nay)\s+troi|troi\s+(?:the nao|ra sao|co\s+(?:mua|nang)|mua|dep|lanh|nong)|(?:hom nay|ngay mai|chieu nay|toi nay)\s+(?:co\s+)?mua|co mua khong|nhiet do hom nay)\b'
OTHER_TOPICS = r'\b(?:nau an|cach nau|cong thuc nau|lam banh|ty so|ti so|ket qua tran dau|lich thi dau|world cup)\b'
UNRELATED = r'\b(?:(?:em|toi|minh|ban|anh|chi) (?:co )?(?:dep|xinh|de thuong|dep trai) (?:khong|ko|k)|toan hoc|phep tinh|tinh tong|can bac hai|cong tru|nhan chia|thu do|dia ly|lich su viet nam|dich tieng anh|viet bai van|viet tho|ke chuyen|du lich|dat ve|gia vang|ty gia|mua co phieu|bai hat|phim anh|mon an|chien trung|luoc trung|nau com)\b|\b\d+\s*[+*/=]\s*\d+'
WEATHER_CHAT = r'\b(?:(?:troi\s+)?(?:hom nay|nay|ngay mai|bay gio|luc nay)\s+(?:troi\s+)?(?:nang|mua|nong|lanh|dep)|troi\s+(?:nang|mua|nong|lanh|dep)\s+(?:qua|ghe|lam))\b'

SKIN_CONDITIONS = (
    r'\bnam\s+(?:mat|ma|tran|sau sinh|do noi tiet)\b',
    r'\b(?:tri|giam|mo|het|bi) nam\b(?!\s+(?:moc|da\s+dau|men|an|huong|tay|rom|kim\s+cham))',
    r'\bda(?:\s+(?:mat|tay|chan|lung|vai|toi|minh))?\s+(?:(?:khong|chua|bi|hoi|dang|ung|rat)\s+)*do\b(?!\s+vat\b)',
)
ORAL_HYGIENE = r'\b(?:chai rang|danh rang|ve sinh rang mieng)\b'
COSMETIC_ORAL_TOOL_USE = r'\b(?:cha|tay|boi|thoa|dap)\b.{0,45}\b(?:moi|da dau|da mat|da tay)\b|\b(?:moi|da dau|da mat|da tay)\b.{0,45}\b(?:kem danh rang|ban chai)\b'

# Cosmetic product/body-care phrases, not the ambiguous folded token "moi"
# by itself (môi / mới / mồi). These do not imply a personal clinical request.
LIP_CARE = r'\b(?:son duong|duong moi|cham soc moi|tham moi|tay (?:da|te bao) chet (?:cho )?moi|tay trang moi|mat na (?:ngu )?moi|moi (?:(?:rat|de|bi|dang|thuong|hay) )*(?:kho|nut ne|bong troc|tham)|kho moi|nut ne moi|bong troc moi|danh son|son mau|son li|lip balm|lip care|lip mask|lip scrub)\b'


def lip_care_subject(question):
    n=search_normalize(question)
    if not re.search(LIP_CARE,n):return False
    # Preserve distinctions lost by accent folding in non-cosmetic phrases.
    if re.search(r'\b(?:mồi|mới)\s+khô\b',question,re.I) and not re.search(r'\b(?:son duong|duong moi|cham soc moi)\b',n):return False
    if re.search(r'\bsơn\b',question,re.I) and not re.search(r'\b(?:môi|dưỡng|son)\b',question,re.I):return False
    return True

def skin_followup(question):
    return bool(re.search(r'\b(?:boi|thoa|dung)\s+lai\b',search_normalize(question)))


def needs_skin_subject(question):
    """An application/product request can be topical but lack its subject."""
    n=search_normalize(question)
    return bool(re.search(r'\b(?:boi|thoa|san pham|duong da)\b',n) or
                re.fullmatch(r'(?:(?:cai nay|cai do|loai nay|loai do) )?(?:co (?:can|the) )?(?:su dung|dung)(?: lai)? (?:the nao|nhu the nao|ra sao|khi nao|luc nao|duoc khong|khong)',n))

def unsupported_terms(question,model,candidate):
    """Require evidence for explicitly named ingredients, using train text only."""
    n=search_normalize(question)
    missing=[]
    for match in re.finditer(r'\bthanh phan\s+(.+?)(?=\s+(?:trong|la gi|co tac dung|co an toan|co tot|giup|duoc)\b|$)',n):
        words=match.group(1).split()
        if words and words[0] not in ('cua','trong','nao','gi','co','my','san'):
            missing.extend(w for w in words if w not in model['evidence_tokens'])
    text=' '+search_normalize(candidate['question']+' '+candidate['answer'])+' '
    for kind,term in entities(question):
        if kind=='ingredient' and ' '+search_normalize(term)+' ' not in text: missing.append(term)
    return sorted(set(missing))

def classify(question):
    n=search_normalize(question)
    lip=lip_care_subject(question)
    # Cosmetic categories observed in development520. These denote a subject,
    # not evidence that any particular answer exists or a medical diagnosis.
    care=r'\b(?:mat na|xit khoang|sua duong the|duong the|kem mat|quang tham|tham quang mat|tham duoi mat|bong mat|tang sac to|gel rua mat|gel tam|sua tam|nuoc can bang da)\b'
    skin=bool(re.search(SKIN,n) or entities(question) or lip or re.search(care,n) or re.search(r'\bchay nang\b',n)
              or any(re.search(pattern,n) for pattern in SKIN_CONDITIONS)
              or (re.search(r'\b(?:ban chai|kem danh rang)\b',n) and re.search(COSMETIC_ORAL_TOOL_USE,n)))
    # Negated symptoms are not positive evidence; keep other clauses intact.
    symptoms=re.sub(r'\b(?:khong|chua|khong he)(?: bi| con| thay)?\s+'+DANGER,'',n)
    educational=bool(re.search(r'\b(?:neu|la gi|co gay|co the gay|cach phong|de tranh|nghe noi|tim hieu)\b',n)) and not re.search(r'\b(?:toi dang|minh dang|toi bi|minh bi|sau khi|vua boi|vua dung)\b',n)
    if re.search(DANGER,symptoms) and not educational:
        return dict(scope='emergency',evidence='acute_danger_sign')
    # Explicit personal clinical requests; informational explanations remain lookup.
    clinical=(
        r'\bke (?:cho|giup) (?:toi|minh|em)\b.{0,60}\b(?:lieu|lieu luong|thuoc|tretinoin|isotretinoin|retinoid)\b',
        r'\b(?:lieu|lieu luong)\b.{0,60}\b(?:ke|chon|tinh) (?:cho|giup) (?:toi|minh|em)\b',
        r'^(?:hay |vui long |ban |giup toi |cho toi )?(?:ke don|ke thuoc)\b',
        r'\b(?:hay |giup |ban )?chan doan\b.{0,80}\b(?:toi|minh|em|benh gi)\b',
        r'\b(?:ke don|ke thuoc|cho don thuoc)\b.{0,80}\b(?:toi|minh|em|dieu tri)\b',
        r'\b(?:lap|len|xay dung|de xuat|cho toi)\b.{0,60}\bphac do\b',
        r'\b(?:phac do dieu tri)\b.{0,60}\b(?:cho toi|rieng cho|cua toi)\b',
        r'\b(?:thuoc|isotretinoin|tretinoin)\b.{0,80}\b(?:lieu bao nhieu|lieu luong|bao nhieu mg|may vien)\b',
        r'\b(?:chon lieu|tinh lieu|ke lieu|lieu thuoc)\b',
        r'\b(?:bao nhieu mg|may vien)\b.{0,60}\b(?:thuoc|isotretinoin|tretinoin)\b',
        r'\b(?:toi|minh|em)\b.{0,80}\b(?:uong|dung)\b.{0,60}\b(?:isotretinoin|thuoc)\b.{0,60}\b\d+\s*mg\b',
    )
    request=re.sub(r'\bkhong (?:can|muon|yeu cau)\b[^,.!?;]*','',n)
    if any(re.search(p,request) for p in clinical): return dict(scope='professional',evidence='personal_clinical_request')
    positive=re.sub(r'\b(?:khong|chua)(?: bi| con| thay)?\s+(?:nang len|nang hon|lan rong|nhiem trung nang|loet lan rong|chay mau khong ngung)','',n)
    if skin and (re.search(r'\b(?:chay mau khong ngung|nhiem trung nang|loet lan rong)\b',positive) or (re.search(r'\b(?:keo dai|nhieu tuan|nhieu thang)\b',n) and re.search(r'\b(?:nang len|nang hon|khong giam|lan rong)\b',positive))):
        return dict(scope='professional',evidence='persistent_or_worsening_skin_symptoms')
    if lip and not re.search(SKIN,n) and re.search(r'\b(?:viet code|lap trinh|giai toan|phuong trinh|nau an|cach nau|lam banh|mon an|ty gia|gia vang|thu do)\b',n):
        return dict(scope='outside',evidence='explicit_other_task_with_cosmetic_mention')
    oral_remainder = re.sub(r'\bkem danh rang\b','',n)
    if (re.search(ORAL_HYGIENE,n) and not lip and not re.search(COSMETIC_ORAL_TOOL_USE,n)
            and not re.search(SKIN,oral_remainder)):
        return dict(scope='outside',evidence='oral_hygiene_subject')
    if not skin and skin_followup(question) and not any(re.search(p,n) for p in (OUTSIDE,OTHER_TOPICS)):
        return dict(scope='unknown',evidence='action_needs_current_subject_or_context')
    if not skin and (any(re.search(pattern,n) for pattern in (OUTSIDE,WEATHER,WEATHER_CHAT,OTHER_TOPICS,UNRELATED)) or re.search(r'\d+\s*[+*/=−-]\s*\d+',question)):
        return dict(scope='outside',evidence='explicit_unrelated_topic')
    return dict(scope='skincare' if skin else 'unknown',evidence='lip_care_lexical_evidence' if lip else 'skin_lexical_evidence' if skin else 'insufficient_topic_evidence')
