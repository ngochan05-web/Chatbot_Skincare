"""Deterministic answer planning from validated train-only sources.

Templates add structure, never facts. Every factual span has exact source offsets.
"""
from .integrity import require
import re
from .data import search_normalize as normalize
from .relevance import requested_facets,facet_coverage,evidence_reason,FACET_LABELS,FACETS,query_subject,catalogue_focus
from .scope import unsupported_terms
from . import responses,classification,precautions
from .rules import entities
from .exact import answer_key

VERSION='rule-grounded-v1'
CATALOGUE_INTRO='Một số sản phẩm được nhắc trong nguồn:'
CONTEXT_CLAUSE = re.compile(
    r'\b(?:khong|tranh|than trong|luu y|tuy nhien|ngoai tru|chi khi|neu|'
    r'truoc khi|sau khi|tuy theo|phu thuoc|voi dieu kien|trong truong hop|'
    r'dieu nay|loai nay|nhom nay|hoat chat nay|thanh phan nay|san pham nay|'
    r'nhu tren|theo do|ngoai ra|vi vay|do do|no)\b'
)


def source_scope_note(row):
    return 'Giới hạn nguồn: thông tin trên thuộc câu hỏi “'+row['question']+'”. Chưa đủ căn cứ để khẳng định đã bao quát đầy đủ câu hỏi hiện tại.'


def chunks(row):
    result=[]
    for line in re.finditer(r'[^\n]+',row['answer']):
        text=line.group()
        breaks=[] if re.match(r'\s*(?:\d+[.)]|[-•])',text) else list(re.finditer(r'(?<=[.!?])\s+(?=[A-ZÀ-Ỹ])',text))
        start=0
        for stop,end in [(b.start(),b.end()) for b in breaks]+[(len(text),len(text))]:
            part=text[start:stop];trimmed=part.strip()
            if trimmed:
                offset=line.start()+start+len(part)-len(part.lstrip())
                result.append(dict(text=trimmed,start=offset,end=offset+len(trimmed),source_id=row['id']))
            start=end
    return result


def common_duplicate_answer(rows,question):
    """Only an identical, qualified negative prefix of every duplicate.

    A conflicting exception or safety condition in any remainder disables this
    shortcut. It cannot manufacture a positive recommendation from benefits.
    """
    from .answer_contracts import frame,primary_supported
    if len(rows)<2 or frame(question)['intent']!='decision':return None
    parts=[chunks(row) for row in rows];common=[]
    for group in zip(*parts):
        if len({normalize(p['text']) for p in group})!=1:break
        common.append(group[0])
    if not common or not re.search(r'\bkhong (?:the|nen|duoc)\b',normalize(common[0]['text'])):return None
    for row,all_parts in zip(rows,parts):
        rest=' '.join(p['text'] for p in all_parts[len(common):])
        if re.search(r'\b(?:neu|tru khi|ngoai tru|chi khi|tuy nhien|nhung|tac dung phu|than trong|khong nen|can tranh|ngung)\b',normalize(rest)):return None
        if not primary_supported(row,question):return None
    row=rows[0]
    return dict(answer='\n'.join(p['text'] for p in common),source_id=row['id'],source_ids=[row['id']],
        source_answers=[dict(row)],claims=[dict(text=p['text'],sources=[dict(source_id=row['id'],start=p['start'],end=p['end'])],facets=[]) for p in common],
        accepted=True,status='answered',reason='shared_duplicate_conclusion',answer_mode=VERSION,
        duplicate_candidate_ids=[r['id'] for r in rows],selection_proof=dict(method='identical_negative_prefix',question=question,source_ids=[r['id'] for r in rows]),
        requested_facets=[],supported_facets=[],missing_facets=[])


def conflicts(first,second):
    """Reject merges when numeric/polarity evidence differs or qualifications need interpretation."""
    a,b=normalize(first['answer']),normalize(second['answer'])
    if any(re.search(r'\b(?:neu|chi khi|ngoai tru|tuy nhien|than trong)\b',s) for s in (a,b)):
        return True
    for unit in ('%', 'mg', 'ph'):
        pattern=r'(\d+(?:[.,]\d+)?)\s*'+re.escape(unit)
        x,y=set(re.findall(pattern,first['answer'].lower())),set(re.findall(pattern,second['answer'].lower()))
        if x and y and x!=y:return True
    for x in chunks(first):
        for y in chunks(second):
            left,right=normalize(x['text']),normalize(y['text'])
            for negative in ('khong ', 'chua '):
                if (negative in left)!=(negative in right) and left.replace(negative,'')==right.replace(negative,''):return True
            if ('tang ' in left and 'giam ' in right) or ('giam ' in left and 'tang ' in right):
                if re.sub(r'\b(?:tang|giam)\b','DIRECTION',left)==re.sub(r'\b(?:tang|giam)\b','DIRECTION',right):return True
    return False


