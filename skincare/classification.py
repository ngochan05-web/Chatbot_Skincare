"""Count only explicit, contrasted category headings in one training answer.

This is a bounded inventory of groups named by the source, never an assertion
that those groups exhaust real-world taxonomy. No ingredient-specific facts.
"""
import re
from .data import search_normalize as normalize


def groups(row,subject):
    if not subject or not re.fullmatch(r'[a-z0-9 ]+',subject):return []
    headings=[];offset=0
    for line in row['answer'].splitlines(keepends=True):
        # A heading must introduce a following list, not merely mention a type
        # in a sentence about benefits, a negation or a hypothetical example.
        if line.rstrip().endswith(':') and not re.search(r'\b(?:khong|neu|gia su|vi du)\b',normalize(line)):
            found=re.search(r'\b(?:gốc|loại|nhóm)\s+(.+?)(?=\s+(?:thường|có|trong|được|bao gồm|gồm|là)\b|\s*:)',line,re.I)
            if found:
                label=found.group(1).strip();key=normalize(label)
                if key.startswith(subject+' ') and len(key.split())<=len(subject.split())+4:
                    start=offset+found.start(1)
                    headings.append(dict(text=label,start=start,end=start+len(label),line_start=offset,contrast=bool(re.search(r'\bnguoc lai\b',normalize(line)))))
        offset+=len(line)
    if len(headings)<2 or not any(h['contrast'] for h in headings[1:]):return []
    if len({normalize(h['text']) for h in headings})!=len(headings):return []
    for i,h in enumerate(headings):
        start=row['answer'].find('\n',h['end'])+1
        end=headings[i+1]['line_start'] if i+1<len(headings) else len(row['answer'])
        members=[x.strip() for x in row['answer'][start:end].splitlines() if x.strip()]
        if len(members)<2 or not all(re.search(r'[;.]\s*$',x) for x in members):return []
    return headings


def text(subject,headings):
    labels=[h['text'] for h in headings]
    joined=', '.join(labels[:-1])+' và '+labels[-1]
    return ('Trong dữ liệu hiện có, '+subject+' được đề cập theo '+str(len(labels))+' nhóm: '+joined+'. '
            'Đây là các nhóm được nêu trong nguồn, không phải khẳng định phân loại đầy đủ ngoài phạm vi dữ liệu.')


def result(row,subject,headings):
    # Recover the accented subject from the first literal source label.
    display=' '.join(headings[0]['text'].split()[:len(subject.split())])
    answer=text(display,headings)
    refs=[dict(source_id=row['id'],start=h['start'],end=h['end']) for h in headings]
    return dict(answer=answer,claims=[dict(text=answer,kind='explicit_source_groups',subject=subject,sources=refs,facets=['classification','count'])],
                source_ids=[row['id']],source_answers=[dict(id=row['id'],question=row['question'],answer=row['answer'])],
                classification_scope='groups_explicitly_named_in_one_training_source')


def verify(claim,canonical):
    refs=claim.get('sources',[])
    if not refs or len({r.get('source_id') for r in refs})!=1:return False
    row=canonical.get(refs[0]['source_id'])
    if row is None:return False
    headings=groups(row,claim.get('subject'))
    if not headings:return False
    expected=result(row,claim['subject'],headings)['claims'][0]
    return claim==expected
