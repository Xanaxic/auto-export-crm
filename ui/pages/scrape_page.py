from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QSpinBox, QPushButton, QGroupBox,
    QTextEdit, QProgressBar, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from core.database import JobManager, LeadManager


class ScrapeWorker(QThread):
    log_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int, int)  # current, total
    finished_signal = pyqtSignal(int)

    def __init__(self, keyword, platform, target_count, parent=None):
        super().__init__(parent)
        self.keyword = keyword
        self.platform = platform
        self.target_count = target_count
        self._is_running = True

    def run(self):
        self.log_signal.emit(f"[任务开始] 平台: {self.platform} | 关键词: {self.keyword}")
        # TODO: 实际采集逻辑将在阶段二实现
        # 模拟采集过程
        import time
        import random
        for i in range(min(5, self.target_count)):
            if not self._is_running:
                self.log_signal.emit("[任务已取消]")
                return
            delay = random.randint(1, 3)
            time.sleep(delay)
            self.log_signal.emit(f"  采集中... {i+1}/{self.target_count} (模拟)")
            self.progress_signal.emit(i + 1, self.target_count)

        self.log_signal.emit(f"[任务完成] 共采集 {min(5, self.target_count)} 条记录")
        self.finished_signal.emit(min(5, self.target_count))

    def stop(self):
        self._is_running = False
        self.wait(2000)


class ScrapePage(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # 统计卡片
        stats_layout = QHBoxLayout()
        stats = [
            ("今日采集", "0", "#3b82f6"),
            ("累计客户", "0", "#22c55e"),
            ("进行中", "0", "#f59e0b"),
        ]
        for label, value, color in stats:
            card = QWidget()
            card.setObjectName("stat_card")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(20, 20, 20, 20)
            card_layout.setSpacing(6)
            num_lbl = QLabel(value)
            num_lbl.setStyleSheet(f"font-size: 32px; font-weight: 700; color: {color};")
            txt_lbl = QLabel(label)
            txt_lbl.setStyleSheet("font-size: 12px; color: #6b7280; font-weight: 500;")
            card_layout.addWidget(num_lbl)
            card_layout.addWidget(txt_lbl)
            stats_layout.addWidget(card)
        layout.addLayout(stats_layout)

        # 采集配置
        config_group = QGroupBox("采集配置")
        config_layout = QVBoxLayout(config_group)

        # 平台选择
        platform_row = QHBoxLayout()
        platform_row.addWidget(QLabel("目标平台:"))
        self.platform_combo = QComboBox()
        self.platform_combo.addItems(["Google", "Instagram", "WhatsApp"])
        self.platform_combo.setMinimumWidth(200)
        platform_row.addWidget(self.platform_combo)
        platform_row.addStretch()
        config_layout.addLayout(platform_row)

        # 关键词
        keyword_row = QHBoxLayout()
        keyword_row.addWidget(QLabel("关键词:"))
        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("例如: car exporter Dubai, auto dealer Russia")
        keyword_row.addWidget(self.keyword_input)
        config_layout.addLayout(keyword_row)

        # 数量和地区
        params_row = QHBoxLayout()
        params_row.addWidget(QLabel("采集数量:"))
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 200)
        self.count_spin.setValue(20)
        params_row.addWidget(self.count_spin)
        params_row.addWidget(QLabel("地区过滤:"))
        self.region_input = QLineEdit()
        self.region_input.setPlaceholderText("可选，如: UAE, Russia")
        params_row.addWidget(self.region_input)
        params_row.addStretch()
        config_layout.addLayout(params_row)

        layout.addWidget(config_group)

        # 按钮行
        btn_row = QHBoxLayout()
        self.start_btn = QPushButton("开始采集")
        self.start_btn.setObjectName("primary_btn")
        self.start_btn.setMinimumWidth(120)
        self.start_btn.clicked.connect(self.start_scrape)

        self.stop_btn = QPushButton("停止")
        self.stop_btn.setObjectName("danger_btn")
        self.stop_btn.setMinimumWidth(120)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_scrape)

        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.stop_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        # 日志输出
        log_group = QGroupBox("实时日志")
        log_layout = QVBoxLayout(log_group)
        self.log_area = QTextEdit()
        self.log_area.setObjectName("log_area")
        self.log_area.setReadOnly(True)
        self.log_area.setMinimumHeight(200)
        log_layout.addWidget(self.log_area)
        layout.addWidget(log_group, stretch=1)

        layout.addStretch()

    def start_scrape(self):
        keyword = self.keyword_input.text().strip()
        platform = self.platform_combo.currentText()
        count = self.count_spin.value()

        if not keyword:
            QMessageBox.warning(self, "提示", "请输入关键词")
            return

        # 创建任务记录
        JobManager.create(keyword, platform, count)

        self.log_area.clear()
        self.progress_bar.setValue(0)
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

        self.worker = ScrapeWorker(keyword, platform, count)
        self.worker.log_signal.connect(self.append_log)
        self.worker.progress_signal.connect(self.update_progress)
        self.worker.finished_signal.connect(self.on_finished)
        self.worker.start()

    def stop_scrape(self):
        if self.worker:
            self.worker.stop()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def append_log(self, msg):
        self.log_area.append(msg)
        # 自动滚动到底部
        scrollbar = self.log_area.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def update_progress(self, current, total):
        pct = int(current / total * 100) if total > 0 else 0
        self.progress_bar.setValue(pct)

    def on_finished(self, count):
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setValue(100)
        self.append_log(f"[任务结束] 采集完成，请到「客户池」查看结果")

    def refresh(self):
        from core.database import LeadManager
        stats = LeadManager.get_stats()
        # TODO: 刷新统计卡片数据
