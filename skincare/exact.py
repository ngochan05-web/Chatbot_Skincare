"""Conservative exact-question routing over the loaded training partition only."""
import re
import unicodedata


def question_key(text):
    # Do not use retrieval folding here: punctuation can encode a concentration,
    # product name, negation or formula. Only case, Unicode form, whitespace and
    # terminal question/exclamation marks are cosmetic for exact routing.
    text=unicodedata.normalize('NFC',text).casefold()
    return re.sub(r'\s+',' ',text).strip().rstrip('?!').rstrip()

def answer_key(text):
    """Conservative duplicate equivalence: retain %, decimals and all conditions."""
    return re.sub(r'\s+',' ',unicodedata.normalize('NFC',text).casefold()).strip()


def question_index(rows):
    index={}
    for row in rows:
        index.setdefault(question_key(row['question']),[]).append(row)
    # Stable canonical choice for duplicate questions; never concatenate possibly
    # conflicting answers. Preserve every alternative ID for internal inspection.
    return {key:sorted(values,key=lambda row:row['id']) for key,values in index.items()}


def match(text,index):
    return index.get(question_key(text),[])