def project_explicit_sections(parts, covered):
    """Project self-contained headings, retaining the whole section and its conditions."""
    from .answer_contracts import LABELS
    labels = {**LABELS, 'adverse': re.compile(
        r'^\s*(?:[-•]\s*)?(?:tác dụng phụ|phản ứng phụ|tác dụng không mong muốn)\s*:', re.I)}
    groups = []
    for part in parts:
        heading = next((facet for facet, label in labels.items() if label.match(part['text'])), None)
        if heading:
            groups.append((heading, [part]))
        elif groups:
            groups[-1][1].append(part)
        else:
            # An unlabelled introduction may set the subject or conditions.
            return None
    selected = {facet for facet, _ in groups if facet in covered}
    if len(groups) < 2 or selected != set(covered) or all(facet in selected for facet, _ in groups):
        return None
    dependent = r'\b(?:nhu tren|noi tren|o tren|o duoi|dieu nay|loai nay|chat nay|san pham nay|tuy nhien|vi vay|do do)\b'
    conditions = r'\b(?:neu|tru khi|ngoai tru|chi khi|khong|tranh|than trong|truoc khi|sau khi)\b'
    for facet, passages in groups:
        text = normalize(' '.join(part['text'] for part in passages))
        if facet in selected:
            if re.search(dependent, text) or not any(
                re.search(FACETS[facet][1], normalize(part['text'][labels[facet].match(part['text']).end():]
                          if index == 0 else part['text']))
                for index, part in enumerate(passages)
            ):
                return None
        elif facet == 'precautions' or re.search(conditions, text):
            return None
    return [part for facet, passages in groups if facet in selected for part in passages]


def select_claims(row,covered,state):
    parts=chunks(row)
    complete_parts=parts
    from .answer_contracts import frame
    from .relevance import application_regions
    query=state.get('effective_query',state.get('question',''))
    sites=application_regions(query)
    if len(sites)==1 and frame(query)['intent']=='decision':
        # An answer may contain independent statements for several body sites.
        # Do not turn those unrelated statements into benefits of this site.
        relevant=[p for p in parts if not application_regions(p['text']) or sites & application_regions(p['text'])]
        if any(application_regions(p['text']) & sites for p in relevant):parts=relevant
    if not covered or set(covered)&{'count','classification'}:return parts
    if not state.get('exact_match_ids') and parts is complete_parts:
        projected = project_explicit_sections(parts, covered)
        if projected is not None:
            return projected
    # Never detach a warning or qualification from its antecedent and conditions.
    if any(CONTEXT_CLAUSE.search(normalize(p['text'])) for p in parts):
        return parts
    selected=[]
    for i,part in enumerate(parts):
        text=normalize(part['text'])
        supported=any(re.search(FACETS[f][1],text) for f in covered)
        caveat=bool(re.search(r'\b(?:khong|tranh|than trong|luu y|tuy nhien|ngoai tru|chi khi|neu)\b',text))
        if supported or caveat:
            # Keep immediately preceding discourse context rather than orphaning a pronoun.
            if i and re.match(r'^(?:ngoai ra|do do|vi vay|theo do|no|dieu nay|tuy nhien)\b',text):
                if parts[i-1] not in selected:selected.append(parts[i-1])
            selected.append(part)
    return selected or parts


