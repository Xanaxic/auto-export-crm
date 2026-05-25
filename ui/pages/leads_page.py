from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QMenu, QAbstractItemView, QSizePolicy,
)
from PyQt6.QtCore import Qt
from core.database import LeadManager
from ui.outreach_dialog import OutreachDialog
from ui.widgets import toolbar_widget, configure_data_table, set_table_item_with_tooltip, form_label

# 状态映射：中文显示 <-> 英文存储
STATUS_MAP = {
    "新客户": "new",
    "已验证": "qualified",
    "已联系": "contacted",
    "已回复": "replied",
    "已报价": "quoted",
    "成交": "won",
    "丢失": "lost",
}
STATUS_DISPLAY = {v: k for k, v in STATUS_MAP.items()}


class LeadsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(0, 0, 0, 0)

        # 筛选栏
        filter_bar = toolbar_widget()
        filter_row = QHBoxLayout(filter_bar)
        filter_row.setContentsMargins(12, 10, 12, 10)
        filter_row.setSpacing(12)

        filter_row.addWidget(form_label("状态", 48))
        self.status_filter = QComboBox()
        self.status_filter.setMinimumWidth(110)
        self.status_filter.addItems(["全部"] + list(STATUS_MAP.keys()))
        self.status_filter.currentTextChanged.connect(self.load_data)
        filter_row.addWidget(self.status_filter)

        filter_row.addWidget(form_label("平台", 48))
        self.platform_filter = QComboBox()
        self.platform_filter.setMinimumWidth(120)
        self.platform_filter.addItems([
            "全部", "Google", "Google Maps", "Alibaba", "MadeInChina",
            "TradeKey", "1688", "Instagram", "WhatsApp",
        ])
        self.platform_filter.currentTextChanged.connect(self.load_data)
        filter_row.addWidget(self.platform_filter)

        filter_row.addWidget(form_label("关键词", 56))
        self.keyword_filter = QLineEdit()
        self.keyword_filter.setPlaceholderText("搜索名称、联系方式、关键词…")
        self.keyword_filter.setMinimumWidth(200)
        self.keyword_filter.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.keyword_filter.returnPressed.connect(self.load_data)
        filter_row.addWidget(self.keyword_filter, stretch=1)

        self.search_btn = QPushButton("搜索")
        self.search_btn.setObjectName("primary_btn")
        self.search_btn.setFixedWidth(80)
        self.search_btn.clicked.connect(self.load_data)
        filter_row.addWidget(self.search_btn)
        layout.addWidget(filter_bar)

        # 操作按钮
        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        self.outreach_btn = QPushButton("发送私信")
        self.outreach_btn.setObjectName("primary_btn")
        self.outreach_btn.clicked.connect(self.open_outreach_dialog)
        action_row.addWidget(self.outreach_btn)
        self.export_btn = QPushButton("导出 Excel")
        self.export_btn.clicked.connect(self.export_excel)
        action_row.addWidget(self.export_btn)
        action_row.addStretch()
        layout.addLayout(action_row)

        # 客户列表
        self.table = QTableWidget()
        self.table.setColumnCount(10)
        self.table.setHorizontalHeaderLabels([
            "序号", "名称", "平台", "联系方式", "国家", "关键词", "状态", "质量", "评分", "创建时间"
        ])
        configure_data_table(
            self.table,
            fixed_cols={0: 52, 2: 80, 4: 72, 6: 72, 7: 56, 8: 52},
            stretch_cols=(1, 3, 5),
            min_col_widths={9: 150},
        )
        self.table.horizontalHeader().setSectionResizeMode(9, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)
        layout.addWidget(self.table, stretch=1)

        self.stats_label = QLabel("共 0 条记录")
        self.stats_label.setObjectName("hint_label")
        layout.addWidget(self.stats_label)

    def load_data(self):
        status = self.status_filter.currentText()
        platform = self.platform_filter.currentText()
        keyword = self.keyword_filter.text().strip()

        if status == "全部":
            status = None
        else:
            status = STATUS_MAP.get(status, status)
        if platform == "全部":
            platform = None
        if not keyword:
            keyword = None

        leads = LeadManager.get_all(status=status, platform=platform, keyword=keyword)

        self.table.setRowCount(len(leads))
        for i, lead in enumerate(leads):
            item_id = QTableWidgetItem(str(i + 1))
            item_id.setData(Qt.ItemDataRole.UserRole, lead.get("id", 0))
            item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 0, item_id)

            created = str(lead.get("created_at", "") or "")
            if "T" in created:
                created = created.replace("T", " ")[:19]

            set_table_item_with_tooltip(self.table, i, 1, lead.get("name", "") or "—")
            set_table_item_with_tooltip(self.table, i, 2, lead.get("platform", "") or "—")
            set_table_item_with_tooltip(self.table, i, 3, lead.get("contact", "") or "—")
            set_table_item_with_tooltip(self.table, i, 4, lead.get("country", "") or "—")
            set_table_item_with_tooltip(self.table, i, 5, lead.get("keyword", "") or "—")
            raw_status = lead.get("status", "")
            display_status = STATUS_DISPLAY.get(raw_status, raw_status) or "—"
            set_table_item_with_tooltip(self.table, i, 6, display_status)

            quality = lead.get("quality", "") or ""
            quality_map = {"high": "🟢", "medium": "🟡", "low": "🔴"}
            set_table_item_with_tooltip(self.table, i, 7, quality_map.get(quality, "—"))

            score = lead.get("score", 0) or 0
            set_table_item_with_tooltip(self.table, i, 8, str(score))

            set_table_item_with_tooltip(self.table, i, 9, created or "—")

        self.stats_label.setText(f"共 {len(leads)} 条记录")

    def show_context_menu(self, position):
        # 获取当前选中的行（去重排序）
        selected_rows = sorted(set(idx.row() for idx in self.table.selectedIndexes()))

        # 如果没有预选中行，尝试用点击位置获取当前行
        if not selected_rows:
            row = self.table.rowAt(position.y())
            if row < 0:
                return
            selected_rows = [row]

        menu = QMenu(self)
        single_row_actions = {}

        # 单条操作只在仅选中一行时显示
        if len(selected_rows) == 1:
            row = selected_rows[0]
            copy_action = menu.addAction("复制联系方式")
            copy_msg_action = menu.addAction("复制私信消息")
            menu.addSeparator()
            status_menu = menu.addMenu("更新状态")
            for cn, en in STATUS_MAP.items():
                action = status_menu.addAction(cn)
                action.triggered.connect(lambda checked, st=en, r=row: self.update_status(r, st))
            menu.addSeparator()
            delete_action = menu.addAction("🗑 删除")
            single_row_actions = {
                "copy": copy_action,
                "copy_msg": copy_msg_action,
                "delete": delete_action,
            }

        # 批量删除
        batch_delete_action = menu.addAction(f"🗑 批量删除 ({len(selected_rows)} 条)")

        action = menu.exec(self.table.viewport().mapToGlobal(position))
        if action == single_row_actions.get("copy"):
            contact = self.table.item(selected_rows[0], 3).text()
            from PyQt6.QtWidgets import QApplication
            QApplication.clipboard().setText(contact)
        elif action == single_row_actions.get("copy_msg"):
            name = self.table.item(selected_rows[0], 1).text() or "朋友"
            msg = f"Hi {name}, we are a professional car export company from China. Would you be interested in our catalog?"
            from PyQt6.QtWidgets import QApplication
            QApplication.clipboard().setText(msg)
        elif action == single_row_actions.get("delete"):
            self.delete_lead(selected_rows[0])
        elif action == batch_delete_action:
            self.batch_delete_leads(selected_rows)

    def delete_lead(self, row):
        item = self.table.item(row, 0)
        if item is None:
            return
        lead_id = int(item.data(Qt.ItemDataRole.UserRole))
        name = self.table.item(row, 1).text() if self.table.item(row, 1) else ""
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除客户 \"{name}\" 吗？\n此操作不可恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            LeadManager.delete(lead_id)
            self.load_data()
            QMessageBox.information(self, "已删除", "客户已删除")

    def batch_delete_leads(self, rows):
        lead_ids = []
        for row in rows:
            item = self.table.item(row, 0)
            if item:
                lead_ids.append(int(item.data(Qt.ItemDataRole.UserRole)))
        if not lead_ids:
            return

        reply = QMessageBox.question(
            self,
            "确认批量删除",
            f"确定要删除选中的 {len(lead_ids)} 个客户吗？\n此操作不可恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            for lid in lead_ids:
                LeadManager.delete(lid)
            self.load_data()
            QMessageBox.information(self, "已删除", f"已删除 {len(lead_ids)} 个客户")

    def update_status(self, row, status):
        item = self.table.item(row, 0)
        if item is None:
            return
        lead_id = int(item.data(Qt.ItemDataRole.UserRole))
        try:
            if not LeadManager.update_status(lead_id, status):
                QMessageBox.warning(self, "更新失败", "客户不存在或状态无效")
                return
            self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "更新失败", f"状态更新失败: {e}")

    def open_outreach_dialog(self):
        """打开触达对话框：选中客户 → 选模板 → 生成消息 → 复制并记录"""
        selected_rows = sorted(set(idx.row() for idx in self.table.selectedIndexes()))
        if not selected_rows:
            QMessageBox.information(self, "提示", "请先在表格中选择要触达的客户（可多选）")
            return

        leads = []
        for row in selected_rows:
            item = self.table.item(row, 0)
            if item is None:
                continue
            lead_id = int(item.data(Qt.ItemDataRole.UserRole))
            leads.append({
                "id": lead_id,
                "name": self.table.item(row, 1).text() if self.table.item(row, 1) else "",
                "platform": self.table.item(row, 2).text() if self.table.item(row, 2) else "",
                "contact": self.table.item(row, 3).text() if self.table.item(row, 3) else "",
                "country": self.table.item(row, 4).text() if self.table.item(row, 4) else "",
                "keyword": self.table.item(row, 5).text() if self.table.item(row, 5) else "",
            })

        dialog = OutreachDialog(leads, parent=self)
        dialog.exec()

    def export_excel(self):
        try:
            import pandas as pd
            from pathlib import Path
            leads = LeadManager.get_all(limit=10000)
            if not leads:
                QMessageBox.information(self, "提示", "暂无数据可导出")
                return
            df = pd.DataFrame(leads)
            path = Path.home() / "Desktop" / "leads_export.xlsx"
            df.to_excel(path, index=False)
            QMessageBox.information(self, "成功", f"已导出到: {path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"导出失败: {e}")

    def refresh(self):
        self.load_data()
