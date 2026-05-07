"""触达记录页面 — 展示触达历史，统计今日/累计"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)
from PyQt6.QtCore import Qt
from core.outreach import OutreachLogger, DailyLimit


class OutreachPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # 统计卡片
        stats_row = QHBoxLayout()
        stats_row.setSpacing(20)

        self.today_card = QLabel("今日已发送\n0")
        self.today_card.setObjectName("stat_card")
        self.today_card.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.today_card.setMinimumSize(160, 80)
        stats_row.addWidget(self.today_card)

        self.total_card = QLabel("累计触达\n0")
        self.total_card.setObjectName("stat_card")
        self.total_card.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.total_card.setMinimumSize(160, 80)
        stats_row.addWidget(self.total_card)

        self.remain_card = QLabel("今日剩余\n50")
        self.remain_card.setObjectName("stat_card")
        self.remain_card.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.remain_card.setMinimumSize(160, 80)
        stats_row.addWidget(self.remain_card)

        stats_row.addStretch()
        layout.addLayout(stats_row)

        # 触达记录表格
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "序号", "客户名称", "联系方式", "平台", "发送模式", "消息预览", "发送时间"
        ])
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 50)
        self.table.setColumnWidth(2, 140)
        self.table.setColumnWidth(3, 80)
        self.table.setColumnWidth(4, 80)
        self.table.setColumnWidth(5, 200)
        self.table.setColumnWidth(6, 150)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        layout.addWidget(self.table)

    def load_data(self):
        logs = OutreachLogger.get_recent(200)
        today_count = DailyLimit.count_today()
        total_count = OutreachLogger.count_all()
        remaining = DailyLimit.remaining()

        self.today_card.setText(f"今日已发送\n{today_count}")
        self.total_card.setText(f"累计触达\n{total_count}")
        remain_color = "color: #ef4444;" if remaining <= 0 else ""
        self.remain_card.setText(f"今日剩余\n{remaining}")

        self.table.setRowCount(len(logs))
        for i, log in enumerate(logs):
            self.table.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            self.table.setItem(i, 1, QTableWidgetItem(log.get("lead_name", "")))
            self.table.setItem(i, 2, QTableWidgetItem(log.get("lead_contact", "")))
            self.table.setItem(i, 3, QTableWidgetItem(log.get("platform", "")))
            mode_display = "全自动" if log.get("mode") == "auto" else "半自动"
            self.table.setItem(i, 4, QTableWidgetItem(mode_display))
            msg = log.get("message", "")
            self.table.setItem(i, 5, QTableWidgetItem(msg[:60] + ("..." if len(msg) > 60 else "")))
            sent_at = str(log.get("sent_at", ""))[:19]
            self.table.setItem(i, 6, QTableWidgetItem(sent_at))

    def refresh(self):
        self.load_data()