def render(selected,requested,missing,allowed,state):
    claims=[];sources=[];groups=[];seen={}
    for candidate,covered in selected:
        row=candidate['row']
        canonical=allowed.get(row['id'])
        if canonical!=row:raise AssertionError('Answer source is not an immutable training record')
        sources.append(dict(id=row['id'],question=row['question'],answer=row['answer']))
        texts=[]
        for part in select_claims(row,covered,state):
            require(row['answer'][part['start']:part['end']] == part['text'], 'Integrity check failed in skincare/grounded.py')
            # Equal wording can belong to different skin types or steps.
            # Preserve each source occurrence rather than erasing its scope.
            key=(row['id'],part['start'],part['end'])
            ref=dict(source_id=row['id'],start=part['start'],end=part['end'])
            if key in seen:
                claims[seen[key]]['sources'].append(ref);continue
            seen[key]=len(claims)
            claims.append(dict(text=part['text'],sources=[ref],facets=covered))
            texts.append(part['text'])
        if texts:
            title=' / '.join(FACET_LABELS[f] for f in covered)
            body='\n'.join(texts)
            if catalogue_focus(normalize(row['question'])) and re.search(r'^\s*\d+[.)]\s+',body,re.M):
                body=CATALOGUE_INTRO+'\n'+body
            direct=len(selected)==1 and set(covered)<={'definition','classification','count'}
            groups.append(('Về '+title+':\n' if title and not direct else '')+body)
    if missing:
        groups.append('Phần còn thiếu căn cứ: '+', '.join(FACET_LABELS[f] for f in missing)+'. Mình chưa đủ thông tin trong dữ liệu để trả lời phần này.')
    return dict(answer='\n\n'.join(groups),claims=claims,source_answers=sources,source_ids=[s['id'] for s in sources],answer_mode=VERSION,
                requested_facets=requested,supported_facets=[f for f in requested if f not in missing],missing_facets=missing)


def intent_priority(eligible, requested, margin):
    """Prefer full intent coverage over a near tie with compatible partial evidence."""
    requested = set(requested)
    if not requested:
        return eligible
    complete = [(c, set(facets)) for c, facets in eligible if requested <= set(facets)]
    return [(c, facets) for c, facets in eligible if not any(
        set(facets) < coverage
        and abs(full['score'] - c['score']) < margin
        and not conflicts(full['row'], c['row'])
        for full, coverage in complete
    )]


SUITABILITY_REQUEST = re.compile(
    r'\b(?:phu hop|thich hop)\b|\b(?:nen chon|chon loai nao)\b'
)
SUITABILITY_ANSWER = re.compile(
    r'\b(?:phu hop|thich hop|co the chon|nen chon|khong nen dung|nen tranh)\b'
)
COMPARISON_REQUEST = re.compile(r'\b(?:khac nhau|so voi|so sanh|phan biet|giong nhau)\b')
MASK_FORM = re.compile(r'\bmat na (ngu|gel|giay|dat set|lot|rua)\b')


def fallback_supports_request(query, row, intent):
    """Require positive evidence for intents that facet detection can miss."""
    from .answer_contracts import decision_conclusion, frame, make_plan
    from .relevance import product_categories

    normalized_query = normalize(query)
    source_question = normalize(row['question'])
    if normalized_query == source_question or COMPARISON_REQUEST.search(normalized_query):
        return True
    asked_products = product_categories(normalized_query)
    if asked_products and not asked_products <= product_categories(source_question):
        if intent != 'decision':
            return False
        # A source about an action can enumerate products in the antecedent of
        # a directive. Require both in one span, while rendering the original
        # context (including qualifications in adjacent spans).
        modifiers = re.findall(r'\b(?:co mau|khong mau)\b', normalized_query)
        return any(
            asked_products <= product_categories(text)
            and all(re.search(r'\b' + re.escape(modifier) + r'\b', text) for modifier in modifiers)
            and decision_conclusion({**row, 'answer': part['text']}, query)
            for part in chunks(row)
            if (text := normalize(part['text']))
        )
    if SUITABILITY_REQUEST.search(normalized_query):
        asked_forms = set(MASK_FORM.findall(normalized_query))
        if asked_forms and not asked_forms <= set(MASK_FORM.findall(source_question)):
            return False
        return bool(SUITABILITY_REQUEST.search(source_question)
                    and SUITABILITY_ANSWER.search(normalize(row['answer'])))
    if intent in {'lookup', 'decision'}:
        return True
    return frame(row['question'])['intent'] == intent or bool(make_plan(row, query))


