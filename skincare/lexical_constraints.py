"""Conservative literal constraints learned only from the current fitting rows.

No synonyms or product facts are inferred. Distinctive content phrases in a
query must occur in an answer's evidence; otherwise a nearby QA is insufficient.
"""
import re
from collections import Counter
from .data import search_normalize as n

# Grammar/function words, not domain facts. Excluding these avoids treating
# arbitrary question scaffolding as a necessary property of a product.
STOP=set('a ai anh ay ba ban bang bao bay bi boi cac cai can cho chi chinh chua co con cua cung da dang de den deu dieu do doi du duoc gi giua hay he hon khi khong la lai lam lan loai luc ma may minh moi mot nao nay nen neu nghe nhu nhung nhieu noi o phai qua ra rang rat roi sao sau se so su tai tat tay thi theo the thoi thu toi tot tren truoc trong tu tung va van vay ve vi voi vua xin hoi hay giup duoi cung duoc nhu nao nhat nay nua'.split())

def intent_terms(normalized):
 """Map synonymous question facets without rewriting subjects or conditions."""
 return re.sub(r'\b(?:tac dung khong mong muon|phan ung phu)\b','tac dung phu',normalized)

def canonical(text):
 """Normalize an onset verb, retaining acne subtype, quantity and conditions."""
 return re.sub(r'\b(?:len|noi)\s+(nhieu\s+)?mun\b',lambda m:'noi '+(m[1] or '')+'mun',intent_terms(n(text)))

def fit(rows):
 counts=Counter();vocab=set()
 for row in rows:
  text=canonical(row['question']+' '+row['answer']);tokens=text.split();vocab.update(tokens);found=set()
  for size in (2,3):
   for i in range(len(tokens)-size+1):
    words=tokens[i:i+size]
    if all(w not in STOP and re.fullmatch('[a-z]+',w) for w in words):found.add(' '.join(words))
  counts.update(found)
 return dict(phrases=sorted((p for p,df in counts.items() if 1<=df<=8),key=lambda p:(-len(p),p)),vocab=vocab)

def requirements(query,index):
 text=' '+canonical(query)+' ';found=[]
 for phrase in index['phrases']:
  if ' '+phrase+' ' in text and not any(' '+phrase+' ' in ' '+prior+' ' for prior in found):found.append(phrase)
 unknown=sorted({t for t in canonical(query).split() if len(t)>=3 and re.fullmatch('[a-z]+',t) and t not in STOP and t not in index['vocab']})
 return found,unknown

def missing(state,row):
 text=' '+canonical(row['question']+' '+row['answer'])+' '
 return state.get('unknown_content_words',[]) or [p for p in state.get('required_content_phrases',[]) if ' '+p+' ' not in text]
