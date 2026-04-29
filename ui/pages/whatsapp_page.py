"""
WhatsApp 监控面板 — 今日统计、最近客户、实时日志
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGroupBox, QTextEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame
)
from PyQt6.QtCore import Qt, QTimer
from core.database import LeadManager, get_connection
from datetime import date


class WhatsAppPage(QWidget):
    """WhatsApp 专用监控页面"""

    # 类级别的日志回调，供 scrape_page 转发 WhatsApp 日志
    _log_handler = None

    @classmethod
    def set_log_handler(cls, handler):
        cls._log_handler = handler

    @classmethod
    def emit_log(cls, msg: str):
        if cls._log_handler:
            cls._log_handler(msg)

    def __init__(self, switch_to_scrape_callback=None):
        super().__init__()
        self._switch_to_scrape = switch_to_scrape_callback
        self.setup_ui()
        # 注册为全局日志接收者
        WhatsAppPage.set_log_handler(self.append_log)
        # 每 30 秒自动刷新统计
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(30000)

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # ── 状态卡片 ──
        status_group = QGroupBox("WhatsApp 采集状态")
        status_layout = QHBoxLayout(status_group)
        status_layout.setSpacing(20)

        self.status_indicator = QLabel("● 就绪 — 通过 Google 搜索发现 WhatsApp 联系方式")
        self.status_indicator.setStyleSheet(
            "font-size: 16px; font-weight: 600; color: #22c55e;"
        )
        status_layout.addWidget(self.status_indicator)

        self.refresh_btn = QPushButton("刷新统计")
        self.refresh_btn.setObjectName("primary_btn")
        self.refresh_btn.setMinimumWidth(140)
        self.refresh_btn.clicked.connect(self.refresh)
        status_layout.addWidget(self.refresh_btn)

        status_layout.addStretch()

        # 切换到获客采集的按钮
        self.goto_scrape_btn = QPushButton("→ 前往获客采集")
        self.goto_scrape_btn.setMinimumWidth(150)
        self.goto_scrape_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(255,255,255,0.50);
                border: 1px solid rgba(255,255,255,0.70);
                border-radius: 10px;
                padding: 10px 18px;
                font-size: 15px;
                font-weight: 600;
                color: #6366f1;
            }
            QPushButton:hover {
                background-color: rgba(99,102,241,0.10);
            }
        """)
        self.goto_scrape_btn.clicked.connect(self._on_goto_scrape)
        status_layout.addWidget(self.goto_scrape_btn)

        layout.addWidget(status_group)

        # ── 今日统计 ──
        stats_group = QGroupBox("今日统计")
        stats_layout = QHBoxLayout(stats_group)
        stats_layout.setSpacing(32)

        self.stat_today = self._make_stat("今日采集", "0", "#3b82f6")
        self.stat_total_wa = self._make_stat("累计 WhatsApp", "0", "#22c55e")
        self.stat_with_group = self._make_stat("含群链接", "0", "#f59e0b")

        stats_layout.addWidget(self.stat_today[0])
        stats_layout.addWidget(self.stat_total_wa[0])
        stats_layout.addWidget(self.stat_with_group[0])
        stats_layout.addStretch()

        layout.addWidget(stats_group)

        # ── 最近采集 ──
        leads_group = QGroupBox("最近 WhatsApp 客户")
        leads_layout = QVBoxLayout(leads_group)

        self.leads_table = QTableWidget()
        self.leads_table.setColumnCount(4)
        self.leads_table.setHorizontalHeaderLabels(["名称", "联系方式", "类型", "时间"])
        self.leads_table.horizontalHeader().setStretchLastSection(True)
        self.leads_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.leads_table.verticalHeader().setVisible(False)
        self.leads_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.leads_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.leads_table.setAlternatingRowColors(True)
        self.leads_table.setMinimumHeight(180)

        leads_layout.addWidget(self.leads_table)
        layout.addWidget(leads_group)

        # ── 实时日志 ──
        log_group = QGroupBox("WhatsApp 实时日志")
        log_layout = QVBoxLayout(log_group)

        self.log_area = QTextEdit()
        self.log_area.setObjectName("log_area")
        self.log_area.setReadOnly(True)
        self.log_area.setMinimumHeight(160)
        self.log_area.setPlaceholderText(
            "开始 WhatsApp 采集后，实时日志将显示在此处..."
        )
        log_layout.addWidget(self.log_area)

        self.clear_log_btn = QPushButton("清空日志")
        self.clear_log_btn.setMinimumWidth(100)
        self.clear_log_btn.clicked.connect(lambda: self.log_area.clear())
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(self.clear_log_btn)
        log_layout.addLayout(btn_row)

        layout.addWidget(log_group)

    # ── 日志接收 ──

    def append_log(self, msg: str):
        """接收来自 scrape_page 转发的 WhatsApp 日志"""
        self.log_area.append(msg)
        scrollbar = self.log_area.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    # ── 刷新 ──

    def refresh(self):
        """刷新所有数据"""
        self._refresh_stats()
        self._refresh_leads()

    def _refresh_stats(self):
        """刷新今日统计"""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            today_str = date.today().isoformat()

            # 今日 WhatsApp 采集
            cursor.execute(
                "SELECT COUNT(*) as cnt FROM leads "
                "WHERE platform='WhatsApp' AND DATE(created_at)=?",
                (today_str,),
            )
            row = cursor.fetchone()
            today_count = row["cnt"] if row else 0

            # 累计 WhatsApp
            cursor.execute(
                "SELECT COUNT(*) as cnt FROM leads WHERE platform='WhatsApp'"
            )
            row = cursor.fetchone()
            total_wa = row["cnt"] if row else 0

            # 含群链接
            cursor.execute(
                "SELECT COUNT(*) as cnt FROM leads "
                "WHERE platform='WhatsApp' AND contact LIKE '%chat.whatsapp.com%'"
            )
            row = cursor.fetchone()
            with_group = row["cnt"] if row else 0

            conn.close()

            self.stat_today[1].setText(str(today_count))
            self.stat_total_wa[1].setText(str(total_wa))
            self.stat_with_group[1].setText(str(with_group))
        except Exception:
            pass

    def _refresh_leads(self):
        """刷新最近 WhatsApp 客户列表"""
        try:
            leads = LeadManager.get_all(platform="WhatsApp", limit=10)
            self.leads_table.setRowCount(len(leads))

            for i, lead in enumerate(leads):
                # 名称
                self.leads_table.setItem(
                    i, 0, QTableWidgetItem(lead.get("name", "")[:40])
                )

                # 联系方式
                contact = lead.get("contact", "")
                self.leads_table.setItem(
                    i, 1, QTableWidgetItem(contact[:50])
                )

                # 类型判断：群链接 / wa.me / 电话
                if "chat.whatsapp.com" in contact:
                    ctype = "📱 群链接"
                elif "wa.me" in contact:
                    ctype = "🔗 wa.me"
                elif contact.startswith("+"):
                    ctype = "📞 电话"
                elif contact.startswith("http"):
                    ctype = "🌐 网页"
                else:
                    ctype = "📋 其他"
                self.leads_table.setItem(i, 2, QTableWidgetItem(ctype))

                # 时间
                self.leads_table.setItem(
                    i, 3,
                    QTableWidgetItem(
                        lead.get("created_at", "")[:16].replace("T", " ")
                    ),
                )

            # 调整行高
            for i in range(len(leads)):
                self.leads_table.setRowHeight(i, 36)

        except Exception:
            pass

    def _on_goto_scrape(self):
        """跳转到获客采集页面并预选 WhatsApp"""
        if self._switch_to_scrape:
            self._switch_to_scrape()

    # ── 工具 ──

    def _make_stat(self, label, value, color):
        """创建统计卡片"""
        card = QWidget()
        card.setObjectName("stat_card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 20, 24, 20)
        card_layout.setSpacing(8)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        num_lbl = QLabel(value)
        num_lbl.setObjectName("stat_number")
        num_lbl.setStyleSheet(f"color: {color};")
        num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        txt_lbl = QLabel(label)
        txt_lbl.setObjectName("stat_label")
        txt_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card_layout.addWidget(num_lbl)
        card_layout.addWidget(txt_lbl)
        return card, num_lbl