def respond(state,model):
    p=model['params'];requested=requested_facets(state['normalized']);allowed={r['id']:r for r in model['rows']}
    ranked=state.get('ranked',[])
    base=dict(answer=responses.NO_MATCH,source_id=None,score=0.,accepted=False,status='refused',reason='no_match',
              requested_facets=requested,missing_facets=requested,supported_facets=[],claims=[],source_ids=[],source_answers=[],answer_mode=VERSION)
    subject=query_subject(state['normalized'])
    if ((set(requested)=={'classification','count'} and subject) or catalogue_focus(state['normalized'])) and state['scope_info']['scope']=='skincare':base['answer']=responses.insufficient(state['question'])
    if not ranked:return {**base,'reason':'no_candidates'}
    top=ranked[0];base.update(score=top['score'],candidate_id=top['row']['id'],relevance_reason=top['relevance_reason'],margin=state['margin'])
    if state.get('exact_match_ids'):
        decision=state.get('duplicate_resolution')
        if decision and not decision['selected_id']:
            shared_rows=[allowed[sid] for sid in decision['candidate_ids']]
            shared=common_duplicate_answer(shared_rows,state['effective_query']) if not decision['condition_skins'] and decision['selection']=='needs_condition' else None
            if shared:return {**base,**shared}
            unsupported=decision['selection']=='unsupported_condition'
            return {**base,'answer':decision['question'],'status':'refused' if unsupported else 'clarification',
                'reason':'duplicate_condition_unsupported' if unsupported else 'duplicate_condition_needed',
                'duplicate_candidate_ids':decision['candidate_ids'],'duplicate_conditions':decision['condition_skins']}
        matches=[allowed[sid] for sid in state['exact_match_ids']]
        # Equal questions do not establish equal answers or conditions.
        # Accept a duplicate shortcut only for literally equivalent answers.
        if len({answer_key(r['answer']) for r in matches})>1:
            return {**base,'answer':'Mình tìm thấy các câu hỏi trùng nhau nhưng phần trả lời và điều kiện áp dụng khác nhau. Hiện chưa đủ căn cứ để chọn một đáp án nhất quán cho câu hỏi này.',
                    'reason':'duplicate_answer_conflict','duplicate_candidate_ids':[r['id'] for r in matches]}
        # The immutable QA pair itself establishes the intended answer. Generic
        # regex facets and near-match thresholds must not veto that identity.
        # Keep all source sentences so rendering cannot accidentally omit a fact.
        sid=state['exact_match_ids'][0]
        source=next((candidate for candidate in ranked if candidate['row']['id']==sid),None)
        if source is None or source['row']!=allowed.get(sid):raise AssertionError('Exact source not in loaded training rows')
        from .relevance import region_reason
        if region_reason(state['effective_query'],source['row']):
            return {**base,'reason':'application_region_mismatch'}
        from . import answer_contracts
        contract=answer_contracts.respond(state,model,model.get('answer_contracts',{}))
        if contract:return {**base,**contract}
        if not answer_contracts.primary_supported(source['row'],state['effective_query']):
            return {**base,'reason':'source_primary_intent_unproven'}
        from . import supplemental
        expansion=supplemental.select(state,model)
        if expansion and expansion['source_id'] in state['exact_match_ids']:
            return {**base,**expansion,'exact_match_ids':state['exact_match_ids']}
        rendered=render([(source,[])],[],[],allowed,state)
        return {**base,**rendered,'source_id':sid,'score':source['score'],'accepted':True,'status':'answered','reason':'conditioned_duplicate' if state.get('question_match_kind')=='conditioned_duplicate' else 'equivalent_training_question' if state.get('question_match_kind')=='equivalent' else 'exact_training_question',
                'exact_match_ids':state['exact_match_ids'],'requested_facets':requested,'supported_facets':requested,'missing_facets':[],
                'components':{k:source[k] for k in ('cosine','keyword','graph')}}
    from . import supplemental,answer_contracts
    from .compound_care import review
    pending=review(state,model['rows'])
    if pending:return {**base,**pending}
    contract=answer_contracts.respond(state,model,model.get('answer_contracts',{}))
    if contract:return {**base,**contract}
    expansion=supplemental.select(state,model)
    if expansion:return {**base,**expansion}
    precaution=precautions.select(state,model)
    if precaution:return {**base,**precaution,'answer_mode':VERSION}
    if precautions.requirements(state['normalized']):
        return {**base,'reason':'precaution_evidence_missing'}
    if set(requested)=={'classification','count'} and subject and not re.search(r'\b(?:khong|ngoai tru|chi|it hon|nhieu hon)\b',state['normalized']):
        inventories=[]
        for candidate in ranked[:8]:
            row=candidate['row']
            if candidate['score']<p['threshold'] or candidate['cosine']<p['min_cosine']:continue
            if evidence_reason(state,row,check_facets=False) or unsupported_terms(state['question'],model,row):continue
            headings=classification.groups(row,subject)
            if headings:inventories.append((candidate,headings))
        if inventories and len({tuple(normalize(h['text']) for h in hs) for _,hs in inventories})==1:
            chosen,headings=inventories[0];row=chosen['row']
            return {**base,**classification.result(row,subject,headings),'source_id':row['id'],'score':chosen['score'],
                    'accepted':True,'status':'answered','reason':'explicit_source_groups','supported_facets':requested,'missing_facets':[],
                    'components':{k:chosen[k] for k in ('cosine','keyword','graph')}}
    # Evaluate every candidate with all hard gates before comparing scores.
    # A blocked first candidate cannot veto a separately proven source.
    eligible=[]
    intent = answer_contracts.frame(state['effective_query'])['intent']
    decision = intent == 'decision'
    joint_subject = answer_contracts.definition_benefit_request(state['effective_query'])
    for candidate in ranked[:8]:
        row=candidate['row']
        if candidate['score']<p['threshold'] or candidate['cosine']<p['min_cosine']:continue
        relevance = candidate.get('relevance_reason')
        if relevance and not (joint_subject and relevance=='intent_evidence_missing'):continue
        if evidence_reason(state,row,check_facets=False) or unsupported_terms(state['question'],model,row):continue
        if not answer_contracts.primary_supported(row,state['effective_query']):continue
        if decision and not answer_contracts.decision_conclusion(row,state['effective_query']):continue
        if state['scope_info']['scope']!='skincare' and state['normalized']!=normalize(row['question']):continue
        _,missing=facet_coverage(state,row);covered=[f for f in requested if f not in missing]
        if joint_subject and missing:
            if query_subject(normalize(row['question']))!=joint_subject:continue
            if 'definition' in covered and not answer_contracts.definition_supported(row,joint_subject):continue
            if 'benefits' in covered:
                predicate=r'^'+re.escape(joint_subject)+r' (?:giup|co tac dung|cai thien|ho tro)\b'
                if not any(re.match(predicate,normalize(part['text'])) for part in chunks(row)):continue
        if requested and not covered:continue
        if not requested and not fallback_supports_request(state['effective_query'], row, intent):continue
        eligible.append((candidate,covered))
    eligible = intent_priority(eligible, requested, p['min_margin'])
    if not eligible:
        if state['scope_info']['scope']=='unknown':
            base.update(answer=responses.CLARIFY,status='clarification',reason='unclear_scope')
        elif top['relevance_reason'] and top['relevance_reason'] not in ('question_subject_mismatch','unknown_named_subject'):
            base['reason']=top['relevance_reason']
        if (decision and state['scope_info']['scope'] == 'skincare'
                and answer_contracts.combination_request(state['effective_query'])):
            base.update(
                answer="Mình chưa có đủ căn cứ để kết luận các sản phẩm có dùng chung được không. "
                       "Bạn cho biết tên đầy đủ của từng sản phẩm và định dùng cùng lượt hay khác thời điểm nhé.",
                status='clarification', reason='combination_decision_evidence_missing')
        return base
    selected=[];covered_all=set();ambiguity=False
    for candidate,covered in eligible:
        contribution=set(covered)-covered_all
        if selected and (not requested or not contribution):continue
        # Compare only competing sources for the same intent, not unrelated benefits.
        competitors=[c for c,facets in eligible if c is not candidate and c['row']['answer']!=candidate['row']['answer'] and (not requested or set(covered)&set(facets))]
        if competitors and candidate['score']-max(c['score'] for c in competitors)<p['min_margin']:
            ambiguity=True;continue
        if any(conflicts(candidate['row'],prior['row']) for prior,_ in selected):continue
        selected.append((candidate,covered));covered_all.update(covered)
        if not requested or set(requested)<=covered_all or len(selected)>=3:break
    if not selected:
        # Competing retrieval candidates are uncertainty in our evidence, not
        # proof that the user omitted their subject. Clarification for a missing
        # subject remains in the scope/product/social branches above.
        return {**base,'reason':'ambiguous_evidence' if ambiguity else 'no_match'}
    missing=[f for f in requested if f not in covered_all]
    rendered=render(selected,requested,missing,allowed,state)
    query_skins={term for kind,term in state.get('entities',[]) if kind=='skin'}
    narrower=[c['row'] for c,_ in selected if {term for kind,term in entities(c['row']['question']) if kind=='skin'}-query_skins]
    # Do not silently generalize a training answer scoped to a particular skin
    # type. This discloses the source limitation without inventing missing facts.
    if narrower:
        rendered['answer']+='\n\n'+'\n'.join(source_scope_note(row) for row in narrower)
    first=selected[0][0]
    return {**base,**rendered,'source_id':first['row']['id'],'score':first['score'],
            'components':{k:first[k] for k in ('cosine','keyword','graph')},
            'accepted':not missing and not narrower,'status':'clarification' if missing or narrower else 'answered',
            'reason':'partial_source_scope' if narrower else 'partial_evidence' if missing else 'composed' if len(selected)>1 else 'matched'}


