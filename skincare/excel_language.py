"""Read existing segmentation; admit only verified fitting rows, never test text.

Workbook has no entity/intent labels. Underscores supply phrase boundaries only.
"""
from .integrity import require
import re
import openpyxl
from decimal import Decimal
from .data import ROOT, digest, normalize, search_normalize as norm
from .relevance import requested_facets

PATH = ROOT / 'DATA_CLEAN.xlsx'
SHEET = 'Dữ liệu 6 cột'
HEADERS = ('STT', 'CÂU HỎI GỐC', 'CÂU HỎI ĐÃ LÀM SẠCH',
           'CÂU HỎI ĐÃ TÁCH TỪ', 'CÂU TRẢ LỜI GỐC',
           'CÂU TRẢ LỜI ĐÃ LÀM SẠCH', 'CÂU TRẢ LỜI ĐÃ TÁCH TỪ')

def load(rows):
    book = openpyxl.load_workbook(PATH, read_only=True, data_only=True)
    try:
        sheet = book[SHEET]
        require(tuple(next(sheet.iter_rows(min_row=3, max_row=3, values_only=True))) == HEADERS, 'Integrity check failed in skincare/excel_language.py')
        # Select IDs BEFORE reading lexical values into the fitted resource.
        selected = {int(r['id'].rsplit('_',1)[1]):r for r in rows}
        admitted = {}; phrases = {}; phrase_forms = {}
        for number, cells in enumerate(sheet.iter_rows(min_row=4,values_only=True),4):
            if number not in selected: continue
            row = selected[number]
            require(cells[2] == row['question'] and cells[5] == row['answer'], ('Excel/source mismatch', number))
            require(isinstance(cells[3], str) and isinstance(cells[6], str), 'Integrity check failed in skincare/excel_language.py')
            admitted[row['id']] = dict(sheet=SHEET,row=number,question_tokens=cells[3],answer_tokens=cells[6],
                                       original_question=cells[1],original_answer=cells[4])
            for column in (3,6):
                for token in re.findall(r'\w+(?:_\w+)+',cells[column]):
                    phrase=norm(token)
                    phrase_forms.setdefault(phrase, set()).add(normalize(token))
                    phrases.setdefault(phrase,[]).append(dict(source_id=row['id'],sheet=SHEET,row=number,column=column+1,token=token))
        require(len(admitted) == len(rows), 'Integrity check failed in skincare/excel_language.py')
        return dict(path=PATH.name,sha256=digest(PATH),rows=admitted,phrases=phrases,
                    columns=list(HEADERS),labels_available=False,
                    phrase_forms={key: sorted(forms) for key, forms in phrase_forms.items()})
    finally: book.close()

def analyze(text,resource):
    normalized=norm(text); matches=[]
    # Longest phrase wins at each position; keep punctuation/numbers separately.
    words=normalized.split(); accented=normalize(text).split(); i=0; tokens=[]
    forms=resource.get('phrase_forms', {})
    while i<len(words):
        found=next((' '.join(words[i:i+n]) for n in range(min(8,len(words)-i),1,-1)
                    if phrase_supported(words[i:i+n], accented[i:i+n], resource['phrases'], forms)),None)
        if found:
            matches.append(found);tokens.append(found.replace(' ','_'));i+=len(found.split())
        else: tokens.append(words[i]);i+=1
    facets=requested_facets(normalized)
    if re.search(r'\b(?:tai sao|vi sao|nguyen nhan|do dau)\b',normalized):facets.append('causes')
    if re.search(r'\b(?:so sanh|khac nhau|khac gi)\b',normalized):facets.append('comparison')
    if not facets and re.search(r'\b(?:dung|boi|thoa|cham soc)\b',normalized):facets.append('usage')
    return dict(tokens=tokens,phrases=matches,intents=list(dict.fromkeys(facets)),
                negations=re.findall(r'\b(?:không nên|không phải|không|chưa|tránh|đừng)\b',normalize(text)),
                concentrations=re.findall(r'\d+(?:[.,]\d+)?\s*%',text),
                conditions=re.findall(r'\b(?:ban đêm|ban ngày|buổi tối|buổi sáng|da khô|da dầu|da nhạy cảm|khi\b[^?.,;]*)',text,re.I))


def phrase_supported(folded, accented, phrases, forms):
    key = ' '.join(folded)
    if key not in phrases:
        return False
    candidates = forms.get(key)
    if candidates is None or ' '.join(accented) in candidates:
        return True
    # An unaccented token can expand a candidate; a differently accented
    # token cannot stand for it. Multiple compatible forms stay unresolved.
    return sum(all(actual == expected or actual == plain
                   for actual, expected, plain in zip(accented, form.split(), folded))
               for form in candidates) == 1

def constraint_reason(query,row):
    """Do not infer timing/concentration or reverse the proposition's polarity."""
    q=norm(query); answer=norm(row['answer']); source=norm(row['question'])
    if q==source:return None
    strengths=lambda text:{Decimal(v.replace(',','.')) for v in re.findall(r'(\d+(?:[.,]\d+)?)\s*%',text)}
    concentrations=strengths(query)
    if concentrations and not concentrations<=strengths(row['answer']):return 'concentration_evidence_missing'
    absent_action=re.search(r'\bkhong (?:su dung|dung|boi|thoa) (.+?)(?: thi| co| se| duoc| la|$)',q)
    if absent_action and absent_action.group(0) not in source+' '+answer:return 'negative_condition_evidence_missing'
    negative_effect=re.search(r'\bkhong gay (.+?)(?: dung khong| phai khong| hay khong|$)',q)
    if negative_effect and 'khong gay '+negative_effect.group(1) not in answer:return 'negative_assertion_evidence_missing'
    for pattern in (r'\b(?:ban dem|buoi toi)\b',r'\b(?:ban ngay|buoi sang)\b'):
        if re.search(pattern,q) and not re.search(pattern,answer):return 'timing_evidence_missing'
    for skin in ('da kho','da dau','da nhay cam','da hon hop','da thuong'):
        if skin in q and skin not in source+' '+answer:return 'skin_condition_evidence_missing'
    return None
