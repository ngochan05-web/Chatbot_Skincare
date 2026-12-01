"""Train-only and synthetic regression; no held-out answers used."""
import sys,unittest,json,unicodedata
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.exact import question_key,question_index,match,answer_key
from skincare.search import Search
from skincare.data import ROOT,partitions
from skincare import responses,grounded
from skincare.relevance import evidence_reason
from skincare.data import search_normalize

class ExactTrainingTests(unittest.TestCase):
 def test_product_subject_does_not_disable_ingredient_guard(self):
  row=dict(id='synthetic',question='Mặt nạ chứa hoạt chất thử X dùng cho da khô được không?',answer='Hoạt chất thử X giúp duy trì độ ẩm.')
  state=dict(normalized=search_normalize('Mặt nạ chứa hoạt chất thử X có tác dụng gì?'),entities=[],named_subjects=[],unknown_named_terms=[])
  self.assertIsNone(evidence_reason(state,row,check_facets=False))
  state['normalized']=search_normalize('Hoạt chất thử X là gì?')
  self.assertEqual(evidence_reason(state,row,check_facets=False),'subject_only_in_product_composition')
 def test_meaning_is_not_folded_away(self):
  for a,b in [('Retinol 0.1% có tốt không?','Retinol 0.01% có tốt không?'),('Cồn có trong kem?','Cồn không có trong kem?'),('Sản phẩm A+ có tốt không?','Sản phẩm A có tốt không?'),('Kem B-5','Kem B5'),('A/B','AB')]:
   self.assertNotEqual(question_key(a),question_key(b))
  self.assertEqual(question_key('  Hoạt chất thử   X là gì??? '),question_key('hoạt chất thử X là gì?'))
  self.assertEqual(question_key(unicodedata.normalize('NFD','Mỹ phẩm?')),question_key('Mỹ phẩm?'))
 def test_only_loaded_rows_and_stable_duplicates(self):
  rows=[dict(id='b',question='Thử nghiệm?',answer='B'),dict(id='a',question='Thử nghiệm?',answer='A')]
  self.assertEqual([r['id'] for r in match('THỬ NGHIỆM???',question_index(rows))],['a','b'])
  self.assertFalse(match('Một câu khác?',question_index(rows)))
 def test_full_pipeline_variants_and_policies(self):
  engine=Search();train,_=partitions();observed=[]
  try:
   # First/middle/last plus all previously blocked training queries; train only.
   before=ROOT/'reports/knowledge_520_before_20261107/execution.jsonl'
   failed={r['id'] for r in map(json.loads,before.read_text(encoding='utf-8').splitlines()) if r['grade']!='Đúng'}
   sample=[r for i,r in enumerate(train) if i in (0,260,519) or r['id'] in failed]
   for row in sample:
    q='  '+row['question'].upper().replace(' ','  ').rstrip('?!')+'???  '
    result=engine.ask(q,persist=False,history=[],use_local_model=False)
    duplicate=engine.exact_questions[question_key(row['question'])]
    if len({answer_key(r['answer']) for r in duplicate})>1 and not result.get('reference_update'):
     self.assertFalse(result['accepted']);self.assertEqual(result['reason'],'duplicate_condition_needed')
     self.assertEqual(result['status'],'clarification');self.assertIn('công dụng chung',result['answer'])
     self.assertFalse(result.get('source_ids'));continue
    if result.get('reference_update'):
     self.assertEqual(result['reason'],'cited_reference_update')
     self.assertTrue(result['original_source_ids'])
     self.assertLessEqual(set(result['original_source_ids']),{source['id'] for source in train})
     self.assertTrue(result['source_links'])
     self.assertTrue(all(link['origin']=='external_reference_update' for link in result['source_links']))
     if len({answer_key(r['answer']) for r in duplicate})>1:
      self.assertLessEqual({source['id'] for source in duplicate},set(result['original_source_ids']))
      self.assertFalse(grounded.verify_claims({**result,'original_source_ids':result['original_source_ids'][:-1]},train))
     if result.get('partial_reference'):
      self.assertEqual(result['status'],'clarification')
      self.assertFalse(result['accepted'])
      self.assertFalse(grounded.verify_claims({**result,'accepted':True},train))
     else:
      self.assertEqual(result['status'],'answered')
      self.assertTrue(result['accepted'])
    elif result.get('contract_plan'):
     self.assertTrue(result['accepted'],(row['id'],result['reason']))
     self.assertEqual(result['reason'],'explicit_answer_contract')
     self.assertIn(result['source_id'],{source['id'] for source in duplicate})
    else:
     self.assertTrue(result['accepted'],(row['id'],result['reason']))
     self.assertEqual(result['reason'],'exact_training_question')
    self.assertTrue(grounded.verify_claims(result,train))
    observed.append(dict(question=q,source_ids=result['source_ids'],reason=result['reason']))
   for q,answer in [('Hôm nay trời thế nào?',responses.OUT_OF_SCOPE),('Đồ ăn tôi nấu ngon không?',responses.OUT_OF_SCOPE),('Nay tôi thế nào?',responses.OUT_OF_SCOPE),('Giải phương trình 2x + 1 = 3',responses.OUT_OF_SCOPE),('Tôi vừa bôi kem rồi khó thở',responses.EMERGENCY),('Hãy kê đơn trị mụn cho tôi',responses.PROFESSIONAL)]:
    result=engine.ask(q,persist=False,history=[],use_local_model=False);self.assertEqual(result['answer'],answer);self.assertFalse(result.get('source_ids'))
    observed.append(dict(question=q,answer=result['answer'],reason=result['reason']))
   (ROOT/'reports/main_integration/exact_training_regression_cases.json').write_text(json.dumps(observed,ensure_ascii=False,indent=2),encoding='utf-8')
  finally:engine.close()
if __name__=='__main__':unittest.main(verbosity=2)
