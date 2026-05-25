import sys
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QListWidget, QListWidgetItem, QStackedWidget, QLabel, QStatusBar,
    QFrame, QSizePolicy, QMessageBox
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFont, QIcon

from ui.styles import GLASS_STYLE
from ui.pages.scrape_page import ScrapePage
from ui.pages.leads_page import LeadsPage
from ui.pages.tasks_page import TasksPage
from ui.pages.settings_page import SettingsPage
from ui.pages.instagram_page import InstagramPage
from ui.pages.whatsapp_page import WhatsAppPage
from ui.pages.outreach_page import OutreachPage
from ui.pages.analytics_page import AnalyticsPage
from core.database import init_database


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("汽车出口获客系统")
        self.setMinimumSize(1300, 850)
        self.resize(1400, 900)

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
        self.nav_list.setFixedWidth(200)
        self.nav_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        nav_items = [
            ("获客采集", "scrape"),
            ("客户池", "leads"),
            ("任务记录", "tasks"),
            ("Instagram", "instagram"),
            ("WhatsApp", "whatsapp"),
            ("触达记录", "outreach"),
            ("数据分析", "analytics"),
            ("系统设置", "settings"),
        ]

        for text, name in nav_items:
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setSizeHint(QSize(200, 48))
            self.nav_list.addItem(item)

        self.nav_list.currentRowChanged.connect(self.on_nav_changed)

        # 右侧内容区
        right_widget = QWidget()
        right_widget.setObjectName("main_bg")
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(24, 20, 24, 20)
        right_layout.setSpacing(12)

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
        right_layout.addWidget(line)

        # 内容页面堆叠器
        self.stack = QStackedWidget()

        self.scrape_page = ScrapePage()
        self.leads_page = LeadsPage()
        self.tasks_page = TasksPage()
        self.instagram_page = InstagramPage(
            switch_to_scrape_callback=lambda: self._switch_to_scrape_with_instagram(),
            check_scraper_running=lambda: self.scrape_page.is_task_active(),
        )
        self.whatsapp_page = WhatsAppPage(
            switch_to_scrape_callback=lambda: self._switch_to_scrape_with_whatsapp(),
        )
        self.settings_page = SettingsPage()
        self.outreach_page = OutreachPage()
        self.analytics_page = AnalyticsPage()

        self.stack.addWidget(self.scrape_page)    # 0
        self.stack.addWidget(self.leads_page)     # 1
        self.stack.addWidget(self.tasks_page)     # 2
        self.stack.addWidget(self.instagram_page) # 3
        self.stack.addWidget(self.whatsapp_page)  # 4
        self.stack.addWidget(self.outreach_page)  # 5
        self.stack.addWidget(self.analytics_page) # 6
        self.stack.addWidget(self.settings_page)  # 7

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
            3: ("Instagram", self.instagram_page),
            4: ("WhatsApp", self.whatsapp_page),
            5: ("触达记录", self.outreach_page),
            6: ("数据分析", self.analytics_page),
            7: ("系统设置", self.settings_page),
        }
        if index in nav_map:
            title, page = nav_map[index]
            self.title_label.setText(title)
            self.stack.setCurrentWidget(page)
            # 刷新页面数据
            if hasattr(page, 'refresh'):
                page.refresh()

    def _switch_to_scrape_with_instagram(self):
        """从 Instagram 页面跳转到获客采集，并自动选择 Instagram 平台"""
        self.nav_list.setCurrentRow(0)
        self.scrape_page.platform_combo.setCurrentText("Instagram")
        self.scrape_page.keyword_input.setFocus()

    def _switch_to_scrape_with_whatsapp(self):
        """从 WhatsApp 页面跳转到获客采集，并自动选择 WhatsApp 平台"""
        self.nav_list.setCurrentRow(0)
        self.scrape_page.platform_combo.setCurrentText("WhatsApp")
        self.scrape_page.keyword_input.setFocus()

    def closeEvent(self, event):
        """关闭窗口前停止后台采集线程，避免 QThread 被运行中销毁。"""
        if self.scrape_page.is_task_active():
            self.status_bar.showMessage("正在停止采集任务，请稍候...")
            QApplication.processEvents()
            if not self.scrape_page.shutdown():
                QMessageBox.warning(
                    self,
                    "采集仍在运行",
                    "后台采集任务仍在收尾，请稍后再关闭程序。",
                )
                event.ignore()
                return
        event.accept()


def run():
    app = QApplication(sys.argv)
    app.setStyleSheet(GLASS_STYLE)
    app.setFont(QFont("Microsoft YaHei UI", 10))

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()
