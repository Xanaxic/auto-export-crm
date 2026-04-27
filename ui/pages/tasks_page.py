from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QPushButton,
    QMessageBox, QMenu
)
from PyQt6.QtCore import Qt
from core.database import JobManager


class TasksPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # 标题行
        title_row = QHBoxLayout()
        title_row.addWidget(QLabel("采集任务记录"))
        title_row.addStretch()
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.setObjectName("primary_btn")
        self.refresh_btn.clicked.connect(self.load_data)
        title_row.addWidget(self.refresh_btn)
        layout.addLayout(title_row)

        # 任务表格
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "序号", "关键词", "平台", "目标数量", "实际采集", "状态", "开始时间"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 70)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)
        layout.addWidget(self.table)

        # 统计
        self.stats_label = QLabel("最近 0 条任务")
        layout.addWidget(self.stats_label)

        layout.addStretch()

    def load_data(self):
        jobs = JobManager.get_recent(50)
        self.table.setRowCount(len(jobs))

        for i, job in enumerate(jobs):
            item_id = QTableWidgetItem(str(i + 1))
            item_id.setData(Qt.ItemDataRole.UserRole, job.get("id", 0))
            self.table.setItem(i, 0, item_id)
            self.table.setItem(i, 1, QTableWidgetItem(job.get("keyword", "")))
            self.table.setItem(i, 2, QTableWidgetItem(job.get("platform", "")))
            self.table.setItem(i, 3, QTableWidgetItem(str(job.get("target_count", ""))))
            self.table.setItem(i, 4, QTableWidgetItem(str(job.get("found_count", ""))))
            self.table.setItem(i, 5, QTableWidgetItem(job.get("status", "")))
            self.table.setItem(i, 6, QTableWidgetItem(str(job.get("started_at", ""))))

        self.stats_label.setText(f"最近 {len(jobs)} 条任务")

    def show_context_menu(self, position):
        row = self.table.rowAt(position.y())
        if row < 0:
            return

        menu = QMenu(self)
        delete_action = menu.addAction("删除")
        delete_action.setStyleSheet("color: #ef4444;")

        action = menu.exec(self.table.viewport().mapToGlobal(position))
        if action == delete_action:
            self.delete_task(row)

    def delete_task(self, row):
        job_id = int(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole))
        keyword = self.table.item(row, 1).text()
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除任务 \"{keyword}\" 吗？\n此操作不可恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            JobManager.delete(job_id)
            self.load_data()
            QMessageBox.information(self, "已删除", "任务已删除")

    def refresh(self):
        self.load_data()
