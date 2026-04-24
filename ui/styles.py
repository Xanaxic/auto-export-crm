# 浅色卡片式主题 QSS 样式表
# 设计参考: Clash Verge / Modern Dashboard 风格
# 主色调: 蓝色 #3b82f6 + 浅灰背景 + 白色卡片

LIGHT_STYLE = """
QMainWindow {
    background-color: #f0f2f5;
    color: #1f2937;
}

QWidget {
    background-color: #f0f2f5;
    color: #1f2937;
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif;
    font-size: 13px;
}

/* 左侧导航栏 */
QListWidget#nav_list {
    background-color: #ffffff;
    border: none;
    border-right: 1px solid #e5e7eb;
    padding: 16px 0;
    outline: none;
}

QListWidget#nav_list::item {
    color: #6b7280;
    padding: 14px 22px;
    border: none;
    margin: 3px 10px;
    border-radius: 10px;
    font-size: 14px;
}

QListWidget#nav_list::item:hover {
    background-color: #f3f4f6;
    color: #374151;
}

QListWidget#nav_list::item:selected {
    background-color: #eff6ff;
    color: #3b82f6;
    font-weight: 600;
}

/* 内容页面堆叠器 */
QStackedWidget {
    background-color: transparent;
}

/* 卡片容器 */
QWidget#stat_card {
    background-color: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 14px;
}

/* 标签页 */
QTabWidget::pane {
    border: 1px solid #e5e7eb;
    border-radius: 12px;
    background-color: #ffffff;
    top: -1px;
}

QTabBar::tab {
    background-color: #f9fafb;
    color: #6b7280;
    padding: 10px 24px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    border: 1px solid #e5e7eb;
    border-bottom: none;
    margin-right: 4px;
}

QTabBar::tab:hover {
    background-color: #f3f4f6;
    color: #374151;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #3b82f6;
    border-bottom: 2px solid #3b82f6;
}

/* 按钮 */
QPushButton {
    background-color: #f3f4f6;
    color: #374151;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    padding: 9px 20px;
    font-weight: 500;
    font-size: 13px;
}

QPushButton:hover {
    background-color: #e5e7eb;
    border-color: #d1d5db;
}

QPushButton:pressed {
    background-color: #d1d5db;
}

QPushButton#primary_btn {
    background-color: #3b82f6;
    color: #ffffff;
    border: none;
    font-weight: 600;
    padding: 9px 24px;
}

QPushButton#primary_btn:hover {
    background-color: #2563eb;
}

QPushButton#danger_btn {
    background-color: #fef2f2;
    color: #ef4444;
    border: 1px solid #fecaca;
}

QPushButton#danger_btn:hover {
    background-color: #fee2e2;
}

QPushButton#success_btn {
    background-color: #f0fdf4;
    color: #16a34a;
    border: 1px solid #bbf7d0;
}

QPushButton#success_btn:hover {
    background-color: #dcfce7;
}

/* 输入框 */
QLineEdit, QTextEdit, QComboBox, QSpinBox {
    background-color: #ffffff;
    color: #1f2937;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    selection-background-color: #dbeafe;
    selection-color: #1f2937;
}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #3b82f6;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #1f2937;
    border: 1px solid #e5e7eb;
    selection-background-color: #eff6ff;
    selection-color: #1f2937;
    border-radius: 8px;
    padding: 4px;
}

/* 表格 */
QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f9fafb;
    color: #1f2937;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
    gridline-color: #f3f4f6;
    outline: none;
    selection-background-color: #eff6ff;
}

QTableWidget::item {
    padding: 10px 14px;
    border-bottom: 1px solid #f3f4f6;
}

QTableWidget::item:selected {
    background-color: #eff6ff;
    color: #1f2937;
}

QHeaderView::section {
    background-color: #f9fafb;
    color: #6b7280;
    padding: 12px 14px;
    border: none;
    border-bottom: 2px solid #e5e7eb;
    font-weight: 600;
    font-size: 12px;
}

QHeaderView::section:hover {
    background-color: #f3f4f6;
}

/* 滚动条 */
QScrollBar:vertical {
    background-color: transparent;
    width: 8px;
    border-radius: 4px;
    margin: 4px;
}

QScrollBar::handle:vertical {
    background-color: #d1d5db;
    border-radius: 4px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #9ca3af;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background-color: transparent;
    height: 8px;
    border-radius: 4px;
    margin: 4px;
}

QScrollBar::handle:horizontal {
    background-color: #d1d5db;
    border-radius: 4px;
    min-width: 30px;
}

/* 状态栏 */
QStatusBar {
    background-color: #ffffff;
    color: #6b7280;
    border-top: 1px solid #e5e7eb;
    font-size: 12px;
    padding: 4px 16px;
}

/* 分组框 */
QGroupBox {
    background-color: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
    margin-top: 12px;
    padding-top: 16px;
    padding-bottom: 16px;
    padding-left: 20px;
    padding-right: 20px;
    font-weight: 600;
    color: #1f2937;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 16px;
    padding: 0 8px;
    color: #374151;
    font-size: 14px;
}

/* 标签 */
QLabel {
    color: #374151;
}

QLabel#title_label {
    font-size: 22px;
    font-weight: 700;
    color: #1f2937;
}

QLabel#subtitle_label {
    font-size: 14px;
    color: #6b7280;
}

QLabel#stat_number {
    font-size: 32px;
    font-weight: 700;
    color: #3b82f6;
}

QLabel#stat_label {
    font-size: 12px;
    color: #6b7280;
    font-weight: 500;
}

/* 进度条 */
QProgressBar {
    border: none;
    border-radius: 6px;
    background-color: #e5e7eb;
    text-align: center;
    color: #374151;
    height: 12px;
    font-size: 11px;
}

QProgressBar::chunk {
    background-color: #3b82f6;
    border-radius: 6px;
}

/* 复选框 */
QCheckBox {
    color: #374151;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid #d1d5db;
    background-color: #ffffff;
}

QCheckBox::indicator:checked {
    background-color: #3b82f6;
    border-color: #3b82f6;
}

/* 单选框 */
QRadioButton {
    color: #374151;
    spacing: 8px;
}

QRadioButton::indicator {
    width: 18px;
    height: 18px;
    border-radius: 9px;
    border: 1px solid #d1d5db;
    background-color: #ffffff;
}

QRadioButton::indicator:checked {
    background-color: #3b82f6;
    border-color: #3b82f6;
}

/* 日志输出区域 */
QTextEdit#log_area {
    background-color: #f8fafc;
    color: #166534;
    font-family: "Consolas", "Courier New", "SF Mono", monospace;
    font-size: 12px;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    padding: 8px;
}

/* 分割线 */
QFrame[frameShape="4"] {
    color: #e5e7eb;
}

/* 菜单和下拉菜单 */
QMenu {
    background-color: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    padding: 6px;
}

QMenu::item {
    padding: 8px 24px;
    border-radius: 6px;
    color: #374151;
}

QMenu::item:selected {
    background-color: #eff6ff;
    color: #3b82f6;
}

QMenu::separator {
    height: 1px;
    background-color: #e5e7eb;
    margin: 6px 0;
}

/* 消息框 */
QMessageBox {
    background-color: #ffffff;
}

QMessageBox QPushButton {
    min-width: 80px;
}
"""
