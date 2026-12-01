"""Additive, idempotent migrations scoped to this project's tables."""
from . import db

PROJECT_TABLES=('skincare660_users','skincare660_messages','skincare660_conversations',
               'skincare660_settings','skincare660_admin_audit','skincare660_qa_notes',
               'skincare660_password_resets','skincare660_login_sessions',
               'skincare660_login_tickets','skincare660_conversation_preferences')

def migrate():
    with db.mysql() as c,c.cursor() as cur:
        cur.execute('CREATE TABLE IF NOT EXISTS skincare660_users (id BIGINT PRIMARY KEY AUTO_INCREMENT,username VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL UNIQUE,password_hash VARCHAR(200) NOT NULL) CHARACTER SET utf8mb4')
        cur.execute('CREATE TABLE IF NOT EXISTS skincare660_messages (id BIGINT PRIMARY KEY AUTO_INCREMENT,user_id BIGINT NOT NULL,question LONGTEXT NOT NULL,answer LONGTEXT NOT NULL,source_id VARCHAR(255),score DOUBLE NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(user_id) REFERENCES skincare660_users(id)) CHARACTER SET utf8mb4')
        additions={
            'skincare660_users':{'role':"VARCHAR(16) NOT NULL DEFAULT 'user'",'is_active':'BOOLEAN NOT NULL DEFAULT TRUE','full_name':'VARCHAR(120) NULL','email':'VARCHAR(254) NULL','created_at':'DATETIME NULL DEFAULT NULL'},
            'skincare660_messages':{'status':"VARCHAR(24) NOT NULL DEFAULT 'legacy'",'reason':"VARCHAR(80) NOT NULL DEFAULT 'legacy_unclassified'",'conversation_id':'VARCHAR(36) NULL','latency_ms':'DOUBLE NULL','config_version':'VARCHAR(64) NULL','greeting':'VARCHAR(255) NULL','evidence_json':'LONGTEXT NULL'},
        }
        for table,columns in additions.items():
            cur.execute('SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s',(table,))
            present={r[0] for r in cur.fetchall()}
            for name,definition in columns.items():
                # Identifiers/definitions come solely from the constant allowlist above.
                if name not in present: cur.execute(f'ALTER TABLE {table} ADD COLUMN {name} {definition}')
        cur.execute("SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='skincare660_users' AND INDEX_NAME='skincare660_email_unique'")
        if not cur.fetchone()[0]: cur.execute('CREATE UNIQUE INDEX skincare660_email_unique ON skincare660_users(email)')
        cur.execute('CREATE TABLE IF NOT EXISTS skincare660_conversations (id VARCHAR(36) PRIMARY KEY,user_id BIGINT NOT NULL,title VARCHAR(160) NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(user_id) REFERENCES skincare660_users(id)) CHARACTER SET utf8mb4')
        cur.execute('CREATE TABLE IF NOT EXISTS skincare660_settings (setting_key VARCHAR(80) PRIMARY KEY,value_json LONGTEXT NOT NULL,updated_by BIGINT,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP) CHARACTER SET utf8mb4')
        cur.execute('CREATE TABLE IF NOT EXISTS skincare660_admin_audit (id BIGINT PRIMARY KEY AUTO_INCREMENT,actor_id BIGINT,action VARCHAR(80) NOT NULL,target_id BIGINT,detail LONGTEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP) CHARACTER SET utf8mb4')
        cur.execute('CREATE TABLE IF NOT EXISTS skincare660_qa_notes (source_id VARCHAR(255) PRIMARY KEY,note TEXT NOT NULL,updated_by BIGINT NOT NULL,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP) CHARACTER SET utf8mb4')
        from .password_recovery import SCHEMA
        cur.execute(SCHEMA)
        from .login_sessions import SCHEMAS
        for definition in SCHEMAS: cur.execute(definition)
        from .history_store import SCHEMA as HISTORY_SCHEMA
        cur.execute(HISTORY_SCHEMA)
        c.commit()
