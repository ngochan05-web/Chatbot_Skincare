import sys
import json
import shutil
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import launch_chatbot as launcher

class Ports(unittest.TestCase):
    def test_race_retries_without_killing_other_process(self):
        scratch=(launcher.ROOT/'.test_tmp').resolve()
        root=(scratch/('launcher_'+uuid.uuid4().hex)).resolve()
        self.assertEqual(root.parent,scratch)
        root.mkdir()
        self.addCleanup(shutil.rmtree,root)
        calls=[]
        (root/'artifacts').mkdir()
        (root/'artifacts/frozen_config.json').write_text(
            json.dumps({'runtime_version':'test-runtime'}), encoding='utf-8')
        class Child:
            pid=123456
            def __init__(self,failed): self.failed=failed
            def poll(self): return 1 if self.failed else None
        def spawn(args,**kwargs):
            port=args[args.index('--server.port')+1]; calls.append(port)
            log = 'Address already in use' if port=='8501' else (
                f'Uvicorn server started on 127.0.0.1:{port}\nSKINCARE_RUNTIME ' +
                json.dumps(dict(version='test-runtime', port=int(port), pid=123457,
                                search=str(root/'skincare/search.py'), cwd=str(root),
                                python=sys.executable)))
            kwargs['stdout'].write(log)
            kwargs['stdout'].flush()
            return Child(port=='8501')
        class Health: status=200
        with patch.object(launcher,'ROOT',root),patch.object(launcher,'available',side_effect=[True,False,True]),patch.object(launcher.subprocess,'Popen',side_effect=spawn),patch.object(launcher.urllib.request,'urlopen',return_value=Health()),patch.object(launcher,'connect') as connect:
            self.assertEqual(launcher.launch(detach=True),'http://127.0.0.1:8502')
        connect.return_value.send.assert_called_once()
        self.assertEqual(calls,['8501','8502'])
        identity=json.loads((root/'reports/running_server.json').read_text(encoding='utf-8'))
        self.assertEqual((identity['pid'], identity['launcher_child_pid'], identity['port']),
                         (123457, 123456, 8502))

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Ports))
    (launcher.ROOT/'reports/launcher_tests.json').write_text(json.dumps(dict(run=result.testsRun,failures=len(result.failures),errors=len(result.errors),success=result.wasSuccessful(),mode='simulated_port_race',no_existing_process_stopped=True),indent=2),encoding='utf-8')
    sys.exit(0 if result.wasSuccessful() else 1)
