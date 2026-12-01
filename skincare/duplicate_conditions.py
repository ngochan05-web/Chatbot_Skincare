"""Resolve differing train-only duplicate answers by their explicit conditions."""
import re
from .data import search_normalize as norm
from .exact import question_index,answer_key
from .rules import entities

CLARIFY='Bạn đang hỏi về công dụng chung của xịt khoáng và toner, hay lựa chọn phù hợp với da dầu hoặc da khô?'

def skins(text):return {term for kind,term in entities(text) if kind=='skin'}

def resolve(question,history,rows):
    groups=[g for g in question_index(rows).values() if len({answer_key(r['answer']) for r in g})>1]
    from .question_forms import surface
    q=norm(surface(question));previous=(history or [{}])[-1]
    for group in groups:
        ids={r['id'] for r in group};base=norm(group[0]['question'])
        # This proposition is learned from the actual duplicate question, not
        # from a shared token such as "toner" in an unrelated question.
        topical=base in q or ('xit khoang' in base and 'toner' in base and
            'xit khoang' in q and 'toner' in q and re.search(r'\bthay(?: the)?\b',q))
        general_reply=bool(re.fullmatch(r'(?:ve )?(?:cong dung chung|tac dung chung|so sanh chung|so sanh (?:cong|tac) dung chung|tong quat|noi chung)',q))
        raw_surface=surface(question)
        skin_reply=bool(re.match(r'^(?:với )?da (?:dầu|khô|nhạy cảm|hỗn hợp|thường)\b',raw_surface))
        if raw_surface.isascii():skin_reply=bool(re.match(r'^(?:voi )?da (?:dau|kho|nhay cam|hon hop|thuong)\b',q))
        explicit_new_question=bool(re.search(r'\b(?:la gi|dinh nghia|cach|nen|dung|chon|tai sao|vi sao|nguyen nhan)\b',q))
        continued=False
        if (previous.get('reason')=='conditioned_duplicate' and previous.get('source_id') in ids
                and (previous.get('accepted') or previous.get('status')=='answered') and previous.get('claims')
                and (general_reply or (skin_reply and not explicit_new_question))):
            from .grounded import verify_claims
            continued=verify_claims(previous,rows)
        pending=continued or (previous.get('reason')=='duplicate_condition_needed' and
                 previous.get('status')=='clarification' and
                 set(previous.get('duplicate_candidate_ids',[]))==ids)
        if pending and re.fullmatch(r'(?:voi )?da (?:dau|kho|nhay cam|hon hop|thuong) thi sao',q):
            q=re.sub(r' thi sao$','',q)
        if not topical and not pending:continue
        if pending and not topical and not (skins(question) or general_reply):
            continue  # A new subject cannot complete an old clarification.
        used=False;condition_skins=skins(question)
        if topical and not condition_skins and re.search(r'\b(?:voi da toi|voi da minh|truong hop cua toi)\b',q):
            from .grounded import verify_claims
            if (previous.get('accepted') and previous.get('claims') and
                previous.get('source_id') in {r['id'] for r in rows} and verify_claims(previous,rows)):
                prior_skins=skins(previous.get('question',''))
                if len(prior_skins)==1:condition_skins=prior_skins;used=True
        general=bool(re.search(r'\b(?:cong dung chung|tac dung chung|so sanh chung|tong quat|noi chung)\b',q))
        result=dict(candidate_ids=sorted(ids),selected_id=None,question=CLARIFY,
                    context_used=bool(used or (pending and not topical)),condition_skins=sorted(condition_skins),
                    selection='needs_condition',canonical_question=group[0]['question'])
        # Do not discard extra age, strength, pregnancy or other new constraints.
        allowed=set(norm(group[0]['question']).split())|set('toi minh ban hoi ve cong tac dung chung so sanh tong quat noi cho voi da dau kho nhay cam thuong hon hop la thi neu trong truong hop cua loai nay do hay giua phu hoan toan phu hop'.split())
        if set(q.split())-allowed or re.search(r'\bkhong (?:phai )?da\b',q):
            result.update(selection='unsupported_condition',question='Mình chưa đủ thông tin để phân biệt các nguồn theo đầy đủ điều kiện bạn vừa nêu.');return result
        if general and condition_skins:return result
        if general:
            candidates=[r for r in group if not skins(r['answer'])]
        elif len(condition_skins)==1:
            candidates=[r for r in group if condition_skins<=skins(r['answer'])]
            if not candidates:
                result.update(selection='unsupported_condition',question='Mình chưa đủ thông tin để trả lời việc thay thế xịt khoáng và toner cho '+next(iter(condition_skins))+'.');return result
        else:return result
        if len(candidates)==1:
            result.update(selected_id=candidates[0]['id'],selection='general' if general else 'skin_condition')
        return result
    return None
