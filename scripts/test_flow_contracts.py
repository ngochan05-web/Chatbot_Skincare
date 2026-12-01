import copy,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare import answer_contracts as ac,grounded
from skincare.relevance import application_regions
from skincare.search import Search,PARAMS
from skincare.data import ROOT,FILES,MANIFEST,digest

class ContractUnitTests(unittest.TestCase):
 def test_region_accents_do_not_create_body_sites(self):
  self.assertEqual(application_regions('Mỹ phẩm mặt mới, dùng mỗi tuần.'),set())
  self.assertEqual(application_regions('Tẩy tế bào chết cho da mặt mỗi tuần.'),{'face'})
  self.assertEqual(application_regions('Dưỡng môi.'),{'lips'})
  self.assertEqual(application_regions('Kem mắt cho vùng mắt.'),{'eyes'})
  self.assertEqual(application_regions('Chăm sóc vùng mặt.'),{'face'})
  self.assertEqual(application_regions('Có thể bôi cho cơ thể.'),{'body'})
  self.assertNotIn('lips',application_regions('Môi trường mới.')) # "môi trường" is a lexical homonym.
 def test_decision_action_and_stage_are_separate(self):
  row=dict(question='Da vừa nặn mụn xong có nên đắp mặt nạ không?',answer='Không nên đắp ngay.')
  self.assertEqual(ac.reason('Có nên nặn mụn không?',row),'main_action_mismatch')
  self.assertEqual(ac.reason('Có nên đắp mặt nạ không?',row),'action_stage_mismatch')
  self.assertIsNone(ac.reason('Sau khi nặn mụn xong có nên đắp mặt nạ không?',row))
 def test_recognition_is_not_automatically_a_definition(self):
  row=dict(id='fixture',question='Cách nhận biết đối tượng X?',answer='Cách nhận biết: Xuất hiện các chấm nhỏ.')
  self.assertIsNone(ac.make_plan(row,'Đối tượng X là gì?'))
  row['answer']='Khái niệm: Là một tình trạng có dấu hiệu X.\nCách nhận biết: Xuất hiện các chấm nhỏ.'
  self.assertIsNotNone(ac.make_plan(row,'Đối tượng X là gì?'))
 def test_preamble_definition_is_kept(self):
  row=dict(id='fixture',question='Phương pháp X là gì?',answer='Phương pháp X là một phương pháp gồm hai bước.\nQuy trình: Bước 1 rồi bước 2.')
  self.assertTrue(ac.primary_supported(row,'Phương pháp X là gì?'))
  self.assertIsNotNone(ac.make_plan(row,'Phương pháp X là gì?'))
 def test_benefits_do_not_answer_a_decision(self):
  row=dict(question='Có nên dùng dụng cụ X không?',answer='Dụng cụ X có công dụng làm sạch.')
  self.assertFalse(ac.primary_supported(row,row['question']))
 def test_definition_evidence_is_more_than_a_copula(self):
  for q,a in [('Cồn trong mỹ phẩm là gì?','Cồn là hoạt chất trong mỹ phẩm.'),
              ('Kỹ thuật X là gì?','Phương pháp X (tên gọi khác) là một phương pháp gồm hai bước.'),
              ('Chất X là gì?','Chất X cũng là một thành phần.'),
              ('X là gì?','X không phải là một bài tập. Trái lại, đây là một quy trình.')]:
   self.assertTrue(ac.primary_supported(dict(question=q,answer=a),q),(q,a))
  for a in ['Công dụng của X là làm sạch.','X không phải là một bài tập.']:
   self.assertFalse(ac.primary_supported(dict(question='X là gì?',answer=a),'X là gì?'))
 def test_primary_conclusion_is_not_confused_with_auxiliary_advice(self):
  q='Nước tẩy trang có thể dùng cho da khô không?'
  self.assertTrue(ac.primary_supported(dict(question=q,answer='Có, nhưng nên chọn loại dịu nhẹ.'),q))
  q='Có nên dùng toner chứa cồn không?'
  self.assertTrue(ac.primary_supported(dict(question=q,answer='Không nên vì cồn làm da khô.'),q))
  q='Có nên nặn mụn không?'
  self.assertFalse(ac.primary_supported(dict(question=q,answer='Ngay sau khi nặn mụn không nên đắp mặt nạ.'),q))
 def test_skin_conditions_are_not_swapped(self):
  self.assertEqual(ac.reason('Cách dùng sản phẩm cho da dầu?',dict(question='Cách dùng sản phẩm cho da khô?',answer='Dùng cho da khô.')),'skin_subject_mismatch')

class RealPipelineTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.engine=Search();cls.cases=[]
 @classmethod
 def tearDownClass(cls):cls.engine.close()
 def ask(self,q,history=None):
  r=self.engine.ask(q,persist=False,history=history or []);self.cases.append(dict(question=q,**r))
  self.assertTrue(grounded.verify_claims(r,self.engine.model['rows']))
  return dict(question=q,**r)
 def test_primary_answer_and_multi_intent_sections(self):
  r=self.ask('Mụn đầu đen là gì?');self.assertTrue(r['source_id'].endswith('000100'))
  self.assertTrue(r['answer'].startswith('Mụn đầu đen là mụn trứng cá không viêm có nhân hở.'))
  r=self.ask('Cách nhận biết mụn đầu đen?');self.assertTrue(r['answer'].startswith('Các chấm li ti'))
  r=self.ask('Nguyên nhân của mụn đầu đen là gì?');self.assertTrue(r['answer'].startswith('Do bã nhờn'))
  r=self.ask('Bị mụn đầu đen có nên nặn mụn không?');self.assertFalse(r['source_ids']);self.assertNotIn('đắp mặt nạ',r['answer'])
 def test_followup_and_topic_switch(self):
  old=self.ask('Cách nhận biết mụn đầu đen?')
  r=self.ask('Vậy phần định nghĩa là gì?',[old]);self.assertTrue(r['source_id'].endswith('000100'));self.assertTrue(r['context_used'])
  r=self.ask('Bạn nhắc lại thông tin vừa rồi giúp mình nhé?',[old]);self.assertTrue(r['source_id'].endswith('000100'))
  r=self.ask('Có cần tẩy tế bào chết cho môi không?',[old]);self.assertTrue(r['source_id'].endswith('000447'));self.assertFalse(r['context_used'])
 def test_no_extra_fact_or_number_survives_verification(self):
  r=self.ask('Mụn đầu đen là gì?')
  bad=copy.deepcopy(r);bad['answer']+=' Giúp tăng collagen gấp hai lần.'
  self.assertFalse(grounded.verify_claims(bad,self.engine.model['rows']))
 def test_original_resources_and_thresholds_unchanged(self):
  self.assertEqual(self.engine.model['params'],PARAMS)

if __name__=='__main__':
 hashes={str(p):digest(p) for p in [*FILES,MANIFEST,ROOT/'artifacts/search.pkl']}
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
 assert hashes=={str(p):digest(p) for p in [*FILES,MANIFEST,ROOT/'artifacts/search.pkl']}
 (ROOT/'reports/flow_audit_20261114/unit_tests.json').write_text(json.dumps(dict(passed=result.wasSuccessful(),tests=result.testsRun,hashes=hashes,cases=RealPipelineTests.cases),ensure_ascii=False,indent=2),encoding='utf-8')
 sys.exit(not result.wasSuccessful())
