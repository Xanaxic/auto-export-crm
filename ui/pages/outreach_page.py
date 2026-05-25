"""触达记录页面 — 展示触达历史，统计今日/累计"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)
from PyQt6.QtCore import Qt
from core.outreach import OutreachLogger, DailyLimit
from ui.widgets import configure_data_table, set_table_item_with_tooltip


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
        configure_data_table(
            self.table,
            fixed_cols={0: 50, 3: 80, 4: 80},
            stretch_cols=(1, 2, 5),
            min_col_widths={6: 150},
        )
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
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
        self.remain_card.setStyleSheet(remain_color)
        self.remain_card.setText(f"今日剩余\n{remaining}")

        self.table.setRowCount(len(logs))
        for i, log in enumerate(logs):
            set_table_item_with_tooltip(self.table, i, 0, str(i + 1))
            set_table_item_with_tooltip(self.table, i, 1, log.get("lead_name", ""))
            set_table_item_with_tooltip(self.table, i, 2, log.get("lead_contact", ""))
            set_table_item_with_tooltip(self.table, i, 3, log.get("platform", ""))
            mode_display = "全自动" if log.get("mode") == "auto" else "半自动"
            set_table_item_with_tooltip(self.table, i, 4, mode_display)
            msg = log.get("message", "")
            preview = msg[:60] + ("..." if len(msg) > 60 else "")
            set_table_item_with_tooltip(self.table, i, 5, preview)
            sent_at = str(log.get("sent_at", ""))[:19]
            set_table_item_with_tooltip(self.table, i, 6, sent_at)

    def refresh(self):
        self.load_data()
