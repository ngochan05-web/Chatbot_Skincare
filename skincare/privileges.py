"""Table-scoped provisioning plan; never alters live accounts automatically."""
import re
from .schema import PROJECT_TABLES

MIGRATION='SELECT, CREATE, ALTER, INDEX, REFERENCES'
RUNTIME={table:'SELECT, INSERT, UPDATE, DELETE' for table in PROJECT_TABLES}
RUNTIME.update(skincare660_users='SELECT, INSERT, UPDATE',skincare660_messages='SELECT, INSERT, DELETE',
               skincare660_settings='SELECT, INSERT, UPDATE',skincare660_admin_audit='SELECT, INSERT',
               skincare660_qa_notes='SELECT, INSERT, UPDATE')

def grant_statements(database,migration,runtime):
    if not all(re.fullmatch(r'[A-Za-z0-9_]+',v) for v in (database,migration,runtime)):raise ValueError('Invalid provisioning identifier')
    return [f"GRANT {rights} ON `{database}`.`{table}` TO '{user}'@'localhost'"
            for user,privs in [(migration,{t:MIGRATION for t in PROJECT_TABLES}),(runtime,RUNTIME)] for table,rights in privs.items()]
