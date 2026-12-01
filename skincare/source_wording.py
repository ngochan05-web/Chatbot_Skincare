"""Reviewed wording edits, never facts, applied without changing source bytes.

Every replacement carries its original offsets. No spelling guesser, external
knowledge, benefit expansion, number editing or automatic medical paraphrase.
"""
import re

SPELLINGS={'sừng giài':'sừng già','hấp dưỡng chất':'hấp thụ dưỡng chất'}
PRESERVATIVE_PURPOSE=(
    r'(?P<purpose>Các nhà sản xuất đưa (?P<ingredient>[\w -]{1,55}) '
    r'trong mỹ phẩm để bảo quản sản phẩm)(?=\.)'
)
PATTERN=re.compile(
    '|'.join(re.escape(s) for s in SPELLINGS)
    +r'|\bhoàn toàn (?=(?:cần|nên)\b)|(?<!\w)'+PRESERVATIVE_PURPOSE,
    re.I,
)

def polish(text, *, rewrite_purpose=False):
    edits=[];pieces=[];start=0
    for m in PATTERN.finditer(text):
        original=m[0]
        if m['purpose']:
            if not rewrite_purpose:
                continue
            ingredient=m['ingredient']
            if re.search(r'\b(?:không|chưa|chẳng|trừ|chỉ)\b',ingredient,re.I):
                continue
            replacement=f'{ingredient[:1].upper()}{ingredient[1:]} được dùng để bảo quản mỹ phẩm'
            kind='state_preservation_purpose_directly'
        elif original.casefold() in SPELLINGS:
            replacement=SPELLINGS[original.casefold()]
            if original[:1].isupper():replacement=replacement[:1].upper()+replacement[1:]
            kind='reviewed_spelling'
        else:
            # Never change "không/chưa hoàn toàn cần" into "không/chưa cần".
            clause=re.split(r'[.!?;\n]',text[:m.start()])[-1]
            if re.search(r'\b(?:không|chưa|chẳng)\b',clause,re.I):continue
            replacement='';kind='remove_emphasis'
        pieces.extend([text[start:m.start()],replacement]);start=m.end()
        edits.append(dict(start=m.start(),end=m.end(),original=original,replacement=replacement,kind=kind))
    pieces.append(text[start:])
    return ''.join(pieces),edits

def source_edits(source_id,parts):
    result=[]
    for part in parts:
        _,edits=polish(part['text'])
        for edit in edits:
            result.append({**edit,'source_id':source_id,'start':part['start']+edit['start'],'end':part['start']+edit['end']})
    return result
