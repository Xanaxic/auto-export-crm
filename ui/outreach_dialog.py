"""触达对话框 — 选择模板、预览消息、复制到剪贴板并记录日志"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTextEdit, QMessageBox, QGroupBox,
    QApplication,
)
from core.outreach import TemplateEngine, DailyLimit, OutreachLogger


class OutreachDialog(QDialog):
    def __init__(self, leads: list, parent=None):
        super().__init__(parent)
        self.leads = leads
        self.templates = TemplateEngine.load_all()
        self.setup_ui()
        self._render_preview()

    def setup_ui(self):
        lead = self.leads[0]
        self.setWindowTitle(f"发送私信 — {lead.get('name', '朋友')}")
        self.setMinimumSize(560, 520)
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        # ── 客户信息 ──
        info_group = QGroupBox("客户信息")
        info_layout = QVBoxLayout(info_group)
        info_layout.setSpacing(6)
        info_layout.addWidget(QLabel(f"名称：{lead.get('name', '')}"))
        info_layout.addWidget(QLabel(f"平台：{lead.get('platform', '')}"))
        info_layout.addWidget(QLabel(f"联系方式：{lead.get('contact', '')}"))
        if lead.get("country"):
            info_layout.addWidget(QLabel(f"国家：{lead['country']}"))
        if len(self.leads) > 1:
            info_layout.addWidget(QLabel(f"▸ 共选中 {len(self.leads)} 个客户"))
        layout.addWidget(info_group)

        # ── 话术选择 ──
        tmpl_row = QHBoxLayout()
        tmpl_row.addWidget(QLabel("话术模板："))
        self.tmpl_combo = QComboBox()
        for t in self.templates:
            self.tmpl_combo.addItem(f"{t['name']}", t["content"])
        if not self.templates:
            self.tmpl_combo.addItem("（无模板，请先在系统设置中配置）", "")
        self.tmpl_combo.currentIndexChanged.connect(self._render_preview)
        tmpl_row.addWidget(self.tmpl_combo, stretch=1)
        layout.addLayout(tmpl_row)

        # ── 消息预览 ──
        layout.addWidget(QLabel("消息预览（可编辑）："))
        self.msg_text = QTextEdit()
        self.msg_text.setMinimumHeight(130)
        layout.addWidget(self.msg_text)

        # ── 限额提示 ──
        today_count = DailyLimit.count_today()
        remaining = DailyLimit.remaining()
        limit = today_count + remaining
        limit_color = "#ef4444" if remaining <= 0 else ("#f59e0b" if remaining < 10 else "#888")
        self.limit_label = QLabel(
            f"今日触达：{today_count} / {limit}  |  剩余：{remaining} 次"
        )
        self.limit_label.setStyleSheet(f"color: {limit_color}; font-size: 13px;")
        layout.addWidget(self.limit_label)

        # ── 按钮 ──
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.copy_btn = QPushButton("📋 仅复制")
        self.copy_btn.setObjectName("primary_btn")
        self.copy_btn.clicked.connect(self._copy_only)
        btn_row.addWidget(self.copy_btn)

        self.copy_log_btn = QPushButton("📋 复制并记录")
        self.copy_log_btn.setObjectName("success_btn")
        self.copy_log_btn.clicked.connect(self._copy_and_log)
        if remaining <= 0:
            self.copy_log_btn.setEnabled(False)
            self.copy_log_btn.setText("已达今日上限")
        elif len(self.leads) > remaining:
            self.copy_log_btn.setEnabled(False)
            self.copy_log_btn.setText(f"超出剩余 {remaining} 次")
        btn_row.addWidget(self.copy_log_btn)

        layout.addLayout(btn_row)

    def _render_preview(self):
        tmpl = self.tmpl_combo.currentData()
        if not tmpl:
            return
        lead = self.leads[0]
        msg = TemplateEngine.render(tmpl, lead)
        self.msg_text.setPlainText(msg)

    def _get_message(self) -> str:
        return self.msg_text.toPlainText().strip()

    def _copy_only(self):
        msg = self._get_message()
        if not msg:
            QMessageBox.warning(self, "提示", "消息内容为空")
            return
        QApplication.clipboard().setText(msg)
        QMessageBox.information(self, "已复制", "消息已复制到剪贴板\n请在聊天窗口中粘贴发送")

    def _copy_and_log(self):
        msg = self._get_message()
        if not msg:
            QMessageBox.warning(self, "提示", "消息内容为空")
            return

        remaining = DailyLimit.remaining()
        if len(self.leads) > remaining:
            QMessageBox.warning(
                self, "超出限额",
                f"选中 {len(self.leads)} 个客户，但今日仅剩余 {remaining} 次触达\n请减少选择或等待明天"
            )
            return

        QApplication.clipboard().setText(msg)
        count = 0
        for lead in self.leads:
            try:
                OutreachLogger.log(
                    lead_id=lead["id"],
                    platform=lead["platform"],
                    message=msg,
                    mode="semi",
                    status="sent",
                )
                count += 1
            except Exception as e:
                print(f"[触达] 日志记录失败 (lead_id={lead.get('id')}): {e}")

        QMessageBox.information(
            self, "完成",
            f"消息已复制到剪贴板 ✓\n已记录 {count} 条触达日志"
        )
        self.accept()
