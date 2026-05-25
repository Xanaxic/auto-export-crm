"""数据分析引擎 — 平台效率、关键词排行、趋势统计。"""
from datetime import date, timedelta
from core.database import get_connection

ACTIONABLE_CONTACT_SQL = """
    contact IS NOT NULL AND contact != ''
    AND (source_url IS NULL OR source_url = '' OR contact != source_url)
    AND (
        contact_type IN ('email', 'phone')
        OR platform = 'WhatsApp'
    )
"""


class Analytics:
    @staticmethod
    def stats_by_platform() -> list:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT platform,
                   COUNT(*) as total,
                   SUM(CASE WHEN {ACTIONABLE_CONTACT_SQL} THEN 1 ELSE 0 END) as with_contact,
                   SUM(CASE WHEN status IN ('contacted','replied','quoted','won') THEN 1 ELSE 0 END) as contacted,
                   SUM(CASE WHEN status = 'won' THEN 1 ELSE 0 END) as won
            FROM leads
            GROUP BY platform
            ORDER BY total DESC
        """)
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        for r in rows:
            r['contact_rate'] = round(r['with_contact'] / r['total'] * 100, 1) if r['total'] > 0 else 0
            r['conversion_pct'] = round(r['won'] / r['total'] * 100, 1) if r['total'] > 0 else 0
        return rows

    @staticmethod
    def stats_by_keyword(limit: int = 20) -> list:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT keyword,
                   COUNT(*) as total,
                   SUM(CASE WHEN quality = 'high' THEN 1 ELSE 0 END) as high_quality,
                   SUM(CASE WHEN status = 'won' THEN 1 ELSE 0 END) as won
            FROM leads
            WHERE keyword IS NOT NULL AND keyword != ''
            GROUP BY keyword
            ORDER BY total DESC
            LIMIT ?
        """, (limit,))
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        for r in rows:
            r['quality_rate'] = round(r['high_quality'] / r['total'] * 100, 1) if r['total'] > 0 else 0
        return rows

    @staticmethod
    def daily_acquisition(days: int = 30) -> list:
        conn = get_connection()
        cursor = conn.cursor()
        start = (date.today() - timedelta(days=days)).isoformat()
        cursor.execute("""
            SELECT DATE(created_at) as day, COUNT(*) as count
            FROM leads
            WHERE DATE(created_at) >= ?
            GROUP BY DATE(created_at)
            ORDER BY day ASC
        """, (start,))
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return rows

    @staticmethod
    def weekly_summary() -> dict:
        conn = get_connection()
        cursor = conn.cursor()
        today = date.today()
        week_start = (today - timedelta(days=today.weekday())).isoformat()
        last_week_start = (today - timedelta(days=today.weekday() + 7)).isoformat()

        cursor.execute(
            "SELECT COUNT(*) as cnt FROM leads WHERE DATE(created_at) >= ?",
            (week_start,),
        )
        this_week = cursor.fetchone()["cnt"]

        cursor.execute(
            "SELECT COUNT(*) as cnt FROM leads WHERE DATE(created_at) >= ? AND DATE(created_at) < ?",
            (last_week_start, week_start),
        )
        last_week = cursor.fetchone()["cnt"]
        conn.close()

        growth = round((this_week - last_week) / last_week * 100, 1) if last_week > 0 else 0
        return {"this_week": this_week, "last_week": last_week, "growth_pct": growth}
