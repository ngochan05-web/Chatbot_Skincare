"""Start Streamlit on the first available port; retry if another process wins it."""
import argparse
import json
import socket
import subprocess
import sys
import time
from dotenv import load_dotenv
import urllib.request
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect
from streamlit.proto.BackMsg_pb2 import BackMsg
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def start_probe(url, timeout=.5):
    probe = connect(url.replace('http:', 'ws:')+'/_stcore/stream',
                    origin=url, subprotocols=['streamlit'], proxy=None,
                    open_timeout=timeout, close_timeout=.1)
    request = BackMsg()
    request.rerun_script.SetInParent()
    probe.send(request.SerializeToString())
    return probe

def runtime_records(log):
    for line in log.splitlines():
        if line.startswith('SKINCARE_RUNTIME '):
            try:
                yield json.loads(line.removeprefix('SKINCARE_RUNTIME '))
            except json.JSONDecodeError:
                continue

def matches_runtime(identity, expected, port):
    return (identity.get('version') == expected and identity.get('port') == port
            and Path(identity.get('search', '')).resolve() == ROOT/'skincare/search.py'
            and Path(identity.get('cwd', '')).resolve() == ROOT
            and Path(identity.get('python', '')).resolve() == Path(sys.executable).resolve()
            and isinstance(identity.get('pid'), int) and identity['pid'] > 0)

def existing_runtime(expected, env_revision):
    record = ROOT/'reports/running_server.json'
    if not record.is_file():
        return None
    saved = json.loads(record.read_text(encoding='utf-8'))
    port = saved.get('port')
    if port not in range(8501, 8521) or available(port):
        return None
    url = f'http://127.0.0.1:{port}'
    try:
        with urllib.request.urlopen(url+'/_skincare/runtime', timeout=3) as response:
            current = json.load(response)
        if (matches_runtime(current, expected, port) and current['pid'] == saved.get('pid')
                and saved.get('env_revision') == env_revision):
            return url, current
    except (OSError, ValueError):
        pass
    raise RuntimeError(f'Không xác minh được phiên đã ghi nhận tại {url}. Hãy đóng phiên chatbot cũ rồi chạy lại.')

def check_dependencies():
    import httpx
    from skincare import db, graph_store, local_ollama
    from skincare.search import LOADED_POLICY_HASHES
    from skincare.integrity import validate_release
    validate_release(LOADED_POLICY_HASHES)
    try:
        with db.mysql() as conn, conn.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
    except Exception as exc:
        raise RuntimeError('MySQL: '+db.safe_error(exc)) from None
    try:
        with db.graph() as driver:
            graph_store.verify(driver)
    except Exception as exc:
        raise RuntimeError('Neo4j: '+db.safe_error(exc)) from None
    try:
        with httpx.Client(timeout=5, trust_env=False) as client:
            response = client.get(local_ollama.LOCAL_URL+'/api/tags')
            response.raise_for_status()
            models = response.json()['models']
        if not any(model['name'] == local_ollama.MODEL and
                   model['digest'] == local_ollama.MODELS[local_ollama.MODEL] for model in models):
            raise ValueError('model identity')
    except (httpx.HTTPError, KeyError, ValueError):
        raise RuntimeError(f'Ollama: không xác minh được model {local_ollama.MODEL}.') from None
    print(f'MySQL, Neo4j và Ollama ({local_ollama.MODEL}): đã xác minh.', flush=True)

def available(port):
    with socket.socket() as s:
        if hasattr(socket,'SO_EXCLUSIVEADDRUSE'): s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        try: s.bind(('127.0.0.1',port)); return True
        except OSError: return False

def launch(detach=False, env_file=None):
    env_revision = None
    if env_file:
        if not env_file.is_file():
            raise RuntimeError('Không tìm thấy tệp cấu hình: '+str(env_file))
        load_dotenv(env_file, override=True)
        env_revision = env_file.stat().st_mtime_ns
        sys.path.insert(0, str(ROOT))
        check_dependencies()
    expected=json.loads((ROOT/'artifacts/frozen_config.json').read_text(encoding='utf-8'))['runtime_version']
    existing = existing_runtime(expected, env_revision)
    if existing:
        url, identity = existing
        print(f'Chatbot {expected} (PID {identity["pid"]}) đang chạy tại {url}', flush=True)
        return url
    for port in range(8501,8521):
        if not available(port): continue
        log_path=ROOT/'reports'/f'streamlit_{port}.log'
        log_path.parent.mkdir(exist_ok=True)
        with log_path.open('w',encoding='utf-8') as output:
            proc=subprocess.Popen([sys.executable,'-m','streamlit','run',str(ROOT/'serve.py'),'--server.address','127.0.0.1','--server.port',str(port),'--server.headless','true','--browser.gatherUsageStats','false'],cwd=ROOT,stdout=output,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        url=f'http://127.0.0.1:{port}'
        ready=False
        identity=None
        probe=None
        for _ in range(150):
            if proc.poll() is not None: break
            try:
                # Check the child is running AND its startup message owns this port.
                log=log_path.read_text(encoding='utf-8',errors='replace')
                if any(t in log.lower() for t in ('already in use','address already','error while attempting to bind')): break
                started=(f'127.0.0.1:{port}' in log or f'localhost:{port}' in log)
                identity=next(reversed(list(runtime_records(log))), None)
                if identity and not matches_runtime(identity, expected, port):
                    break
                if started and probe is None:
                    probe=start_probe(url)
                if started and identity and urllib.request.urlopen(url+'/_stcore/health',timeout=.5).status==200:
                    if proc.poll() is None: ready=True
                    break
            except (OSError, WebSocketException): pass
            time.sleep(.2)
        if probe is not None: probe.close()
        if not ready:
            if proc.poll() is None:
                # This process was created by this launcher, never an unrelated listener.
                proc.terminate(); proc.wait(timeout=10)
            log=log_path.read_text(encoding='utf-8',errors='replace').lower()
            if not available(port) or 'already in use' in log or 'address already' in log: continue
            raise RuntimeError('Streamlit không khởi động được. Xem '+str(log_path))
        (ROOT/'reports/running_server.json').write_text(json.dumps(dict(url=url,launcher_child_pid=proc.pid,**identity,health_http=200,env_revision=env_revision),indent=2),encoding='utf-8')
        print(f'Chatbot {expected} (PID {identity["pid"]}) đang chạy tại '+url,flush=True)
        if detach: return url
        try: proc.wait()
        except KeyboardInterrupt:
            proc.terminate(); proc.wait(timeout=10)
        return url
    raise RuntimeError('Không còn cổng khả dụng trong khoảng 8501–8520.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--detach',action='store_true'); parser.add_argument('--env-file',type=Path); args=parser.parse_args()
    try: launch(args.detach,args.env_file)
    except RuntimeError as exc: print(str(exc),file=sys.stderr); sys.exit(1)
