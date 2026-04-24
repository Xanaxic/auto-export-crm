import sys
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QListWidget, QListWidgetItem, QStackedWidget, QLabel, QStatusBar,
    QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFont, QIcon

from ui.styles import LIGHT_STYLE
from ui.pages.scrape_page import ScrapePage
from ui.pages.leads_page import LeadsPage
from ui.pages.tasks_page import TasksPage
from ui.pages.settings_page import SettingsPage
from core.database import init_database


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("汽车出口获客系统")
        self.setMinimumSize(1100, 700)
        self.resize(1280, 800)

        # 初始化数据库
        init_database()

        # 主布局
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 左侧导航栏
        self.nav_list = QListWidget()
        self.nav_list.setObjectName("nav_list")
        self.nav_list.setFixedWidth(180)
        self.nav_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        nav_items = [
            ("获客采集", "scrape"),
            ("客户池", "leads"),
            ("任务记录", "tasks"),
            ("系统设置", "settings"),
        ]

        for text, name in nav_items:
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setSizeHint(QSize(180, 50))
            self.nav_list.addItem(item)

        self.nav_list.currentRowChanged.connect(self.on_nav_changed)

        # 右侧内容区
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(20, 20, 20, 20)
        right_layout.setSpacing(16)

        # 顶部标题栏
        title_bar = QHBoxLayout()
        self.title_label = QLabel("获客采集")
        self.title_label.setObjectName("title_label")
        title_bar.addWidget(self.title_label)
        title_bar.addStretch()
        right_layout.addLayout(title_bar)

        # 分隔线
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #e5e7eb;")
        right_layout.addWidget(line)

        # 内容页面堆叠器
        self.stack = QStackedWidget()

        self.scrape_page = ScrapePage()
        self.leads_page = LeadsPage()
        self.tasks_page = TasksPage()
        self.settings_page = SettingsPage()

        self.stack.addWidget(self.scrape_page)   # 0
        self.stack.addWidget(self.leads_page)    # 1
        self.stack.addWidget(self.tasks_page)    # 2
        self.stack.addWidget(self.settings_page) # 3

        right_layout.addWidget(self.stack, stretch=1)

        # 组装
        main_layout.addWidget(self.nav_list)
        main_layout.addWidget(right_widget, stretch=1)

        # 状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("准备就绪 | 数据库已连接 | v1.0.0")

        # 默认选中第一项
        self.nav_list.setCurrentRow(0)

    def on_nav_changed(self, index):
        nav_map = {
            0: ("获客采集", self.scrape_page),
            1: ("客户池", self.leads_page),
            2: ("任务记录", self.tasks_page),
            3: ("系统设置", self.settings_page),
        }
        if index in nav_map:
            title, page = nav_map[index]
            self.title_label.setText(title)
            self.stack.setCurrentWidget(page)
            # 刷新页面数据
            if hasattr(page, 'refresh'):
                page.refresh()


def run():
    app = QApplication(sys.argv)
    app.setStyleSheet(LIGHT_STYLE)
    app.setFont(QFont("Microsoft YaHei", 10))

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()
