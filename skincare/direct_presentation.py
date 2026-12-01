"""Direct sourced answer first; no generated mechanisms, benefits or advice."""
import copy,re
from . import source_wording
VERSION='source-direct-presentation-v1'
PURPOSE_VERSION='source-direct-presentation-v2-purpose'

def apply(result, *, rewrite_purpose=True):
 if not result.get('accepted') or not result.get('claims') or result.get('supplement_plan') or result.get('contract_plan'):
  return result
 if result.get('direct_presentation'):return result
 raw=result['answer'];text,edits=source_wording.polish(raw,rewrite_purpose=rewrite_purpose);mapped=[]
 for edit in edits:
  refs=[]
  for claim in result['claims']:
   start=raw.find(claim['text'])
   if start<0 or not start<=edit['start']<edit['end']<=start+len(claim['text']):continue
   refs.extend(dict(source_id=r['source_id'],start=r['start']+edit['start']-start,end=r['start']+edit['end']-start) for r in claim['sources'])
  if not refs:raise AssertionError('Wording edit has no source span')
  mapped.append({**edit,'sources':refs})
 rendered=copy.deepcopy(result)
 version=PURPOSE_VERSION if any(e['kind']=='state_preservation_purpose_directly' for e in edits) else VERSION
 rendered['direct_presentation']=dict(version=version,raw_answer=raw,edits=mapped)
 rendered['answer']=re.sub(r'\n[ \t]*\n+','\n',text).strip()
 return rendered

def verify(result,rows,verify_raw):
 p=result.get('direct_presentation')
 if not p or p.get('version') not in (VERSION,PURPOSE_VERSION):return False
 raw=copy.deepcopy(result);raw.pop('direct_presentation',None);raw['answer']=p['raw_answer']
 if not verify_raw(raw,rows):return False
 expected=apply(raw,rewrite_purpose=p['version']==PURPOSE_VERSION)
 return expected.get('direct_presentation')==p and expected['answer']==result['answer'] and expected['claims']==result['claims']
