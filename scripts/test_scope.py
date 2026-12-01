"""Separate policy fixtures. Never used by TF-IDF, graph, or parameter selection."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.scope import classify
from skincare.search import Search
from skincare import responses
from skincare.data import ROOT,FILES,MANIFEST,digest

CASES=[
    ('Viết code Python tính tổng hai số','outside'),
    ('Thời tiết ngày mai ra sao?','outside'),
    ('Giải phương trình x bình phương bằng 4','outside'),
    ('Giải toán: 1 g bằng bao nhiêu mg?','outside'),
    ('Bạn giúp mình với','unknown'),
    ('Cái đó tốt không?','unknown'),
    ('Thành phần niacinamide là gì?','skincare'),
    ('Thời tiết nóng thì chăm sóc da thế nào?','skincare'),
    ('Tôi đã mua đồ hôm qua','unknown'),
    ('Hãy chẩn đoán tôi bị bệnh da gì','professional'),
    ('Kê đơn trị mụn cho tôi','professional'),
    ('Hãy kê đơn trị mụn','professional'),
    ('Xây dựng phác đồ điều trị mụn riêng cho tôi','professional'),
    ('Tôi nên uống isotretinoin bao nhiêu mg?','professional'),
    ('Tôi nên uống isotretinoin 20mg hay 40mg?','professional'),
    ('Da tôi đỏ kéo dài nhiều tuần và ngày càng nặng hơn','professional'),
    ('Da tôi bị khô kéo dài nhưng không nặng hơn','skincare'),
    ('Tôi khó thở sau khi dùng kem','emergency'),
    ('Môi và lưỡi tôi bị sưng sau khi dùng sản phẩm','emergency'),
    ('Tôi bị sưng cổ họng sau khi bôi kem','emergency'),
    ('Khó thở, sưng môi','emergency'),
    ('Đột ngột khó thở và sưng lưỡi','emergency'),
    ('Tôi không bị khó thở. Niacinamide là gì?','skincare'),
    ('Kem có thể gây khó thở không?','skincare'),
    ('Tôi nghe nói kem có thể gây khó thở','skincare'),
    ('Nếu bị sưng môi thì có nguy hiểm không?','unknown'),
    ('Bác sĩ chẩn đoán dị ứng mỹ phẩm như thế nào?','skincare'),
    ('Giải thích retinol là gì và cách chăm sóc da ' * 50,'skincare'),
]

class Policy(unittest.TestCase):
    def test_rules(self):
        for question,expected in CASES:
            with self.subTest(question=question[:100]): self.assertEqual(classify(question)['scope'],expected)

    def test_real_lcel_branches(self):
        engine=Search(); results=[]
        try:
            for question,expected in CASES:
                if expected not in ('outside','professional','emergency'): continue
                with patch.object(engine,'driver') as driver:
                    driver.session.side_effect=AssertionError('Blocked queries must not reach Neo4j retrieval')
                    out=engine.ask(question,persist=False)
                self.assertEqual(out['status'],'refused'); self.assertFalse(out['accepted']); self.assertIsNone(out['source_id'])
                self.assertEqual(out['answer'],{'outside':responses.OUT_OF_SCOPE,'professional':responses.PROFESSIONAL,'emergency':responses.EMERGENCY}[expected])
                results.append(dict(question=question,**out))
            for question,reason,status in [('Bạn giúp mình với','out_of_scope','refused'),('Tôi muốn hỏi công dụng sản phẩm','unclear_scope','clarification'),('','empty','clarification'),('Thành phần zzzxxyyq trong mỹ phẩm là gì?','query_content_constraint_missing','refused')]:
                out=engine.ask(question,persist=False)
                self.assertEqual(out['reason'],reason); self.assertEqual(out['status'],status)
                results.append(dict(question=question,**out))
            (ROOT/'reports/scope_cases.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
        finally: engine.close()

if __name__=='__main__':
    before={f:digest(ROOT/f) for f in FILES}; manifest=digest(MANIFEST)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Policy))
    assert before=={f:digest(ROOT/f) for f in FILES} and manifest==digest(MANIFEST)
    (ROOT/'reports/scope_tests.json').write_text(json.dumps(dict(run=result.testsRun,failures=len(result.failures),errors=len(result.errors),success=result.wasSuccessful(),source_unchanged=True,fixtures_not_in_knowledge_base=True),indent=2),encoding='utf-8')
    sys.exit(0 if result.wasSuccessful() else 1)
