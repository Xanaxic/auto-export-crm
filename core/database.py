import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "leads.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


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


class LeadManager:
    @staticmethod
    def add(name, platform, source_url, contact, country, keyword, tags=None, note=""):
        conn = get_connection()
        cursor = conn.cursor()

        # 去重检查：同一平台 + 同一 contact 不重复存入
        cursor.execute(
            "SELECT id FROM leads WHERE platform = ? AND contact = ?",
            (platform, contact),
        )
        if cursor.fetchone():
            conn.close()
            return None

        cursor.execute(
            """
            INSERT INTO leads (name, platform, source_url, contact, country, keyword, tags, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                name,
                platform,
                source_url,
                contact,
                country,
                keyword,
                json.dumps(tags, ensure_ascii=False) if tags else None,
                note,
            ),
        )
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
            query += " AND keyword LIKE ?"
            params.append(f"%{keyword}%")

        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    @staticmethod
    def update_status(lead_id, status):
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE leads SET status = ?, updated_at = ? WHERE id = ?",
            (status, datetime.now().isoformat(), lead_id),
        )
        conn.commit()
        conn.close()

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