def verify_claims(result,train):
    if 'storage_identity_render' in result:
        from .context import verify_storage_identity_render
        return verify_storage_identity_render(result, train, verify_claims)
    if result.get('local_presentation'):
        from .local_ollama import verify
        return verify(result, train, verify_claims)
    if result.get('reference_update'):
        from .reference_updates import verify
        return verify(result)
    if result.get('care_plan'):
        from .compound_care import verify_care
        return verify_care(result,train)
    if result.get('direct_presentation'):
        from . import direct_presentation
        return direct_presentation.verify(result,train,verify_claims)
    if result.get('contract_plan'):
        from . import answer_contracts
        return answer_contracts.verify(result,train)
    if result.get('supplement_plan'):
        from . import supplemental
        return supplemental.verify(result,train)
    from . import causal_evidence
    if result.get('presentation'):
        from .presentation import verify
        return verify(result,train,verify_claims)
    allowed={r['id']:r['answer'] for r in train}
    canonical={r['id']:r for r in train}
    if result.get('verbatim_training'):
        source=canonical.get(result.get('source_id'))
        if (not source or result.get('reason')!='exact_training_question'
                or result.get('source_ids')!=[source['id']]
                or result.get('answer')!=source['answer']):
            return False
    proof=result.get('selection_proof') or {}
    if proof.get('method')=='identical_negative_prefix':
        rows=[canonical[sid] for sid in proof['source_ids'] if sid in canonical]
        expected=common_duplicate_answer(rows,proof['question'])
        if not expected or any(result.get(k)!=expected[k] for k in ('answer','source_id','source_ids','claims','selection_proof')):return False
    for source in result.get('source_answers',[]):
        row=canonical.get(source['id'])
        if row is None or source['question']!=row['question'] or source['answer']!=row['answer']:return False
    for claim in result.get('claims',[]):
        if claim['text'] not in result['answer']:return False
        if claim.get('kind')=='explicit_source_groups':
            if not classification.verify(claim,canonical):return False
            continue
        for ref in claim['sources']:
            if ref['source_id'] not in allowed:return False
            if not (isinstance(ref['start'],int) and isinstance(ref['end'],int) and 0<=ref['start']<ref['end']<=len(allowed[ref['source_id']])):return False
            if allowed[ref['source_id']][ref['start']:ref['end']]!=claim['text']:return False
    if result.get('claims') and not result.get('verbatim_training'):
        labels='|'.join(re.escape(s) for s in FACET_LABELS.values())
        header=re.compile(r'Về (?:'+labels+r')(?: / (?:'+labels+r'))*:')
        partial='Phần còn thiếu căn cứ: '+', '.join(FACET_LABELS.get(f,f) for f in result.get('missing_facets',[]))+'. Mình chưa đủ thông tin trong dữ liệu để trả lời phần này.'
        known={c['text'] for c in result['claims']}
        source_notes={source_scope_note(canonical[sid]) for sid in result.get('source_ids',[]) if sid in canonical}
        if any(line not in known and line not in (CATALOGUE_INTRO,precautions.INTRO,precautions.LIMIT,causal_evidence.INTRO,causal_evidence.LIMIT) and not header.fullmatch(line) and line!=partial and line not in source_notes for line in result['answer'].splitlines() if line.strip()):return False
    return all(sid in allowed for sid in result.get('source_ids',[]))
