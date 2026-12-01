from .integrity import require
import hashlib
import json
import random
import re
import unicodedata
from functools import lru_cache
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'dataset/skincare_660_qa.json'
MANIFEST = ROOT / 'artifacts/split.json'
FILES = ['dataset/skincare_660_qa.json', 'dataset/skincare_660_qa_validation.json', 'DATA_CLEAN.xlsx', 'DATA_Q&A.xlsx']

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def normalize(text):
    text = unicodedata.normalize('NFC', text).lower()
    return ' '.join(re.sub(r'[^\w\s]|_', ' ', text).split())

def records():
    rows = json.loads(SOURCE.read_text(encoding='utf-8-sig'))['data']
    require(len(rows) == 660, 'Cần đúng 660 bản ghi')
    require(len({r['id'] for r in rows}) == 660, 'ID không duy nhất')
    require(all((isinstance(r[k], str) and r[k].strip() for r in rows for k in ('question', 'answer'))), 'Integrity check failed in skincare/data.py')
    return rows

def split(seed=20261103):
    if MANIFEST.exists():
        partitions()
        return json.loads(MANIFEST.read_text(encoding='utf-8'))
    rows = records()
    groups = defaultdict(list)
    for r in rows:
        groups[normalize(r['question'])].append(r['id'])
    groups = list(groups.values())
    random.Random(seed).shuffle(groups)
    # Subset sum keeps every duplicate group intact while reaching exactly 140.
    paths = {0: []}
    for i, group in enumerate(groups):
        for n, indexes in list(paths.items()):
            target = n + len(group)
            if target <= 140 and target not in paths:
                paths[target] = indexes + [i]
    require(140 in paths, 'Không thể chia đúng kích thước mà giữ nhóm trùng')
    test = {v for i in paths[140] for v in groups[i]}
    result = dict(seed=seed, source_sha256=digest(SOURCE), train_ids=[r['id'] for r in rows if r['id'] not in test], test_ids=[r['id'] for r in rows if r['id'] in test], normalization='NFC, lowercase, Unicode punctuation/underscore to spaces, collapse spaces', duplicate_groups=[g for g in groups if len(g)>1])
    MANIFEST.parent.mkdir(exist_ok=True)
    MANIFEST.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result

def partitions():
    m = json.loads(MANIFEST.read_text(encoding='utf-8'))
    require(m['source_sha256'] == digest(SOURCE), 'Nguồn đã thay đổi')
    rows = records()
    a, b = set(m['train_ids']), set(m['test_ids'])
    require(len(m['train_ids']) == 520 and len(m['test_ids']) == 140, 'Integrity check failed in skincare/data.py')
    require(len(a) == 520 and len(b) == 140 and (not a & b), 'Integrity check failed in skincare/data.py')
    require(a | b == {r['id'] for r in rows}, 'Integrity check failed in skincare/data.py')
    require(not {normalize(r['question']) for r in rows if r['id'] in a} & {normalize(r['question']) for r in rows if r['id'] in b}, 'Integrity check failed in skincare/data.py')
    return [r for r in rows if r['id'] in a], [r for r in rows if r['id'] in b]

@lru_cache(maxsize=32768)
def search_normalize(text):
    text=normalize(text).replace('đ','d')
    return ''.join(c for c in unicodedata.normalize('NFD',text) if unicodedata.category(c)!='Mn')
