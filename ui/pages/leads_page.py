from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QMenu, QAbstractItemView
)
from PyQt6.QtCore import Qt
from core.database import LeadManager
from ui.outreach_dialog import OutreachDialog

# 状态映射：中文显示 <-> 英文存储
STATUS_MAP = {
    "新客户": "new",
    "已联系": "contacted",
    "已报价": "quoted",
    "无效": "dead",
}
STATUS_DISPLAY = {v: k for k, v in STATUS_MAP.items()}


class LeadsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # 筛选栏
        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("状态筛选:"))
        self.status_filter = QComboBox()
        self.status_filter.addItems(["全部"] + list(STATUS_MAP.keys()))
        self.status_filter.currentTextChanged.connect(self.load_data)
        filter_row.addWidget(self.status_filter)

        filter_row.addWidget(QLabel("平台筛选:"))
        self.platform_filter = QComboBox()
        self.platform_filter.addItems(["全部", "Google", "Instagram", "WhatsApp"])
        self.platform_filter.currentTextChanged.connect(self.load_data)
        filter_row.addWidget(self.platform_filter)

        filter_row.addWidget(QLabel("关键词:"))
        self.keyword_filter = QLineEdit()
        self.keyword_filter.setPlaceholderText("输入关键词搜索...")
        self.keyword_filter.returnPressed.connect(self.load_data)
        filter_row.addWidget(self.keyword_filter)

        self.search_btn = QPushButton("搜索")
        self.search_btn.setObjectName("primary_btn")
        self.search_btn.clicked.connect(self.load_data)
        filter_row.addWidget(self.search_btn)
        filter_row.addStretch()
        layout.addLayout(filter_row)

        # 操作按钮
        action_row = QHBoxLayout()
        self.outreach_btn = QPushButton("💬 发送私信")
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
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "序号", "名称", "平台", "联系方式", "国家", "关键词", "状态", "创建时间"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 60)
        self.table.setColumnWidth(3, 180)
        self.table.setColumnWidth(6, 80)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)
        layout.addWidget(self.table)

        # 统计栏
        self.stats_label = QLabel("共 0 条记录")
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
            self.table.setItem(i, 0, item_id)
            self.table.setItem(i, 1, QTableWidgetItem(lead.get("name", "")))
            self.table.setItem(i, 2, QTableWidgetItem(lead.get("platform", "")))
            self.table.setItem(i, 3, QTableWidgetItem(lead.get("contact", "")))
            self.table.setItem(i, 4, QTableWidgetItem(lead.get("country", "")))
            self.table.setItem(i, 5, QTableWidgetItem(lead.get("keyword", "")))
            raw_status = lead.get("status", "")
            display_status = STATUS_DISPLAY.get(raw_status, raw_status)
            self.table.setItem(i, 6, QTableWidgetItem(display_status))
            self.table.setItem(i, 7, QTableWidgetItem(str(lead.get("created_at", ""))))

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
        LeadManager.update_status(lead_id, status)
        self.load_data()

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
