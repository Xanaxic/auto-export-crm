import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "leads.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


@contextmanager
def db_connection():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            platform TEXT NOT NULL,
            source_url TEXT,
            contact TEXT,
            country TEXT,
            keyword TEXT,
            tags TEXT,
            status TEXT DEFAULT 'new',
            note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS outreach_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER,
            platform TEXT,
            message TEXT,
            mode TEXT,
            status TEXT,
            error_msg TEXT,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS scrape_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            keyword TEXT,
            platform TEXT,
            target_count INTEGER,
            found_count INTEGER DEFAULT 0,
            status TEXT,
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            finished_at TIMESTAMP
        )
    """
    )

    conn.commit()
    conn.close()
    run_migrations()


def run_migrations():
    """幂等地扩展数据库 schema — 新增列和表。"""
    conn = get_connection()
    cursor = conn.cursor()

    # 检测 leads 表现有列
    cursor.execute("PRAGMA table_info(leads)")
    existing_cols = {row["name"] for row in cursor.fetchall()}

    new_cols = {
        "score": "INTEGER DEFAULT 0",
        "contact_type": "TEXT DEFAULT ''",
        "quality": "TEXT DEFAULT ''",
        "last_contacted_at": "TIMESTAMP",
        "next_followup_at": "TIMESTAMP",
    }
    for col, typedef in new_cols.items():
        if col not in existing_cols:
            cursor.execute(f"ALTER TABLE leads ADD COLUMN {col} {typedef}")

    cursor.execute(
        "UPDATE leads SET status = 'lost' WHERE status = 'dead'"
    )
    _backfill_lead_metadata(cursor)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS followups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            due_date TEXT NOT NULL,
            reason TEXT DEFAULT '',
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS spider_checkpoints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER,
            spider_name TEXT NOT NULL,
            keyword TEXT,
            platform TEXT,
            last_page INTEGER DEFAULT 0,
            items_found INTEGER DEFAULT 0,
            target_count INTEGER,
            state_json TEXT DEFAULT '{}',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_leads_platform ON leads(platform)",
        "CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status)",
        "CREATE INDEX IF NOT EXISTS idx_leads_created_at ON leads(created_at)",
        "CREATE INDEX IF NOT EXISTS idx_leads_contact ON leads(platform, contact)",
        "CREATE INDEX IF NOT EXISTS idx_leads_source_url ON leads(source_url)",
        "CREATE INDEX IF NOT EXISTS idx_followups_status_due ON followups(status, due_date)",
        (
            "CREATE INDEX IF NOT EXISTS idx_spider_checkpoints_lookup "
            "ON spider_checkpoints(job_id, spider_name, keyword, platform, updated_at)"
        ),
    ]
    for sql in indexes:
        cursor.execute(sql)

    conn.commit()
    conn.close()


def _backfill_lead_metadata(cursor):
    from core.validators import detect_contact_type, score_lead

    cursor.execute("""
        SELECT id, name, platform, source_url, contact, country, keyword,
               contact_type, score, quality
        FROM leads
        WHERE contact_type IS NULL OR contact_type = ''
           OR quality IS NULL OR quality = ''
    """)
    rows = cursor.fetchall()
    for row in rows:
        lead = dict(row)
        contact_type = lead.get("contact_type") or detect_contact_type(lead.get("contact", ""))
        score, quality = score_lead(lead)
        cursor.execute(
            "UPDATE leads SET contact_type = ?, score = ?, quality = ? WHERE id = ?",
            (contact_type, score, quality, lead["id"]),
        )


class LeadManager:
    @staticmethod
    def add(name, platform, source_url, contact, country, keyword, tags=None, note=""):
        from core.dedup import is_duplicate
        from core.validators import detect_contact_type, score_lead

        if is_duplicate(name, platform, source_url, contact):
            return None

        contact_type = detect_contact_type(contact)
        lead_data = {
            "name": name, "platform": platform, "source_url": source_url,
            "contact": contact, "country": country, "keyword": keyword,
        }
        score, quality = score_lead(lead_data)

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO leads (name, platform, source_url, contact, country, keyword,
                               tags, note, score, contact_type, quality)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            name, platform, source_url, contact, country, keyword,
            json.dumps(tags, ensure_ascii=False) if tags else None,
            note, score, contact_type, quality,
        ))
        lead_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return lead_id

    @staticmethod
    def get_all(status=None, platform=None, keyword=None, limit=100, offset=0):
        conn = get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM leads WHERE 1=1"
        params = []

        if status:
            query += " AND status = ?"
            params.append(status)
        if platform:
            query += " AND platform = ?"
            params.append(platform)
        if keyword:
            like = f"%{keyword}%"
            query += " AND (keyword LIKE ? OR name LIKE ? OR contact LIKE ?)"
            params.extend([like, like, like])

        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    @staticmethod
    def update_status(lead_id, status):
        from core.funnel import FunnelManager
        return FunnelManager.advance_status(lead_id, status)

    @staticmethod
    def get_stats():
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT status, COUNT(*) as count FROM leads GROUP BY status"
        )
        stats = {row["status"]: row["count"] for row in cursor.fetchall()}
        cursor.execute("SELECT COUNT(*) as total FROM leads")
        stats["total"] = cursor.fetchone()["total"]
        conn.close()
        return stats

    @staticmethod
    def delete(lead_id):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
        conn.commit()
        conn.close()


class JobManager:
    @staticmethod
    def create(keyword, platform, target_count):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO scrape_jobs (keyword, platform, target_count, status) VALUES (?, ?, ?, ?)",
            (keyword, platform, target_count, "running"),
        )
        job_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return job_id

    @staticmethod
    def update_progress(job_id, found_count, status=None):
        conn = get_connection()
        cursor = conn.cursor()
        if status:
            cursor.execute(
                "UPDATE scrape_jobs SET found_count = ?, status = ?, finished_at = ? WHERE id = ?",
                (found_count, status, datetime.now().isoformat(), job_id),
            )
        else:
            cursor.execute(
                "UPDATE scrape_jobs SET found_count = ? WHERE id = ?",
                (found_count, job_id),
            )
        conn.commit()
        conn.close()

    @staticmethod
    def get_recent(limit=20):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM scrape_jobs ORDER BY started_at DESC LIMIT ?",
            (limit,),
        )
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    @staticmethod
    def delete(job_id):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM scrape_jobs WHERE id = ?", (job_id,))
        conn.commit()
        conn.close()


class LogManager:
    @staticmethod
    def add(lead_id, platform, message, mode, status, error_msg=None):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO outreach_logs (lead_id, platform, message, mode, status, error_msg)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (lead_id, platform, message, mode, status, error_msg),
        )
        conn.commit()
        conn.close()
