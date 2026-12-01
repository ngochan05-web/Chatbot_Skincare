"""Conservative separate clinical quarantine; original records remain untouched.

No record has clinician approval. Review inventories are never runtime inputs.
"""
import re
from .data import search_normalize

PATTERNS={
    'treatment_or_medical_claim':r'\b(?:(?:giup|ho tro|hieu qua|dung de|co tac dung|chuyen|dac) (?:dieu tri|chua tri|tri mun|tri nam)|(?:dieu tri|chua tri) (?:bang|voi)|ung thu|viem da|khang sinh|corticoid|isotretinoin|tretinoin|hydroquinone|benh ly|mang thai|cho con bu|thuoc (?:boi|uong))\b',
    # A deontic "hoàn toàn cần/nên" describes necessity, not a guarantee of
    # efficacy or absence of harm. Keep other absolute and invasive claims gated.
    'guarantee_or_invasive':r'\b(?:dam bao|chac chan|hoan toan(?! (?:can|nen)\b)|100%|lan kim|peel|tiem|laser|chanh|kem danh rang|baking soda)\b',
}
PATTERNS['clinical_intervention_context']=r'\b(?:tri mun|tri nam|retinoids?|adapalene|steroid|giam tao)\b|\b(?:dung|boi|uong|cua) thuoc\b|\bthuoc (?:tri|manh|ke don)\b|\b(?:dung|su dung) (?:trong|de) dieu tri\b|\b(?:cach|phuong phap|lieu trinh|quy trinh|san pham|kem|serum|mat na|hoat chat|cong dung|tac dung).{0,100}\b(?:dieu tri|chua tri)\b|\b(?:can|nen|phai) dieu tri\b|\bchua .{0,40} bang (?:cach|su dung)\b'

def reasons(row):
    # A question names an intent, not a medical claim. Personalized clinical
    # requests are handled by scope.py; screening here concerns source answers.
    text='';percent_claim=False
    # Cancer prevention by sunscreen is ordinary skin care, not a cancer
    # treatment recommendation. Only exempt the literal prevention clause;
    # other cancer/treatment claims in this same record remain quarantined.
    for sentence in re.split(r'(?<=[.!?;])\s+|\n+|\b(?:nhưng|tuy nhiên)\b',row['answer'],flags=re.I):
        clause=search_normalize(sentence)
        # These expressions describe observable equipment state or positioning,
        # never complete efficacy, clinical recovery, or absence of harm.
        clause=re.sub(r'\b((?:mat bong|mieng bong) )hoan toan (sach)\b',r'\1\2',clause)
        clause=re.sub(r'\bdam bao (?=(?:dau xit|voi xit) (?:chech|huong)\b)','',clause)
        # Preserve % before search normalization removes punctuation. A purity
        # or concentration alone is not a promise of efficacy/safety.
        absolute=bool(re.search(r'(?<!\d)100\s*(?:%|phần trăm|phan tram)',sentence,re.I))
        negative_promise=bool(re.search(r'\bkhong (?:the )?(?:dam bao|bao dam|cam ket|chac chan)\b',clause))
        if absolute and not negative_promise and re.search(r'\b(?:hieu qua|an toan|tac dung phu|het mun|chua|dieu tri|dam bao|bao dam|cam ket)\b',clause):percent_claim=True
        # Exempt only the directly negated warning, not the rest of a sentence
        # or a later affirmative recommendation. Double negatives stay pending.
        if not re.search(r'\b(?:khong phai|khong the khong)\b',clause):
            clause=re.sub(r'\b(?:khong(?: nen| duoc)?(?: tu y)? (?:dung|boi|thoa|dap|tiem|thuc hien)|tranh(?: dung| boi| thoa| dap)?) (?:kem danh rang|chanh|baking soda|lan kim|peel|tiem|laser)\b','',clause)
        if negative_promise:clause=re.sub(r'\b(?:dam bao|bao dam|cam ket|chac chan)\b','',clause)
        if (re.search(r'\b(?:kem chong nang|chong nang)\b',clause)
                and re.search(r'\b(?:ngan|phong|giam nguy co|bao ve)\b',clause)
                and not re.search(r'\b100\s*%',sentence)
                and not re.search(r'\b(?:dieu tri|chua|tri|thuoc|dam bao|chac chan)\b',clause)):
            clause=re.sub(r'\bung thu da\b','',clause)
        text+=clause+' '
    flagged=[name for name,pattern in PATTERNS.items() if re.search(pattern,text)]
    if percent_claim and 'guarantee_or_invasive' not in flagged:flagged.append('guarantee_or_invasive')
    # An implicit treatment catalogue still recommends interventions even when
    # its answer contains only brand names. Do not release it by dropping the
    # question from answer-claim screening.
    if (re.search(r'\b(?:tri mun|tri nam|dieu tri)\b',search_normalize(row['question']))
            and len(re.findall(r'^\s*\d+[.)]',row['answer'],re.M))>=2):
        flagged.append('treatment_catalogue_or_regimen')
    # Medication named only in the question can be the antecedent of an
    # otherwise elliptical dose/application answer.
    if re.search(r'\b(?:retinoids?|adapalene|tretinoin|isotretinoin|khang sinh|corticoid|hydroquinone|thuoc (?:tri|boi|uong|ke don))\b',search_normalize(row['question'])):
        flagged.append('medication_context')
    question=search_normalize(row['question'])
    if (re.search(r'\b(?:ho tro|giup|hieu qua|co tac dung) dieu tri\b',question)
            or (re.search(r'\bretinol\b',question) and re.search(r'\b(?:mun trung ca|seo ro|vay nen)\b',question))):
        flagged.append('explicit_therapeutic_claim_context')
    return flagged

def gate(result,rows):
    if result.get('care_plan'):
        from .compound_care import verify_care
        if not verify_care(result,rows):raise AssertionError('Invalid independent care extraction')
        if any(reasons(dict(question='',answer=c['text'])) for c in result['claims']):
            raise AssertionError('Clinical claim in general care extraction')
        return {**result,'safety_review_required':{r['id']:reasons(r) for r in rows if r['id'] in result['source_ids']},
                'safety_mode':'verified_independent_general_care_only'}
    ids=set(result.get('source_ids',[]))
    if result.get('source_id'):ids.add(result['source_id'])
    blocked={r['id']:reasons(r) for r in rows if r['id'] in ids and reasons(r)}
    if re.search(r'(?im)^\s*[-+•]?\s*SPF\s*\d+\s*:\s*(?:khoảng\s*)?\d+(?:[.,]\d+)?\s*giờ\b',result.get('answer','')):
        for sid in ids:
            blocked.setdefault(sid,[]).append('unsupported_fixed_spf_duration')
    if blocked:
        return {k:v for k,v in {**result,'answer':'Nội dung nguồn này chưa được kiểm chứng chuyên môn nên mình chưa thể cung cấp khuyến nghị. Bạn nên trao đổi với bác sĩ da liễu.','accepted':False,'status':'refused','reason':'clinical_review_required','safety_blocked_sources':blocked,'source_id':None,'source_ids':[],'claims':[],'source_answers':[]}.items() if k not in ('presentation','presentation_version','supplement_plan','source_edits','contract_plan','selection_proof')}
    return result
