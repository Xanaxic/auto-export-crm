"""数据分析页面 — 平台效率、关键词排行、每日趋势。"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QGroupBox, QTableWidget, QTableWidgetItem, QHeaderView,
)
from PyQt6.QtCore import Qt
from core.analytics import Analytics
from ui.widgets import configure_data_table, set_table_item_with_tooltip


class AnalyticsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(0, 0, 0, 0)

        # 本周摘要
        summary_group = QGroupBox("本周摘要")
        summary_layout = QHBoxLayout(summary_group)
        summary_layout.setContentsMargins(16, 8, 16, 12)
        summary_layout.setSpacing(32)
        self.card_this_week = self._stat_card("本周采集", "0", "#2563eb")
        self.card_last_week = self._stat_card("上周采集", "0", "#64748b")
        self.card_growth = self._stat_card("增长率", "0%", "#16a34a")
        summary_layout.addWidget(self.card_this_week[0])
        summary_layout.addWidget(self.card_last_week[0])
        summary_layout.addWidget(self.card_growth[0])
        summary_layout.addStretch()
        layout.addWidget(summary_group)

        # 平台效率
        platform_group = QGroupBox("平台效率")
        platform_layout = QVBoxLayout(platform_group)
        platform_layout.setContentsMargins(16, 8, 16, 12)
        self.platform_table = QTableWidget()
        self.platform_table.setColumnCount(6)
        self.platform_table.setHorizontalHeaderLabels([
            "平台", "总获客", "有联系方式", "联系率%", "已成交", "转化率%"
        ])
        configure_data_table(
            self.platform_table,
            fixed_cols={0: 120, 1: 80, 2: 100, 3: 80, 4: 80, 5: 80},
            stretch_cols=(),
        )
        self.platform_table.verticalHeader().setVisible(False)
        self.platform_table.setMaximumHeight(220)
        platform_layout.addWidget(self.platform_table)
        layout.addWidget(platform_group)

        # 关键词排行
        keyword_group = QGroupBox("关键词排行 Top 15")
        keyword_layout = QVBoxLayout(keyword_group)
        keyword_layout.setContentsMargins(16, 8, 16, 12)
        self.keyword_table = QTableWidget()
        self.keyword_table.setColumnCount(4)
        self.keyword_table.setHorizontalHeaderLabels([
            "关键词", "总获客", "高质量", "高质量率%"
        ])
        configure_data_table(
            self.keyword_table,
            fixed_cols={1: 80, 2: 80, 3: 90},
            stretch_cols=(0,),
        )
        self.keyword_table.verticalHeader().setVisible(False)
        keyword_layout.addWidget(self.keyword_table)
        layout.addWidget(keyword_group, stretch=1)

        # 每日趋势（简单文本柱状图）
        trend_group = QGroupBox("最近 14 天采集趋势")
        trend_layout = QVBoxLayout(trend_group)
        trend_layout.setContentsMargins(16, 8, 16, 12)
        self.trend_label = QLabel("")
        self.trend_label.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        self.trend_label.setWordWrap(True)
        trend_layout.addWidget(self.trend_label)
        layout.addWidget(trend_group)

    def refresh(self):
        self._load_summary()
        self._load_platform_stats()
        self._load_keyword_stats()
        self._load_trend()

    def _load_summary(self):
        try:
            s = Analytics.weekly_summary()
            self.card_this_week[1].setText(str(s["this_week"]))
            self.card_last_week[1].setText(str(s["last_week"]))
            g = s["growth_pct"]
            color = "#16a34a" if g >= 0 else "#ef4444"
            self.card_growth[1].setText(f"{g:+.1f}%")
            self.card_growth[1].setStyleSheet(f"color: {color}; font-size: 28px; font-weight: 700;")
        except Exception:
            pass

    def _load_platform_stats(self):
        try:
            rows = Analytics.stats_by_platform()
            self.platform_table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                set_table_item_with_tooltip(self.platform_table, i, 0, r["platform"])
                set_table_item_with_tooltip(self.platform_table, i, 1, str(r["total"]))
                set_table_item_with_tooltip(self.platform_table, i, 2, str(r["with_contact"]))
                set_table_item_with_tooltip(self.platform_table, i, 3, f"{r['contact_rate']}")
                set_table_item_with_tooltip(self.platform_table, i, 4, str(r["won"]))
                set_table_item_with_tooltip(self.platform_table, i, 5, f"{r['conversion_pct']}")
        except Exception:
            pass

    def _load_keyword_stats(self):
        try:
            rows = Analytics.stats_by_keyword(limit=15)
            self.keyword_table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                set_table_item_with_tooltip(self.keyword_table, i, 0, r["keyword"])
                set_table_item_with_tooltip(self.keyword_table, i, 1, str(r["total"]))
                set_table_item_with_tooltip(self.keyword_table, i, 2, str(r["high_quality"]))
                set_table_item_with_tooltip(self.keyword_table, i, 3, f"{r['quality_rate']}")
        except Exception:
            pass

    def _load_trend(self):
        try:
            rows = Analytics.daily_acquisition(days=14)
            if not rows:
                self.trend_label.setText("暂无数据")
                return
            max_count = max(r["count"] for r in rows) or 1
            lines = []
            for r in rows:
                bar_len = int(r["count"] / max_count * 30)
                bar = "█" * bar_len
                lines.append(f"{r['day'][5:]}  {bar} {r['count']}")
            self.trend_label.setText("\n".join(lines))
        except Exception:
            self.trend_label.setText("加载失败")

    def _stat_card(self, label: str, value: str, color: str):
        card = QWidget()
        card.setObjectName("stat_card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(4)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        num = QLabel(value)
        num.setStyleSheet(f"color: {color}; font-size: 28px; font-weight: 700;")
        num.setAlignment(Qt.AlignmentFlag.AlignCenter)
        txt = QLabel(label)
        txt.setObjectName("stat_label")
        txt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(num)
        lay.addWidget(txt)
        return card, num
