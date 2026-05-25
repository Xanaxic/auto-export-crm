"""
Instagram 监控面板 — 账号状态、今日统计、实时日志
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGroupBox, QTextEdit, QTableWidget,
    QHeaderView, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer
from core.database import LeadManager, get_connection
from ui.widgets import status_label, configure_data_table, set_table_item_with_tooltip
from datetime import date
from pathlib import Path


class InstagramPage(QWidget):
    """Instagram 专用监控页面"""

    # 类级别的日志回调，供 scrape_page 转发 Instagram 日志
    _log_handler = None

    @classmethod
    def set_log_handler(cls, handler):
        cls._log_handler = handler

    @classmethod
    def emit_log(cls, msg: str):
        if cls._log_handler:
            cls._log_handler(msg)

    def __init__(self, switch_to_scrape_callback=None, check_scraper_running=None):
        super().__init__()
        self._switch_to_scrape = switch_to_scrape_callback
        self._check_scraper_running = check_scraper_running
        self.setup_ui()
        # 注册为全局日志接收者
        InstagramPage.set_log_handler(self.append_log)
        # 定时器（页面可见时启动）
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(0, 0, 0, 0)

        # ── 账号状态卡片 ──
        status_group = QGroupBox("账号状态")
        status_layout = QHBoxLayout(status_group)
        status_layout.setContentsMargins(16, 8, 16, 12)
        status_layout.setSpacing(20)

        self.status_indicator = status_label("● 状态未知", "muted")
        status_layout.addWidget(self.status_indicator)

        self.login_btn = QPushButton("检查登录状态")
        self.login_btn.setObjectName("primary_btn")
        self.login_btn.setMinimumWidth(140)
        self.login_btn.clicked.connect(self.refresh)
        status_layout.addWidget(self.login_btn)

        self.logout_btn = QPushButton("退出登录")
        self.logout_btn.setObjectName("danger_btn")
        self.logout_btn.setMinimumWidth(100)
        self.logout_btn.clicked.connect(self._on_logout)
        status_layout.addWidget(self.logout_btn)

        status_layout.addStretch()

        # 切换到获客采集的按钮
        self.goto_scrape_btn = QPushButton("前往获客采集 →")
        self.goto_scrape_btn.setObjectName("ghost_btn")
        self.goto_scrape_btn.setMinimumWidth(140)
        self.goto_scrape_btn.clicked.connect(self._on_goto_scrape)
        status_layout.addWidget(self.goto_scrape_btn)

        layout.addWidget(status_group)

        # ── 今日统计 ──
        stats_group = QGroupBox("今日统计")
        stats_layout = QHBoxLayout(stats_group)
        stats_layout.setContentsMargins(16, 8, 16, 12)
        stats_layout.setSpacing(32)

        self.stat_today = self._make_stat("今日采集", "0", "blue")
        self.stat_total_ig = self._make_stat("累计 Instagram", "0", "green")
        self.stat_with_contact = self._make_stat("含联系方式", "0", "amber")

        stats_layout.addWidget(self.stat_today[0])
        stats_layout.addWidget(self.stat_total_ig[0])
        stats_layout.addWidget(self.stat_with_contact[0])
        stats_layout.addStretch()

        layout.addWidget(stats_group)

        # ── 最近采集 ──
        leads_group = QGroupBox("最近 Instagram 客户")
        leads_layout = QVBoxLayout(leads_group)
        leads_layout.setContentsMargins(16, 8, 16, 12)

        self.leads_table = QTableWidget()
        self.leads_table.setColumnCount(4)
        self.leads_table.setHorizontalHeaderLabels(["用户名", "名称", "联系方式", "时间"])
        configure_data_table(
            self.leads_table,
            fixed_cols={0: 120},
            stretch_cols=(1, 2),
        )
        self.leads_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.leads_table.verticalHeader().setVisible(False)
        self.leads_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.leads_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.leads_table.setAlternatingRowColors(True)
        self.leads_table.setMinimumHeight(180)

        leads_layout.addWidget(self.leads_table)
        layout.addWidget(leads_group)

        # ── 实时日志 ──
        log_group = QGroupBox("Instagram 实时日志")
        log_layout = QVBoxLayout(log_group)
        log_layout.setContentsMargins(16, 8, 16, 12)

        self.log_area = QTextEdit()
        self.log_area.setObjectName("log_area")
        self.log_area.setReadOnly(True)
        self.log_area.setMinimumHeight(160)
        self.log_area.setPlaceholderText("开始 Instagram 采集后，实时日志将显示在此处...")
        log_layout.addWidget(self.log_area)

        self.clear_log_btn = QPushButton("清空日志")
        self.clear_log_btn.setMinimumWidth(100)
        self.clear_log_btn.clicked.connect(lambda: self.log_area.clear())
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(self.clear_log_btn)
        log_layout.addLayout(btn_row)

        layout.addWidget(log_group, stretch=1)

    def _apply_status(self, text: str, state: str):
        self.status_indicator.setText(text)
        self.status_indicator.setObjectName(f"status_{state}")
        self.status_indicator.style().unpolish(self.status_indicator)
        self.status_indicator.style().polish(self.status_indicator)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._timer.isActive():
            self._timer.start(30000)
        self.refresh()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()

    # ── 日志接收 ──

    def append_log(self, msg: str):
        """接收来自 scrape_page 转发的 Instagram 日志"""
        self.log_area.append(msg)
        scrollbar = self.log_area.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    # ── 刷新 ──

    def refresh(self):
        """刷新所有数据"""
        self._refresh_status()
        self._refresh_stats()
        self._refresh_leads()

    def _refresh_status(self):
        """检查 Instagram 登录状态（通过 instagram_state.json）"""
        from pathlib import Path
        import json, time
        state_file = Path(__file__).parent.parent.parent / "data" / "instagram_state.json"

        if state_file.exists():
            try:
                state = json.loads(state_file.read_text(encoding="utf-8"))
                saved_at = state.get("_saved_at", 0)
                age_hours = (time.time() - saved_at) / 3600
                cookies = state.get("cookies", [])
                if cookies:
                    if age_hours < 72:
                        self._apply_status(f"● 已登录（{age_hours:.0f} 小时前）", "ok")
                    else:
                        self._apply_status(f"● 登录态可能已过期（{age_hours:.0f} 小时前）", "warn")
                    return
            except Exception:
                pass

        self._apply_status("● 未登录（首次使用需手动登录）", "warn")

    def _refresh_stats(self):
        """刷新今日统计"""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            today_str = date.today().isoformat()

            # 今日 Instagram 采集
            cursor.execute(
                "SELECT COUNT(*) as cnt FROM leads WHERE platform='Instagram' AND DATE(created_at)=?",
                (today_str,),
            )
            row = cursor.fetchone()
            today_count = row["cnt"] if row else 0

            # 累计 Instagram
            cursor.execute("SELECT COUNT(*) as cnt FROM leads WHERE platform='Instagram'")
            row = cursor.fetchone()
            total_ig = row["cnt"] if row else 0

            # 含联系方式（非 URL 的 contact）
            cursor.execute(
                """SELECT COUNT(*) as cnt FROM leads 
                   WHERE platform='Instagram' 
                   AND contact IS NOT NULL
                   AND contact != ''
                   AND contact NOT LIKE 'https://www.instagram.com/%'"""
            )
            row = cursor.fetchone()
            with_contact = row["cnt"] if row else 0

            conn.close()

            self.stat_today[1].setText(str(today_count))
            self.stat_total_ig[1].setText(str(total_ig))
            self.stat_with_contact[1].setText(str(with_contact))
        except Exception as e:
            self.append_log(f"[错误] 统计刷新失败: {e}")

    def _refresh_leads(self):
        """刷新最近 Instagram 客户列表"""
        try:
            leads = LeadManager.get_all(platform="Instagram", limit=10)
            self.leads_table.setRowCount(len(leads))

            for i, lead in enumerate(leads):
                # 用户名（从 source_url 提取）
                username = ""
                url = lead.get("source_url", "")
                if "instagram.com/" in url:
                    username = url.split("instagram.com/")[-1].rstrip("/")

                uname = f"@{username}" if username else "—"
                created = str(lead.get("created_at", "") or "").replace("T", " ")[:19]
                set_table_item_with_tooltip(self.leads_table, i, 0, uname)
                set_table_item_with_tooltip(self.leads_table, i, 1, lead.get("name", "") or "—")
                set_table_item_with_tooltip(self.leads_table, i, 2, lead.get("contact", "") or "—")
                set_table_item_with_tooltip(self.leads_table, i, 3, created or "—")

            # 调整行高
            for i in range(len(leads)):
                self.leads_table.setRowHeight(i, 36)

        except Exception as e:
            self.append_log(f"[错误] 客户列表刷新失败: {e}")

    def _on_goto_scrape(self):
        """跳转到获客采集页面并预选 Instagram"""
        if self._switch_to_scrape:
            self._switch_to_scrape()

    def _on_logout(self):
        """退出 Instagram 登录：删除状态文件和 Instagram Cookie"""

        # 0. 检查是否有正在运行的采集任务
        if self._check_scraper_running and self._check_scraper_running():
            QMessageBox.warning(
                self,
                "无法退出登录",
                "当前有采集任务正在运行，请先停止采集后再退出登录。"
            )
            return

        reply = QMessageBox.question(
            self,
            "确认退出登录",
            "退出登录将删除 Instagram 登录态。\n\n"
            "下次使用 Instagram 采集时需要重新手动登录。\n\n"
            "确定要退出登录吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        import sqlite3

        project_root = Path(__file__).parent.parent.parent

        # 1. 删除 instagram_state.json
        state_file = project_root / "data" / "instagram_state.json"
        state_deleted = False
        if state_file.exists():
            try:
                state_file.unlink()
                state_deleted = True
            except Exception as e:
                QMessageBox.warning(self, "退出登录", f"删除登录状态文件失败:\n{e}")

        # 2. 精准清除 Instagram Cookie（不碰 Google 的养号数据）
        cookies_db = project_root / "data" / "browser_profile" / "Default" / "Cookies"
        cookies_cleared = False
        if cookies_db.exists():
            try:
                conn = sqlite3.connect(str(cookies_db))
                cursor = conn.cursor()
                cursor.execute(
                    "DELETE FROM cookies WHERE host_key LIKE '%instagram.com'"
                )
                deleted = cursor.rowcount
                conn.commit()
                conn.close()
                cookies_cleared = True
            except Exception as e:
                self.append_log(f"[警告] Cookie 清除失败（浏览器可能锁定了文件）: {e}")

        # 3. 刷新状态显示
        self._refresh_status()

        # 4. 反馈结果
        if state_deleted and cookies_cleared:
            self.append_log("[系统] ✓ 已退出 Instagram 登录，Cookie 已清除")
        elif state_deleted:
            self.append_log("[系统] ✓ 已退出 Instagram 登录（Cookie 清除失败，但登录态文件已删除）")
        else:
            self.append_log("[系统] ⚠ 退出登录失败")

    # ── 工具 ──

    def _make_stat(self, label, value, accent: str):
        card = QWidget()
        card.setObjectName("stat_card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 16, 20, 16)
        card_layout.setSpacing(4)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        num_lbl = QLabel(value)
        num_lbl.setObjectName(f"stat_{accent}")
        num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        txt_lbl = QLabel(label)
        txt_lbl.setObjectName("stat_label")
        txt_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card_layout.addWidget(num_lbl)
        card_layout.addWidget(txt_lbl)
        return card, num_lbl
