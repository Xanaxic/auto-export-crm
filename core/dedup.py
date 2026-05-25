"""增强去重 — 三重策略防止重复入库。"""
from difflib import SequenceMatcher
from core.database import get_connection


def is_duplicate(name: str, platform: str, source_url: str, contact: str) -> bool:
    """多策略去重：精确contact、URL匹配、模糊名称。"""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if contact:
            cursor.execute(
                "SELECT id FROM leads WHERE platform = ? AND contact = ?",
                (platform, contact),
            )
            if cursor.fetchone():
                return True

        if source_url:
            cursor.execute(
                "SELECT id FROM leads WHERE source_url = ?",
                (source_url,),
            )
            if cursor.fetchone():
                return True

        if name and name.strip():
            cursor.execute(
                "SELECT name FROM leads WHERE platform = ? ORDER BY created_at DESC LIMIT 200",
                (platform,),
            )
            for row in cursor.fetchall():
                existing = row["name"] or ""
                if fuzzy_name_match(name, existing):
                    return True

        return False
    finally:
        conn.close()


def fuzzy_name_match(name1: str, name2: str, threshold: float = 0.85) -> bool:
    if not name1 or not name2:
        return False
    return SequenceMatcher(None, name1.lower().strip(), name2.lower().strip()).ratio() >= threshold
