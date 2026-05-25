"""触达模块核心逻辑 — 话术引擎 + 每日限额 + 日志"""
import json
import yaml
from pathlib import Path
from datetime import date
from core.database import get_connection

CONFIG_DIR = Path(__file__).parent.parent / "config"


class TemplateEngine:
    """话术模板引擎 — 加载模板、变量替换"""

    @staticmethod
    def load_all() -> list:
        """返回所有模板列表 [{id, name, lang, content}, ...]"""
        tmpl_path = CONFIG_DIR / "templates.json"
        if tmpl_path.exists():
            with open(tmpl_path, "r", encoding="utf-8") as f:
                return json.load(f).get("templates", [])
        return []

    @staticmethod
    def render(template_content: str, lead: dict) -> str:
        """替换模板变量 {name} {country} {keyword} {platform}"""
        msg = template_content
        msg = msg.replace("{name}", str(lead.get("name", "朋友")))
        msg = msg.replace("{country}", str(lead.get("country", "your country")))
        msg = msg.replace("{keyword}", str(lead.get("keyword", "")))
        msg = msg.replace("{platform}", str(lead.get("platform", "")))
        return msg


class DailyLimit:
    """每日触达上限检查（从 settings.yaml 读取 messenger.daily_limit）"""

    @staticmethod
    def _get_limit() -> int:
        try:
            settings_path = CONFIG_DIR / "settings.yaml"
            if settings_path.exists():
                with open(settings_path, "r", encoding="utf-8") as f:
                    cfg = yaml.safe_load(f)
                return cfg.get("messenger", {}).get("daily_limit", 50)
        except Exception:
            pass
        return 50

    @staticmethod
    def count_today() -> int:
        """今日已发送数量"""
        conn = get_connection()
        today = date.today().isoformat()
        row = conn.execute(
            "SELECT COUNT(*) FROM outreach_logs WHERE date(sent_at) = ?",
            (today,),
        ).fetchone()
        conn.close()
        return row[0] if row else 0

    @staticmethod
    def remaining() -> int:
        """今日剩余可发送数"""
        return max(0, DailyLimit._get_limit() - DailyLimit.count_today())


class OutreachLogger:
    """触达日志记录"""

    @staticmethod
    def log(lead_id: int, platform: str, message: str, mode: str = "semi",
            status: str = "sent", error_msg: str = None):
        conn = get_connection()
        try:
            conn.execute(
                """INSERT INTO outreach_logs (lead_id, platform, message, mode, status, error_msg)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (lead_id, platform, message, mode, status, error_msg),
            )
            row = conn.execute(
                "SELECT status FROM leads WHERE id = ?",
                (lead_id,),
            ).fetchone()
            if not row:
                raise ValueError(f"Lead not found: {lead_id}")
            current_status = row["status"] if row else ""
            conn.commit()
        finally:
            conn.close()

        if status == "sent" and current_status in ("", "new", "qualified"):
            from core.funnel import FunnelManager
            if not FunnelManager.advance_status(lead_id, "contacted"):
                raise RuntimeError(f"Failed to advance lead status: {lead_id}")

    @staticmethod
    def get_recent(limit: int = 50):
        conn = get_connection()
        rows = conn.execute(
            """SELECT ol.*, l.name as lead_name, l.contact as lead_contact
               FROM outreach_logs ol
               LEFT JOIN leads l ON ol.lead_id = l.id
               ORDER BY ol.sent_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def count_all() -> int:
        conn = get_connection()
        row = conn.execute("SELECT COUNT(*) FROM outreach_logs").fetchone()
        conn.close()
        return row[0] if row else 0
