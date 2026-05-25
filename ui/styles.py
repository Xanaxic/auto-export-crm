# 企业级 SaaS 界面主题 — 清晰层级、稳定表单与表格

GLASS_STYLE = """
/* ========== 全局 ========== */
QWidget {
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 13px;
    color: #0f172a;
}

QMainWindow {
    background-color: #f1f5f9;
}

QWidget#main_bg {
    background-color: #f1f5f9;
}

/* 去除默认虚线焦点框 */
QPushButton:focus, QLineEdit:focus, QTextEdit:focus,
QComboBox:focus, QSpinBox:focus, QListWidget:focus {
    outline: none;
}

/* ========== 导航 ========== */
QListWidget#nav_list {
    background-color: #ffffff;
    border: none;
    border-right: 1px solid #e2e8f0;
    padding: 12px 8px;
    outline: none;
}

QListWidget#nav_list::item {
    color: #475569;
    padding: 12px 16px;
    border: none;
    margin: 2px 4px;
    border-radius: 8px;
    font-size: 13px;
}

QListWidget#nav_list::item:hover {
    background-color: #f8fafc;
    color: #0f172a;
}

QListWidget#nav_list::item:selected {
    background-color: #eff6ff;
    color: #2563eb;
    font-weight: 600;
}

QStackedWidget {
    background-color: transparent;
}

/* ========== 页面滚动 ========== */
QScrollArea#page_scroll {
    background: transparent;
    border: none;
}

QScrollArea#page_scroll > QWidget > QWidget {
    background: transparent;
}

/* ========== 标题与提示 ========== */
QLabel#title_label {
    font-size: 22px;
    font-weight: 700;
    color: #0f172a;
    padding: 0;
    margin: 0;
}

QLabel#form_label {
    color: #64748b;
    font-size: 13px;
    font-weight: 500;
    min-height: 20px;
}

/* QFormLayout 左侧标签列 */
QFormLayout QLabel {
    color: #64748b;
    font-size: 13px;
    font-weight: 500;
}

QLabel#hint_label {
    color: #64748b;
    font-size: 12px;
    padding: 4px 2px;
    background: transparent;
}

QLabel#status_ok {
    font-size: 14px;
    font-weight: 600;
    color: #16a34a;
}

QLabel#status_warn {
    font-size: 14px;
    font-weight: 600;
    color: #d97706;
}

QLabel#status_muted {
    font-size: 14px;
    font-weight: 600;
    color: #94a3b8;
}

/* ========== 工具栏 ========== */
QWidget#toolbar {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 4px;
}

/* ========== 统计卡片 ========== */
QWidget#stat_card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    min-width: 140px;
    min-height: 88px;
}

QLabel#stat_number, QLabel#stat_blue {
    font-size: 32px;
    font-weight: 700;
    color: #2563eb;
}

QLabel#stat_green {
    font-size: 32px;
    font-weight: 700;
    color: #16a34a;
}

QLabel#stat_amber {
    font-size: 32px;
    font-weight: 700;
    color: #d97706;
}

QLabel#stat_label {
    font-size: 13px;
    color: #64748b;
    font-weight: 500;
}

/* ========== 按钮 ========== */
QPushButton {
    background-color: #ffffff;
    color: #334155;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 500;
    font-size: 13px;
    min-height: 20px;
}

QPushButton:hover {
    background-color: #f8fafc;
    border-color: #94a3b8;
}

QPushButton:pressed {
    background-color: #f1f5f9;
}

QPushButton#primary_btn {
    background-color: #2563eb;
    color: #ffffff;
    border: 1px solid #1d4ed8;
    font-weight: 600;
}

QPushButton#primary_btn:hover {
    background-color: #1d4ed8;
    border-color: #1e40af;
}

QPushButton#primary_btn:pressed {
    background-color: #1e40af;
}

QPushButton#danger_btn {
    background-color: #ffffff;
    color: #dc2626;
    border: 1px solid #fecaca;
}

QPushButton#danger_btn:hover {
    background-color: #fef2f2;
    border-color: #f87171;
}

QPushButton#success_btn {
    background-color: #16a34a;
    color: #ffffff;
    border: 1px solid #15803d;
    font-weight: 600;
}

QPushButton#success_btn:hover {
    background-color: #15803d;
}

QPushButton#ghost_btn {
    background-color: #ffffff;
    color: #4f46e5;
    border: 1px solid #e2e8f0;
    font-weight: 600;
}

QPushButton#ghost_btn:hover {
    background-color: #eef2ff;
    border-color: #c7d2fe;
}

/* ========== 输入控件 ========== */
QLineEdit, QTextEdit, QComboBox, QSpinBox {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 13px;
    min-height: 18px;
    selection-background-color: #dbeafe;
    selection-color: #0f172a;
}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #3b82f6;
}

QComboBox {
    padding-right: 28px;
    min-width: 100px;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #e2e8f0;
    selection-background-color: #eff6ff;
    selection-color: #1d4ed8;
    border-radius: 6px;
    padding: 4px;
}

QSpinBox {
    padding-right: 28px;
    min-width: 88px;
}

QSpinBox::up-button, QSpinBox::down-button {
    subcontrol-origin: border;
    width: 22px;
    background-color: #f8fafc;
    border: none;
    border-left: 1px solid #e2e8f0;
}

QSpinBox::up-button {
    subcontrol-position: top right;
    height: 50%;
    border-top-right-radius: 5px;
}

QSpinBox::down-button {
    subcontrol-position: bottom right;
    height: 50%;
    border-bottom-right-radius: 5px;
}

QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background-color: #eff6ff;
}

QTextEdit {
    padding: 10px 12px;
    line-height: 1.5;
}

/* ========== 表格 ========== */
QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    color: #0f172a;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    gridline-color: #e2e8f0;
    outline: none;
    selection-background-color: #dbeafe;
    selection-color: #0f172a;
}

QTableWidget::item {
    padding: 8px 12px;
    border: none;
}

QTableWidget::item:selected {
    background-color: #dbeafe;
    color: #0f172a;
}

QHeaderView::section {
    background-color: #f8fafc;
    color: #475569;
    padding: 10px 12px;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    border-right: 1px solid #f1f5f9;
    font-weight: 600;
    font-size: 12px;
}

QHeaderView::section:last {
    border-right: none;
}

/* ========== 分组 ========== */
QGroupBox {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    margin-top: 20px;
    padding-top: 28px;
    font-weight: 600;
    color: #0f172a;
    font-size: 13px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 16px;
    padding: 2px 8px;
    background-color: #ffffff;
    color: #334155;
    font-size: 14px;
    font-weight: 600;
}

/* ========== 复选 / 单选 ========== */
QCheckBox, QRadioButton {
    color: #334155;
    spacing: 8px;
    font-size: 13px;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid #cbd5e1;
    background-color: #ffffff;
}

QCheckBox::indicator:checked {
    background-color: #2563eb;
    border-color: #2563eb;
}

QRadioButton::indicator {
    width: 18px;
    height: 18px;
    border-radius: 9px;
    border: 1px solid #cbd5e1;
    background-color: #ffffff;
}

QRadioButton::indicator:checked {
    background-color: #2563eb;
    border-color: #2563eb;
}

/* ========== 日志区 ========== */
QTextEdit#log_area {
    background-color: #0f172a;
    color: #a7f3d0;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 12px;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 10px 12px;
}

/* ========== 进度条 ========== */
QProgressBar {
    border: none;
    border-radius: 6px;
    background-color: #e2e8f0;
    text-align: center;
    color: #475569;
    height: 24px;
    font-size: 12px;
    font-weight: 600;
}

QProgressBar::chunk {
    background-color: #2563eb;
    border-radius: 6px;
}

/* ========== 滚动条 ========== */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background-color: #cbd5e1;
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background-color: #94a3b8;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px;
}

QScrollBar::handle:horizontal {
    background-color: #cbd5e1;
    border-radius: 4px;
    min-width: 24px;
}

/* ========== 状态栏 ========== */
QStatusBar {
    background-color: #ffffff;
    color: #64748b;
    border-top: 1px solid #e2e8f0;
    font-size: 12px;
    padding: 4px 16px;
}

/* ========== 分割线 ========== */
QFrame[frameShape="4"] {
    color: #e2e8f0;
    max-height: 1px;
}

/* ========== Tab ========== */
QTabWidget::pane {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
}

QTabBar::tab {
    background-color: #f8fafc;
    color: #64748b;
    padding: 10px 20px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    border: 1px solid #e2e8f0;
    border-bottom: none;
    margin-right: 2px;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #2563eb;
    font-weight: 600;
}

/* ========== 菜单 / 对话框 ========== */
QMenu {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 6px;
}

QMenu::item {
    padding: 8px 24px;
    border-radius: 6px;
}

QMenu::item:selected {
    background-color: #eff6ff;
    color: #2563eb;
}

QMessageBox {
    background-color: #ffffff;
}

QMessageBox QPushButton {
    min-width: 80px;
}
"""
