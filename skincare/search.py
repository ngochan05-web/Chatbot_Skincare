from .integrity import require
import json
import re
import pickle
import time
from collections import Counter
from langchain_core.runnables import RunnableLambda
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .data import ROOT, partitions, digest, SOURCE, FILES, search_normalize as normalize
from .rules import entities, intent
from . import db
from .scope import classify
from . import responses
from . import social,grounded,exact,precautions,question_forms,causal_evidence,lexical_constraints,supplemental,answer_contracts
from .relevance import derive_names,named_subjects,evidence_reason,application_regions
from .context import product_index,product_matches,resolve
from . import excel_language,reference_updates

MODEL = ROOT / 'artifacts/search.pkl'
FALLBACK = responses.CLARIFY

def policy_hashes():
    package = ROOT / "skincare"
    # Keep mandatory paths even when missing, so freezing still fails closed.
    required = (
        'scope.py', 'responses.py', 'rules.py', 'relevance.py',
        'context.py', 'social.py', 'grounded.py', 'classification.py',
        'precautions.py', 'exact.py', 'presentation.py', 'discourse_lists.py',
        'duplicate_conditions.py', 'presentation_v6.py', 'discourse_v6.py', 'discourse.py',
        'presentation_v5.py', 'presentation_v4.py', 'excel_language.py', 'presentation_v3.py',
        'presentation_v2.py', 'presentation_legacy.py', 'question_forms.py', 'causal_evidence.py',
        'lexical_constraints.py', 'search.py',
    )
    modules = set(package.glob("*.py")) | {package / name for name in required}
    return {
        **{path.name: digest(path) for path in sorted(modules)},
        "DATA_CLEAN.xlsx": digest(excel_language.PATH),
        "dataset/reference_updates.json": digest(reference_updates.PATH),
    }

# Immutable import-time fingerprint. Reading files after an edit cannot prove
# that an already imported Python module is executing those new bytes.
LOADED_POLICY_HASHES=policy_hashes()

def engine_revision():
    from .admin_service import runtime_config
    active=runtime_config()
    frozen=json.loads((ROOT/'artifacts/frozen_config.json').read_text(encoding='utf-8'))
    return (digest(MODEL),tuple(sorted(policy_hashes().items())),active['version'] if active else frozen.get('runtime_version','frozen'))
# Fixed a priori, never tuned against held-out records.
PARAMS = dict(tfidf_weight=.75, keyword_weight=.15, graph_weight=.10, threshold=.32, min_cosine=.20, min_margin=.04)

def fit_model(train):
    docs = [normalize(r['question']) for r in train]
    vectorizer = TfidfVectorizer(analyzer='char_wb', ngram_range=(2,5), sublinear_tf=True)
    matrix=vectorizer.fit_transform(docs)
    counts=Counter(t for doc in docs for t in set(doc.split()) if len(t)>1)
    vocab=sorted(t for t,n in counts.items() if 2<=n<=len(train)*.8)
    keyword_set=set(vocab)
    model=dict(rows=train,product_mentions=product_index(train),vectorizer=vectorizer,matrix=matrix,keywords=vocab,token_sets=[set(doc.split()) & keyword_set for doc in docs],evidence_tokens={token for r in train for token in normalize(r['question']+' '+r['answer']).split()},named_phrases=derive_names(train),source_sha256=digest(SOURCE),params=dict(PARAMS))
    return model

def build():
    train,_=partitions()
    model=fit_model(train)
    history=ROOT/'artifacts/versions'
    history.mkdir(parents=True,exist_ok=True)
    if MODEL.exists():
        previous=history/('search_'+digest(MODEL)+'.pkl')
        if not previous.exists():previous.write_bytes(MODEL.read_bytes())
    active=ROOT/'artifacts/frozen_config.json'
    if active.exists():
        previous=history/('frozen_'+digest(active)+'.json')
        if not previous.exists():previous.write_bytes(active.read_bytes())
    MODEL.write_bytes(pickle.dumps(model))
    frozen=dict(params=PARAMS,runtime_version='frozen',data_hashes={f:digest(ROOT/f) for f in FILES},source_sha256=digest(SOURCE),manifest_sha256=digest(ROOT/'artifacts/split.json'),model_sha256=digest(MODEL),policy_hashes=policy_hashes(),normalization='NFC lowercase punctuation spaces then accent folding',status='provisional, no human relevance labels; not claimed optimal')
    text=json.dumps(frozen,indent=2)
    identity=__import__('hashlib').sha256(text.encode()).hexdigest()
    (history/('frozen_'+identity+'.json')).write_text(text,encoding='utf-8')
    active.write_text(text,encoding='utf-8')
    return model

