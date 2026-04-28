# 毛玻璃 (Glassmorphism) 主题 QSS 样式表
# 设计灵感: macOS / iOS 控制中心 / Linear 风格
# 主色调: 蓝紫渐变 #3b82f6 → #6366f1 + 半透明白卡片 + 柔和渐变背景

GLASS_STYLE = """
/* ========== 全局基础 ========== */
QWidget {
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif;
    font-size: 15px;
    color: #1e293b;
}

QMainWindow {
    background-color: #eef2ff;
}

/* ========== 主内容区渐变背景 ========== */
QWidget#main_bg {
    background-color: qlineargradient(
        spread: pad, x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #e0e7ff,
        stop: 0.5 #eef2ff,
        stop: 1 #f5f3ff
    );
}

/* ========== 左侧导航栏 - 半透明 ========== */
QListWidget#nav_list {
    background-color: rgba(255, 255, 255, 0.40);
    border: none;
    border-right: 1px solid rgba(255, 255, 255, 0.60);
    padding: 18px 0;
    outline: none;
}

QListWidget#nav_list::item {
    color: #64748b;
    padding: 16px 24px;
    border: none;
    margin: 4px 12px;
    border-radius: 12px;
    font-size: 15px;
}

QListWidget#nav_list::item:hover {
    background-color: rgba(255, 255, 255, 0.55);
    color: #334155;
}

QListWidget#nav_list::item:selected {
    background-color: rgba(59, 130, 246, 0.14);
    color: #3b82f6;
    font-weight: 600;
}

/* ========== 内容堆叠器透明 ========== */
QStackedWidget {
    background-color: transparent;
}

/* ========== 毛玻璃卡片 ========== */
QWidget#stat_card {
    background-color: rgba(255, 255, 255, 0.55);
    border: 1px solid rgba(255, 255, 255, 0.80);
    border-radius: 24px;
    min-width: 320px;
    min-height: 160px;
}

/* ========== 按钮 ========== */
QPushButton {
    background-color: rgba(255, 255, 255, 0.60);
    color: #334155;
    border: 1px solid rgba(255, 255, 255, 0.80);
    border-radius: 10px;
    padding: 10px 22px;
    font-weight: 500;
    font-size: 15px;
    min-height: 22px;
}

QPushButton:hover {
    background-color: rgba(255, 255, 255, 0.85);
    border-color: rgba(255, 255, 255, 0.95);
}

QPushButton:pressed {
    background-color: rgba(255, 255, 255, 0.35);
}

QPushButton#primary_btn {
    background-color: qlineargradient(
        spread: pad, x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #3b82f6,
        stop: 1 #6366f1
    );
    color: #ffffff;
    border: none;
    font-weight: 600;
    padding: 10px 26px;
    min-height: 24px;
}

QPushButton#primary_btn:hover {
    background-color: qlineargradient(
        spread: pad, x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #2563eb,
        stop: 1 #4f46e5
    );
}

QPushButton#danger_btn {
    background-color: rgba(254, 226, 226, 0.65);
    color: #ef4444;
    border: 1px solid rgba(252, 165, 165, 0.45);
}

QPushButton#danger_btn:hover {
    background-color: rgba(254, 202, 202, 0.85);
}

QPushButton#success_btn {
    background-color: rgba(220, 252, 231, 0.65);
    color: #16a34a;
    border: 1px solid rgba(134, 239, 172, 0.45);
}

QPushButton#success_btn:hover {
    background-color: rgba(187, 247, 208, 0.85);
}

/* ========== 输入框 - 半透明 ========== */
QLineEdit, QTextEdit, QComboBox, QSpinBox {
    background-color: rgba(255, 255, 255, 0.55);
    color: #1e293b;
    border: 1px solid rgba(255, 255, 255, 0.75);
    border-radius: 12px;
    padding: 12px 16px;
    font-size: 15px;
    min-height: 22px;
    selection-background-color: #c7d2fe;
    selection-color: #1e293b;
}

QTextEdit {
    padding: 14px 18px;
    line-height: 1.6;
}

QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #93bbfc;
    background-color: rgba(255, 255, 255, 0.80);
}

QComboBox::drop-down {
    border: none;
    width: 28px;
}

QComboBox QAbstractItemView {
    background-color: rgba(255, 255, 255, 0.92);
    color: #1e293b;
    border: 1px solid rgba(255, 255, 255, 0.80);
    selection-background-color: #e0e7ff;
    selection-color: #1e293b;
    border-radius: 10px;
    padding: 6px;
    font-size: 15px;
}

/* ========== 数字步进器美化 ========== */
QSpinBox {
    padding-right: 4px;
}

QSpinBox::up-button, QSpinBox::down-button {
    background-color: rgba(255, 255, 255, 0.40);
    border: 1px solid rgba(255, 255, 255, 0.60);
    width: 26px;
    height: 14px;
}

QSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    border-top-right-radius: 8px;
    border-bottom: none;
    margin-top: 2px;
    margin-right: 2px;
    image: url(none);
}

QSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    border-bottom-right-radius: 8px;
    margin-bottom: 2px;
    margin-right: 2px;
    image: url(none);
}

QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background-color: rgba(59, 130, 246, 0.20);
    border-color: rgba(59, 130, 246, 0.40);
}

QSpinBox::up-button:pressed, QSpinBox::down-button:pressed {
    background-color: rgba(59, 130, 246, 0.35);
}

QSpinBox::up-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-bottom: 6px solid #64748b;
    width: 0px;
    height: 0px;
}

QSpinBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #64748b;
    width: 0px;
    height: 0px;
}

QSpinBox::up-arrow:hover {
    border-bottom-color: #3b82f6;
}

QSpinBox::down-arrow:hover {
    border-top-color: #3b82f6;
}

/* ========== 表格 - 毛玻璃 ========== */
QTableWidget {
    background-color: rgba(255, 255, 255, 0.45);
    alternate-background-color: rgba(255, 255, 255, 0.22);
    color: #1e293b;
    border: 1px solid rgba(255, 255, 255, 0.60);
    border-radius: 14px;
    gridline-color: rgba(255, 255, 255, 0.35);
    outline: none;
    selection-background-color: rgba(59, 130, 246, 0.12);
}

QTableWidget::item {
    padding: 12px 16px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.25);
}

QTableWidget::item:selected {
    background-color: rgba(59, 130, 246, 0.12);
    color: #1e293b;
}

QHeaderView::section {
    background-color: rgba(255, 255, 255, 0.30);
    color: #64748b;
    padding: 14px 16px;
    border: none;
    border-bottom: 2px solid rgba(255, 255, 255, 0.45);
    font-weight: 600;
    font-size: 14px;
}

QHeaderView::section:hover {
    background-color: rgba(255, 255, 255, 0.45);
}

/* ========== 滚动条 - 细窄 ========== */
QScrollBar:vertical {
    background-color: transparent;
    width: 6px;
    border-radius: 3px;
    margin: 4px;
}

QScrollBar::handle:vertical {
    background-color: rgba(148, 163, 184, 0.35);
    border-radius: 3px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: rgba(100, 116, 139, 0.55);
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background-color: transparent;
    height: 6px;
    border-radius: 3px;
    margin: 4px;
}

QScrollBar::handle:horizontal {
    background-color: rgba(148, 163, 184, 0.35);
    border-radius: 3px;
    min-width: 30px;
}

/* ========== 状态栏 ========== */
QStatusBar {
    background-color: rgba(255, 255, 255, 0.35);
    color: #64748b;
    border-top: 1px solid rgba(255, 255, 255, 0.45);
    font-size: 14px;
    padding: 6px 18px;
}

/* ========== 分组框 - 毛玻璃 ========== */
QGroupBox {
    background-color: rgba(255, 255, 255, 0.45);
    border: 1px solid rgba(255, 255, 255, 0.70);
    border-radius: 16px;
    margin-top: 14px;
    padding-top: 20px;
    padding-bottom: 20px;
    padding-left: 24px;
    padding-right: 24px;
    font-weight: 600;
    color: #1e293b;
    font-size: 15px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 18px;
    padding: 0 10px;
    color: #475569;
    font-size: 16px;
    font-weight: 600;
}

/* ========== 标签 ========== */
QLabel {
    color: #334155;
}

QLabel#title_label {
    font-size: 26px;
    font-weight: 700;
    color: #0f172a;
}

QLabel#subtitle_label {
    font-size: 15px;
    color: #64748b;
}

QLabel#stat_number {
    font-size: 56px;
    font-weight: 700;
    color: #3b82f6;
}

QLabel#stat_label {
    font-size: 16px;
    color: #64748b;
    font-weight: 500;
}

/* ========== 进度条 ========== */
QProgressBar {
    border: none;
    border-radius: 14px;
    background-color: rgba(255, 255, 255, 0.40);
    text-align: center;
    color: #475569;
    height: 32px;
    font-size: 13px;
    font-weight: 600;
}

QProgressBar::chunk {
    background-color: qlineargradient(
        spread: pad, x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #3b82f6,
        stop: 1 #6366f1
    );
    border-radius: 14px;
}

/* ========== 复选框 / 单选框 ========== */
QCheckBox, QRadioButton {
    color: #334155;
    spacing: 10px;
    font-size: 15px;
}

QCheckBox::indicator {
    width: 20px;
    height: 20px;
    border-radius: 5px;
    border: 1px solid #cbd5e1;
    background-color: rgba(255, 255, 255, 0.50);
}

QCheckBox::indicator:checked {
    background-color: #3b82f6;
    border-color: #3b82f6;
}

QRadioButton::indicator {
    width: 20px;
    height: 20px;
    border-radius: 10px;
    border: 1px solid #cbd5e1;
    background-color: rgba(255, 255, 255, 0.50);
}

QRadioButton::indicator:checked {
    background-color: #3b82f6;
    border-color: #3b82f6;
}

/* ========== 日志输出区 ========== */
QTextEdit#log_area {
    background-color: rgba(15, 23, 42, 0.55);
    color: #86efac;
    font-family: "JetBrains Mono", "Consolas", "SF Mono", monospace;
    font-size: 14px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 12px;
    padding: 12px;
}

/* ========== 分割线 ========== */
QFrame[frameShape="4"] {
    color: rgba(255, 255, 255, 0.35);
}

/* ========== Tab ========== */
QTabWidget::pane {
    background-color: rgba(255, 255, 255, 0.40);
    border: 1px solid rgba(255, 255, 255, 0.55);
    border-radius: 14px;
    top: -1px;
}

QTabBar::tab {
    background-color: rgba(255, 255, 255, 0.28);
    color: #64748b;
    padding: 12px 26px;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-bottom: none;
    margin-right: 4px;
    font-size: 15px;
}

QTabBar::tab:hover {
    background-color: rgba(255, 255, 255, 0.48);
    color: #334155;
}

QTabBar::tab:selected {
    background-color: rgba(255, 255, 255, 0.60);
    color: #3b82f6;
    border-bottom: 2px solid #3b82f6;
}

/* ========== 菜单 ========== */
QMenu {
    background-color: rgba(255, 255, 255, 0.92);
    border: 1px solid rgba(255, 255, 255, 0.80);
    border-radius: 12px;
    padding: 8px;
    font-size: 15px;
}

QMenu::item {
    padding: 10px 26px;
    border-radius: 8px;
    color: #334155;
}

QMenu::item:selected {
    background-color: #e0e7ff;
    color: #3b82f6;
}

QMenu::separator {
    height: 1px;
    background-color: rgba(0, 0, 0, 0.06);
    margin: 6px 0;
}

/* ========== 消息框 ========== */
QMessageBox {
    background-color: rgba(255, 255, 255, 0.92);
}

QMessageBox QPushButton {
    min-width: 90px;
}
"""
