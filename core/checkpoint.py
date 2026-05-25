"""Spider 断点续传 — 保存/恢复采集进度。"""
import json
from datetime import datetime
from core.database import db_connection, get_connection


class SpiderCheckpoint:
    @staticmethod
    def save(job_id: int, spider_name: str, keyword: str, platform: str,
             last_page: int, items_found: int, target_count: int, state: dict = None):
        now = datetime.now().isoformat()
        state_json = json.dumps(state or {}, ensure_ascii=False)
        with db_connection() as conn:
            cursor = conn.cursor()
            if job_id is None:
                cursor.execute("""
                    DELETE FROM spider_checkpoints
                    WHERE job_id IS NULL AND spider_name = ? AND keyword = ? AND platform = ?
                """, (spider_name, keyword, platform))
            else:
                cursor.execute("""
                    DELETE FROM spider_checkpoints
                    WHERE job_id = ? AND spider_name = ? AND keyword = ? AND platform = ?
                """, (job_id, spider_name, keyword, platform))

            cursor.execute("""
                INSERT INTO spider_checkpoints
                (job_id, spider_name, keyword, platform, last_page, items_found,
                 target_count, state_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                job_id, spider_name, keyword, platform, last_page, items_found,
                target_count, state_json, now,
            ))

    @staticmethod
    def load_latest(keyword: str, platform: str) -> dict | None:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM spider_checkpoints
            WHERE keyword = ? AND platform = ?
            ORDER BY updated_at DESC LIMIT 1
        """, (keyword, platform))
        row = cursor.fetchone()
        conn.close()
        if row:
            result = dict(row)
            result['state'] = json.loads(result.get('state_json') or '{}')
            return result
        return None

    @staticmethod
    def delete(job_id: int):
        with db_connection() as conn:
            conn.execute("DELETE FROM spider_checkpoints WHERE job_id = ?", (job_id,))