class Search:
    def __init__(self,rows=None,equivalent_forms=True):
        if policy_hashes()!=LOADED_POLICY_HASHES:
            raise RuntimeError('Mã chatbot đã thay đổi. Cần khởi động lại server để nạp đúng phiên bản; không tiếp tục với mã cũ trong bộ nhớ.')
        from .integrity import validate_release
        frozen=validate_release(LOADED_POLICY_HASHES)
        train,_=partitions()
        # Only load this locally generated artifact, never an untrusted pickle.
        if rows is not None:
            canonical={r['id']:r for r in train}
            require(rows and len({r['id'] for r in rows}) == len(rows) and all((canonical.get(r['id']) == r for r in rows)), 'Integrity check failed in skincare/search.py')
        self.model=fit_model(rows) if rows is not None else pickle.loads(MODEL.read_bytes())
        require(self.model['source_sha256'] == digest(SOURCE), 'Integrity check failed in skincare/search.py')
        require(self.model['rows'] == (rows if rows is not None else train), 'Chỉ mục không khớp tập đang nạp')
        require('named_phrases' in self.model, 'Chỉ mục cũ; hãy chạy build lại')
        self.model['product_mentions']=product_index(self.model['rows'])
        self.exact_questions=exact.question_index(self.model['rows'])
        self.equivalent_questions=question_forms.index(self.model['rows']) if equivalent_forms else {}
        self.supplement_questions=supplemental.index(self.model['rows'])
        self.contract_resource=answer_contracts.fit(self.model['rows'])
        self.model['answer_contracts']=self.contract_resource
        self.content_constraints=lexical_constraints.fit(self.model['rows'])
        self.excel_language=excel_language.load(self.model['rows'])
        from .source_links import load as load_source_links
        self.source_links=load_source_links(self.model['rows'],self.excel_language['rows'])
        self.excel_documents=[set(excel_language.analyze(r['question'],self.excel_language)['phrases']) for r in self.model['rows']]
        self.allowed_graph_ids=[r['id'] for r in self.model['rows']]
        self.reference_fitting_ids = frozenset(self.allowed_graph_ids) if rows is not None else None
        # Additional lexical retrieval targets the answers, using the existing
        # train-fitted vocabulary. No refit, held-out answer or model/API.
        self.passage_rows=[dict(row=row,part=part,doc=normalize(row['question']+' '+part['text'])) for row in self.model['rows'] for part in grounded.chunks(row)]
        self.passage_matrix=self.model['vectorizer'].transform([item['doc'] for item in self.passage_rows])
        from .admin_service import runtime_config,validate_params
        active=runtime_config() if rows is None else None
        if active:
            validate_params(active['params'])
            self.model['params']=active['params']
        frozen=json.loads((ROOT/'artifacts/frozen_config.json').read_text(encoding='utf-8'))
        if frozen.get('strict_release'):
            require(frozen['policy_hashes'] == LOADED_POLICY_HASHES, 'Mã đang nạp khác hash phiên bản đã đóng băng; cần chốt phiên bản mới trước khi phục vụ.')
            require(frozen['model_sha256'] == digest(MODEL), 'Chỉ mục khác bản đã đóng băng')
            require(frozen['manifest_sha256'] == digest(ROOT / 'artifacts/split.json'), 'Manifest khác bản đã đóng băng')
        self.config_version=active['version'] if active else frozen.get('runtime_version','frozen')
        if rows is None:
            require(self.model['params']==frozen['params'],'Runtime parameters differ from freeze')
            require(self.config_version==frozen['runtime_version'],'Runtime version differs from freeze')
        self.revision=(digest(MODEL),tuple(sorted(policy_hashes().items())),self.config_version)
        self.driver=db.graph()
        self.database=db.required('NEO4J_DATABASE')
        from .graph_store import verify
        try: verify(self.driver)
        except Exception:
            self.driver.close()
            raise
        self.pipeline=RunnableLambda(self.prepare) | RunnableLambda(self.retrieve) | RunnableLambda(self.rank) | RunnableLambda(self.respond) | RunnableLambda(self.persist)

    def close(self): self.driver.close()

    def prepare(self,state):
        started=time.perf_counter()
        raw=state['question'];scope=classify(raw)
        exact_rows=exact.match(raw,self.exact_questions)
        match_kind='literal' if exact_rows else None
        if not exact_rows:
            exact_rows=question_forms.match(raw,self.equivalent_questions)
            if exact_rows:match_kind='equivalent'
        # A literal known question supplies its own subject. Do this before
        # context enrichment and topical fallback, retaining clinical safeguards.
        if exact_rows and scope['scope'] not in ('emergency','professional'):
            scope=dict(scope='skincare',evidence='exact_loaded_training_question')
        products=product_matches(raw,self.model['product_mentions'])
        from . import dialogue_flow
        history=state.get('history') or []
        continuation=dialogue_flow.resolve(raw,history,scope) or dialogue_flow.missing_input(raw,scope)
        resolution=continuation or resolve(raw,history,self.model,scope,products)
        from .context import mist_storage_request
        if not continuation and (storage := mist_storage_request(raw,history,scope)):
            resolution.update(storage)
        if exact_rows and scope['scope']=='skincare':
            resolution=dict(query=exact_rows[0]['question'] if match_kind=='equivalent' else raw,context_used=False,context_reason='equivalent_current_question' if match_kind=='equivalent' else 'exact_current_question',context_source_id=None,bare_product=False)
        # Conversational lead-ins carry no retrieval proposition. Resolve
        # elliptical context first, then remove only these harmless words so
        # they cannot dilute TF-IDF evidence for an explicit new subject.
        query=re.sub(r'^(?:vậy|thế thì)\s+','',resolution['query'],flags=re.I)
        resolution['query']=query
        n=normalize(query)
        if resolution.get('protected_scope'):scope=dict(scope=resolution['protected_scope'],evidence='protected_topic_reference')
        if resolution.get('context_clarification'):
            scope=dict(scope='skincare',evidence='known_prior_topic_needs_subject')
        if resolution['context_used'] and not exact_rows:
            exact_rows=exact.match(query,self.exact_questions)
            if not exact_rows:exact_rows=question_forms.match(query,self.equivalent_questions)
            if exact_rows:
                match_kind='contextual_equivalent'
                if not resolution.get('protected_scope'):scope=dict(scope='skincare',evidence='verified_context_question')
        contract_ids=answer_contracts.matches(query,self.contract_resource)
        state={**state,'contract_match_ids':contract_ids}
        if contract_ids and scope['scope'] not in ('emergency','professional','outside'):
            scope=dict(scope='skincare',evidence='explicit_answer_contract')
        projections=self.supplement_questions.get(supplemental.key(query),[])
        if projections and scope['scope'] not in ('emergency','professional','outside'):
            scope=dict(scope='skincare',evidence='loaded_training_question_projection')
        state={**state,'supplement_matches':projections}
        from . import duplicate_conditions
        duplicate=duplicate_conditions.resolve(raw,state.get('history') or [],self.model['rows']) if scope['scope'] not in ('outside','professional','emergency') else None
        if duplicate:
            scope=dict(scope='skincare',evidence='loaded_duplicate_condition')
            exact_rows=[r for r in self.model['rows'] if r['id'] in ([duplicate['selected_id']] if duplicate['selected_id'] else duplicate['candidate_ids'])]
            match_kind='conditioned_duplicate' if duplicate['selected_id'] else 'duplicate_needs_condition'
            if duplicate['context_used']:
                resolution.update(context_used=True,context_reason='duplicate_condition_followup')
            state={**state,'duplicate_resolution':duplicate}
        state={**state,'language_analysis':excel_language.analyze(query,self.excel_language)}
        state['language_analysis'].update(entities=entities(query),products=products)
        required_phrases,unknown_words=lexical_constraints.requirements(query,self.content_constraints)
        state={**state,'required_content_phrases':required_phrases,'unknown_content_words':unknown_words}
        names,unknown=named_subjects(query,self.model)
        names=sorted(set(names+products),key=len,reverse=True)
        state['language_analysis']['named_subjects']=names
        if products and scope['scope']=='unknown':scope=dict(scope='skincare',evidence='literal_product_mention_in_train')
        if resolution['context_used'] and not resolution.get('protected_scope'):scope=dict(scope='skincare',evidence=resolution['context_reason'])
        if names and scope['scope']=='unknown': scope=dict(scope='skincare',evidence='named_subject_in_train')
        # A fully matched reference update can establish the topic of a
        # paraphrase even when it has no term from the lexical scope list.
        if (scope['scope'] in ('unknown', 'skincare') and not resolution.get('scoped_reply')
                and not resolution.get('expected_reference')):
            choices = reference_updates.bounded_subject_options(query)
            if choices:
                resolution.update(scoped_reply=dialogue_flow.clarification_prompt(choices),
                                  context_reason='reference_subject_spelling_ambiguous',
                                  subject_confirmation=dict(original_query=query, choices=choices, selected=None))
        if ((scope['scope'] in ('unknown','outside') and resolution.get('scoped_reply'))
                or (scope['scope']=='unknown' and reference_updates.reference(query))):
            scope=dict(scope='skincare',evidence='matched_cited_reference')
        turn_intent='product_clarification' if resolution['bare_product'] else intent(raw) if n else 'empty'
        if turn_intent=='lookup' and scope['scope']=='skincare' and not exact_rows and not duplicate:
            from .context import missing_aspect
            if missing_aspect(query):turn_intent='aspect_clarification'
        social_intent=social.intent(raw)
        if social_intent and scope['scope'] not in ('emergency','professional','outside'):
            turn_intent='social'
        if resolution.get('context_clarification'):turn_intent='context_subject_clarification'
        # Unknown topic is not permission to ask a skincare-specific clarification.
        # Resolve only explicit references first; never inherit an unrelated turn.
        if scope['scope']=='unknown' and turn_intent=='lookup' and n:
            from .scope import needs_skin_subject
            literal=any(n==normalize(row['question']) for row in self.model['rows'])
            if literal:
                scope=dict(scope='skincare',evidence='literal_question_in_train')
            elif not needs_skin_subject(raw):
                scope=dict(scope='outside',evidence='no_skincare_subject_or_grounded_reference')
        return {**state,'started_at':started,'normalized':n,'effective_query':query,'context_resolution':resolution,'product_matches':products,'named_subjects':names,'unknown_named_terms':unknown,'entities':entities(query),'intent':turn_intent,'social_intent':social_intent,'scope_info':scope,'exact_match_ids':[row['id'] for row in exact_rows],'question_match_kind':match_kind}

    def retrieve(self,state):
        if state['intent']!='lookup' or state['scope_info']['scope'] in ('emergency','professional','outside'): return state
        m=self.model
        lookup_text=lexical_constraints.intent_terms(state['normalized'])
        state['cosines']=cosine_similarity(m['vectorizer'].transform([lookup_text]),m['matrix'])[0]
        keys=[kind+':'+term for kind,term in state['entities']]
        # Even empty lexical evidence executes the database query; failures propagate.
        with self.driver.session(database=self.database) as s:
            from .graph_store import PROJECT
            graph_rows=s.run('MATCH (q:ChatbotSkincare660QA {project:$project})-[:MENTIONS]->(e:ChatbotSkincare660Entity {project:$project}) WHERE q.id IN $allowed_ids AND e.key IN $keys RETURN q.id AS id, count(DISTINCT e) AS hits',keys=keys,project=PROJECT,allowed_ids=self.allowed_graph_ids).data()
        state['graph']={r['id']:r['hits']/max(1,len(keys)) for r in graph_rows}
        if precautions.requirements(state['normalized']) and not state.get('exact_match_ids'):
            cosines=cosine_similarity(m['vectorizer'].transform([state['normalized']]),self.passage_matrix)[0]
            groups={};tokens=set(state['normalized'].split()) & set(m['keywords']);p=m['params']
            for item,similarity in zip(self.passage_rows,cosines):
                row=item['row'];doc_tokens=set(item['doc'].split()) & set(m['keywords'])
                keyword=len(tokens & doc_tokens)/max(1,len(tokens | doc_tokens));relation=state['graph'].get(str(row['id']),0)
                score=p['tfidf_weight']*float(similarity)+p['keyword_weight']*keyword+p['graph_weight']*relation
                group=groups.setdefault(row['id'],dict(row=row,parts=[]))
                group['parts'].append({**item['part'],'cosine':float(similarity),'score':score})
            state['answer_passages']=list(groups.values())
        return state

    def rank(self,state):
        if state['intent']!='lookup' or state['scope_info']['scope'] in ('emergency','professional','outside'): return state
        m=self.model; p=m['params']
        tokens=set(lexical_constraints.intent_terms(state['normalized']).split()) & set(m['keywords'])
        ranked=[]
        for i,row in enumerate(m['rows']):
            doc_tokens=m['token_sets'][i]
            keyword=len(tokens & doc_tokens)/max(1,len(tokens | doc_tokens))
            cosine=float(state['cosines'][i]); relation=state['graph'].get(str(row['id']),0)
            score=p['tfidf_weight']*cosine+p['keyword_weight']*keyword+p['graph_weight']*relation
            phrases=set(state['language_analysis']['phrases'])
            phrase_overlap=len(phrases & self.excel_documents[i])/max(1,len(phrases))
            score+=.03*phrase_overlap
            reason=answer_contracts.reason(state['effective_query'],row,self.contract_resource) or evidence_reason(state,row) or excel_language.constraint_reason(state['effective_query'],row)
            if (reason == 'primary_intent_mismatch' and state.get('unknown_content_words')
                    and not state.get('exact_match_ids')):
                # An unresolved required term makes a generic intent diagnosis
                # unreliable. Preserve concrete subject, region and condition checks.
                reason = evidence_reason(state,row) or reason
            ranked.append(dict(row=row,score=score,cosine=cosine,keyword=keyword,graph=relation,phrase_overlap=phrase_overlap,relevance_reason=reason))
        ranked.sort(key=lambda r:r['score'],reverse=True)
        if state.get('exact_match_ids'):
            order={sid:i for i,sid in enumerate(state['exact_match_ids'])}
            # Keep measured scores untouched; exact identity is a separate,
            # explainable priority, not an artificially inflated similarity.
            ranked.sort(key=lambda r:(0,order[r['row']['id']]) if r['row']['id'] in order else (1,0))
        state['ranked']=ranked
        state['blocked_candidates']=sum(bool(r['relevance_reason']) for r in ranked)
        # Do not replace a blocked best match with a weaker, generic answer.
        # In particular an exact question with insufficient answer evidence
        # must be refused, not silently substituted by another QA.
        if not ranked:
            state['best']=None; state['margin']=0.; return state
        state['best']=ranked[0]
        alternatives=[r for r in ranked[1:] if not r['relevance_reason'] and r['row']['answer']!=ranked[0]['row']['answer']]
        state['margin']=ranked[0]['score']-alternatives[0]['score'] if alternatives else 1.
        return state

    def respond(self,state):
        result=dict(answer=FALLBACK,source_id=None,source_ids=[],source_answers=[],claims=[],score=0.,accepted=False,status='clarification',reason='unclear',scope=state['scope_info']['scope'])
        result.update(effective_query=state.get('effective_query',state['question']),context_used=state.get('context_resolution',{}).get('context_used',False),context_reason=state.get('context_resolution',{}).get('context_reason','current_turn_only'))
        result['product_evidence_ids']=sorted({sid for key in state.get('product_matches',[]) for sid in self.model['product_mentions'][key]['source_ids']})
        result['runtime_trace']=dict(
            input_frame=answer_contracts.frame(state['question']),
            question_match_kind=state.get('question_match_kind'),
            subject_regions=sorted(application_regions(state['question'])),
            excel_tokens=state.get('language_analysis',{}).get('tokens',[]),
            intents=state.get('language_analysis',{}).get('intents',[]),
            query_frame=answer_contracts.frame(state['effective_query']),
            context=state.get('context_resolution'),
            candidates=[dict(source_id=c['row']['id'],score=c['score'],cosine=c['cosine'],keyword=c['keyword'],graph=c['graph'],phrase_overlap=c['phrase_overlap'],gate=c['relevance_reason']) for c in state.get('ranked',[])[:8]])
        scope=state['scope_info']['scope']
        if scope in ('emergency','professional','outside'):
            result.update(answer={'emergency':responses.EMERGENCY,'professional':responses.PROFESSIONAL,'outside':responses.OUT_OF_SCOPE}[scope],status='refused',reason={'emergency':'emergency_signs','professional':'professional_required','outside':'out_of_scope'}[scope])
        elif state['context_resolution'].get('scoped_reply'):
            resolution=state['context_resolution']
            result.update(answer=resolution['scoped_reply'], status='clarification',
                          reason=resolution['context_reason'])
        elif expected_reference := state['context_resolution'].get('expected_reference'):
            reviewed = reference_updates.respond_single(state['effective_query'])
            if reviewed and reviewed.get('reference_update') == expected_reference:
                result.update(reviewed)
            else:
                result.update(answer=responses.insufficient(state['effective_query']), status='refused',
                              reason='scoped_continuation_evidence_missing')
        elif state['intent']=='social': result.update(answer=social.answer(state['social_intent'],state.get('user_id')),reason=state['social_intent'],status='answered')
        elif state['intent']=='greeting': result.update(answer=responses.GREETING,reason='greeting')
        elif state['intent']=='help': result.update(answer=responses.HELP,reason='help')
        elif state['intent']=='empty': result['reason']='empty'
        elif state['intent']=='product_clarification':result.update(answer=responses.PRODUCT_CLARIFY,reason='product_intent_missing')
        elif state['intent']=='aspect_clarification':result.update(answer=responses.ASPECT_CLARIFY,reason='question_aspect_missing')
        elif state['intent']=='context_subject_clarification':result.update(answer=state['context_resolution']['context_clarification'],reason='context_subject_ambiguous')
        elif (scope == 'skincare' and not result['context_used']
              and answer_contracts.ORDER_QUESTION.search(state['normalized'])
              and re.match(r'^(?:cai|loai|mon|san pham) (?:nay|do|kia)\b', state['normalized'])):
            result.update(answer="Bạn đang nói đến sản phẩm nào? Cho mình tên hoặc loại sản phẩm để xác định thứ tự với bước bạn vừa nêu.",
                          status='clarification', reason='order_subject_missing')
        else:
            revision=reference_updates.respond(state['effective_query']) if scope=='skincare' else None
            result.update(revision or grounded.respond(state,self.model))
            if result['status']=='refused':
                excerpt=causal_evidence.select(state,self.model)
                if excerpt:result.update(excerpt)
            if scope=='skincare' and result['status']=='refused' and result['answer']==responses.NO_MATCH:
                result['answer']=responses.insufficient(state.get('effective_query',state['question']))
        if (state.get('context_resolution',{}).get('context_reason')=='explicit_product_usage_followup'
                and result['status']=='clarification' and result['answer']==FALLBACK):
            subject=state['context_resolution']['context_subject']
            result.update(answer='Mình hiểu bạn đang hỏi về '+subject+'. '+responses.NO_MATCH,status='refused',reason='contextual_no_match')
        for field in ('subject_confirmation', 'reaction_anchor'):
            if field in state['context_resolution']:
                result[field]=state['context_resolution'][field]
        from .safety import gate
        result['selection_audit']=dict(pre_safety_source_ids=list(result.get('source_ids',[])),
            evidence_reason=result.get('reason'),route='reference_update' if result.get('reference_update') else 'explicit_answer_contract' if result.get('contract_plan') else 'compound_projection' if result.get('supplement_plan') else 'retrieval_or_exact')
        if result.get('reference_update'):
            result['selection_audit']['reference_origin_ids']=list(result.get('original_source_ids',[]))
            result['selection_audit']['ranked_first_id']=state['best']['row']['id'] if state.get('best') else None
        result=gate(result,self.model['rows'])
        result['selection_audit'].update(final_source_ids=list(result.get('source_ids',[])),final_reason=result.get('reason'))
        return {**state,'result':result}

    def persist(self,state):
        # All answer paths (including exact QA and causal excerpts) must pass
        # the application-site gate before any natural-language presentation.
        from .relevance import region_reason,condition_reason,fallback_scope_reason
        mismatch=next((reason for row in state['result'].get('source_answers',[]) if (reason:=answer_contracts.reason(state['effective_query'],row,self.contract_resource) or region_reason(state['effective_query'],row) or condition_reason(state['effective_query'],row))),None)
        if not mismatch and state['result'].get('reason') in ('matched','partial_source_scope','partial_evidence','composed'):
            request=state['effective_query'] if state['result'].get('context_used') else state['question']
            mismatch=next((reason for row in state['result'].get('source_answers',[])
                           if (reason:=fallback_scope_reason(request,row))),None)
        from .source_links import display_urls
        unsupported_citations = [
            sid for sid in state['result'].get('source_ids', [])
            if not display_urls([self.source_links[sid]])
        ]
        if unsupported_citations:
            state['result']['selection_audit']['excluded_citation_source_ids'] = unsupported_citations
            mismatch = mismatch or (
                'source_citation_topic_mismatch'
                if any(self.source_links[sid].get('issue') == 'topic_mismatch' for sid in unsupported_citations)
                else 'source_citation_missing'
            )
        if mismatch:
            for key in ('selection_proof','supplement_plan','source_edits','contract_plan','care_plan'):
                state['result'].pop(key,None)
            answer = ('Đã tìm thấy nội dung liên quan, nhưng chưa có đường dẫn xác minh cho nội dung này.'
                      if mismatch == 'source_citation_missing' else responses.insufficient(state['effective_query']))
            state['result'].update(answer=answer,source_id=None,source_ids=[],source_answers=[],claims=[],accepted=False,status='refused',reason=mismatch)
        from . import dialogue_flow
        if (state['result']['status']=='refused'
                and state['scope_info']['scope'] not in ('emergency','professional','outside')
                and (order_prompt := dialogue_flow.order_fallback(state['effective_query']))):
            state['result'].update(answer=order_prompt, status='clarification',
                                   reason='order_labels_needed', accepted=False)
        evidence_reasons = {'no_match', 'insufficient_evidence', 'source_citation_missing',
                            'source_citation_topic_mismatch', 'unsupported',
                            'cleansing_product_category_mismatch', 'query_content_constraint_missing'}
        if state['result']['status'] == 'refused' and state['result']['reason'] in evidence_reasons:
            clarification = reference_updates.evidence_clarification(state['effective_query'])
            if clarification:
                state['result'].update(answer=clarification, status='clarification',
                                       reason='evidence_clarification', accepted=False)
        state['result']['language_analysis']=state.get('language_analysis',{})
        state['result']['lexical_workbook_sha256']=self.excel_language['sha256']
        if not grounded.verify_claims(state['result'],self.model['rows']):raise AssertionError('Unverified answer claim')
        result = state['result']
        sources = result.get('source_answers', [])
        verbatim = (
            result.get('reason') == 'exact_training_question'
            and result.get('accepted') is True
            and len(sources) == 1
            and sources[0]['question'] == state['question']
            and sources[0]['answer'].split() == result['answer'].split()
        )
        if verbatim:
            result['answer'] = sources[0]['answer']
            result['verbatim_training'] = True
        from . import direct_presentation
        if not verbatim:
            state['result']=direct_presentation.apply(state['result'])
        if not grounded.verify_claims(state['result'],self.model['rows']):raise AssertionError('Unverified presentation')
        if not state['result'].get('reference_update'):
            state['result']['source_links']=[self.source_links[sid] for sid in state['result'].get('source_ids',[])]
        if state.get('use_local_model', True) and not verbatim:
            from .local_ollama import apply
            state['result'] = apply(state['result'])
            if not grounded.verify_claims(state['result'], self.model['rows']):
                raise AssertionError('Invalid local presentation')
        if policy_hashes()!=LOADED_POLICY_HASHES:
            raise RuntimeError('Mã chatbot đã thay đổi trong lúc xử lý. Cần khởi động lại server.')
        from .context import append_storage_identity
        if not verbatim:
            append_storage_identity(state)
        state['result']['policy_hashes']=dict(LOADED_POLICY_HASHES)
        state['result']['latency_ms']=(time.perf_counter()-state['started_at'])*1000
        state['result']['config_version']=self.config_version
        state['result']['output_revision']='answer-contracts-screening-v3'
        if state.get('persist',True):
            if state.get('user_id') is None: raise ValueError('Cần đăng nhập để lưu hội thoại')
            db.save(state['user_id'],state['question'],state['result'])
        return state['result']

    def ask(self,question,user_id=None,persist=True,history=None,*,use_local_model=True):
        from .integrity import validate_release
        require(policy_hashes()==LOADED_POLICY_HASHES,'Loaded policies differ from disk; restart required')
        validate_release(LOADED_POLICY_HASHES)
        from langsmith import tracing_context
        token = reference_updates.fitting_ids.set(self.reference_fitting_ids)
        try:
            with tracing_context(enabled=False):
                return self.pipeline.invoke(dict(question=question,user_id=user_id,persist=persist,history=list(history or [])[-4:],use_local_model=use_local_model))
        finally:
            reference_updates.fitting_ids.reset(token)

