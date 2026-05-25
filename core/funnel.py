"""销售漏斗管理 — 状态流转、跟进提醒、转化追踪。"""
from datetime import date, datetime, timedelta
from core.database import db_connection, get_connection

FUNNEL_STAGES = ['new', 'qualified', 'contacted', 'replied', 'quoted', 'won', 'lost']
FUNNEL_STAGE_SET = set(FUNNEL_STAGES)

FOLLOWUP_DAYS = {
    'contacted': 3,
    'quoted': 5,
}

CONVERSION_GROUPS = {
    'platform': 'platform',
    'keyword': 'keyword',
    'country': 'country',
    'quality': 'quality',
    'contact_type': 'contact_type',
}


class FunnelManager:
    @staticmethod
    def _sync_next_followup(cursor, lead_id: int):
        cursor.execute("""
            SELECT MIN(due_date) as next_due
            FROM followups
            WHERE lead_id = ? AND status = 'pending'
        """, (lead_id,))
        row = cursor.fetchone()
        next_due = row["next_due"] if row else None
        cursor.execute(
            "UPDATE leads SET next_followup_at = ? WHERE id = ?",
            (next_due, lead_id),
        )

    @staticmethod
    def advance_status(lead_id: int, new_status: str) -> bool:
        if new_status not in FUNNEL_STAGE_SET:
            return False
        with db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT status FROM leads WHERE id = ?", (lead_id,))
            row = cursor.fetchone()
            if not row:
                return False

            old_status = row["status"] or "new"
            now = datetime.now().isoformat(timespec="seconds")
            cursor.execute(
                "UPDATE leads SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now, lead_id),
            )
            if new_status == 'contacted':
                cursor.execute(
                    "UPDATE leads SET last_contacted_at = ? WHERE id = ?",
                    (now, lead_id),
            )
            if new_status in FOLLOWUP_DAYS:
                if old_status != new_status:
                    due = (date.today() + timedelta(days=FOLLOWUP_DAYS[new_status])).isoformat()
                    cursor.execute(
                        "INSERT INTO followups (lead_id, due_date, reason) VALUES (?, ?, ?)",
                        (lead_id, due, f"自动提醒：{new_status} 后 {FOLLOWUP_DAYS[new_status]} 天跟进"),
                    )
                FunnelManager._sync_next_followup(cursor, lead_id)
            if new_status in ('replied', 'won', 'lost'):
                cursor.execute(
                    "UPDATE followups SET status = 'done' WHERE lead_id = ? AND status = 'pending'",
                    (lead_id,),
                )
                cursor.execute(
                    "UPDATE leads SET next_followup_at = NULL WHERE id = ?",
                    (lead_id,),
                )
            return True

    @staticmethod
    def create_followup(lead_id: int, days: int, reason: str = ""):
        due = (date.today() + timedelta(days=days)).isoformat()
        with db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO followups (lead_id, due_date, reason) VALUES (?, ?, ?)",
                (lead_id, due, reason),
            )
            FunnelManager._sync_next_followup(cursor, lead_id)

    @staticmethod
    def get_pending_followups() -> list:
        conn = get_connection()
        cursor = conn.cursor()
        today = date.today().isoformat()
        cursor.execute("""
            SELECT f.id, f.lead_id, f.due_date, f.reason,
                   l.name, l.platform, l.contact, l.status as lead_status
            FROM followups f
            JOIN leads l ON l.id = f.lead_id
            WHERE f.status = 'pending' AND f.due_date <= ?
            ORDER BY f.due_date ASC
        """, (today,))
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return rows

    @staticmethod
    def mark_followup_done(followup_id: int):
        with db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT lead_id FROM followups WHERE id = ?",
                (followup_id,),
            )
            row = cursor.fetchone()
            cursor.execute(
                "UPDATE followups SET status = 'done' WHERE id = ?",
                (followup_id,),
            )
            if row:
                FunnelManager._sync_next_followup(cursor, row["lead_id"])

    @staticmethod
    def snooze_followup(followup_id: int, days: int = 3):
        new_due = (date.today() + timedelta(days=days)).isoformat()
        with db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE followups SET due_date = ? WHERE id = ?",
                (new_due, followup_id),
            )
            cursor.execute(
                "SELECT lead_id FROM followups WHERE id = ?",
                (followup_id,),
            )
            row = cursor.fetchone()
            if row:
                FunnelManager._sync_next_followup(cursor, row["lead_id"])

    @staticmethod
    def get_conversion_rate(group_by: str = 'platform') -> list:
        column = CONVERSION_GROUPS.get(group_by)
        if not column:
            raise ValueError(f"Unsupported conversion group: {group_by}")
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT {column},
                   COUNT(*) as total,
                   SUM(CASE WHEN status IN ('contacted','replied','quoted','won') THEN 1 ELSE 0 END) as contacted,
                   SUM(CASE WHEN status = 'won' THEN 1 ELSE 0 END) as won
            FROM leads
            WHERE {column} IS NOT NULL AND {column} != ''
            GROUP BY {column}
            ORDER BY total DESC
        """)
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        for r in rows:
            r['conversion_pct'] = round(r['won'] / r['total'] * 100, 1) if r['total'] > 0 else 0
        return rows
