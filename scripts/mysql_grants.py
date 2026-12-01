"""Print a reviewed table-scoped plan; does not execute SQL or create users."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skincare.privileges import grant_statements
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['migration','runtime']);p.add_argument('--database',default='skincare_chatbot');p.add_argument('--migration',default='skincare_migrate');p.add_argument('--runtime',default='skincare');a=p.parse_args()
 selected=a.migration if a.phase=='migration' else a.runtime
 for statement in grant_statements(a.database,a.migration,a.runtime):
  if " TO '"+selected+"'" in statement:print(statement+';')
