from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QSpinBox, QPushButton, QGroupBox,
    QTextEdit, QProgressBar, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from core.database import JobManager
from platforms.instagram import InstagramScraper
from platforms.whatsapp import WhatsAppScraper
from platforms.alibaba1688 import Scraper1688
from ui.pages.instagram_page import InstagramPage
from ui.pages.whatsapp_page import WhatsAppPage


class ScrapeWorker(QThread):
    log_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int, int)  # current, total
    finished_signal = pyqtSignal(int)

    def __init__(self, keyword, platform, target_count, region="", parent=None):
        super().__init__(parent)
        self.keyword = keyword
        self.platform = platform
        self.target_count = target_count
        self.region = region
        self._is_running = True

    def run(self):
        try:
            self.log_signal.emit(f"[Task] Platform: {self.platform} | Keyword: {self.keyword}")

            if self.platform == "Google":
                self._run_google_scrapling()
            elif self.platform == "Alibaba":
                self._run_alibaba()
            elif self.platform == "MadeInChina":
                self._run_madeinchina()
            elif self.platform == "TradeKey":
                self._run_tradekey()
            elif self.platform == "Google Maps":
                self._run_googlemaps()
            elif self.platform == "1688":
                self._run_1688()
            elif self.platform == "Instagram":
                self._run_instagram()
            elif self.platform == "WhatsApp":
                self._run_whatsapp()
            else:
                self.log_signal.emit(f"[Not supported] {self.platform}")
                self.finished_signal.emit(0)
        except Exception as e:
            self.log_signal.emit(f"[Error] {e}")
            self.finished_signal.emit(0)

    def _run_spider(self, module_name, class_name, *, extra_setup=None):
        """Generic runner for Scrapling-based spiders."""
        import anyio
        from importlib import import_module
        try:
            module = import_module(module_name)
            spider_cls = getattr(module, class_name)
            spider = spider_cls()
            spider.keyword = self.keyword
            if hasattr(spider, 'country'):
                spider.country = self.region
            spider.target_count = self.target_count
            spider.log_callback = lambda msg: self.log_signal.emit(msg)
            spider.progress_callback = lambda c, t: self.progress_signal.emit(c, t)
            spider.stop_check = lambda: not self._is_running
            if extra_setup:
                extra_setup(spider)

            async def _crawl():
                count = 0
                async for item in spider.stream():
                    if not self._is_running:
                        break
                    count += 1
                    self.progress_signal.emit(count, self.target_count)
                    if count >= self.target_count:
                        break
                return count

            count = anyio.run(_crawl)
            self.finished_signal.emit(count)
        except ImportError as e:
            self.log_signal.emit(f"[Error] Missing dependency: {e}")
            self.finished_signal.emit(0)
        except Exception as e:
            self.log_signal.emit(f"[Error] {e}")
            self.finished_signal.emit(0)

    def _run_google_scrapling(self):
        """Google search — Scrapling Spider (StealthyFetcher + Fetcher)"""
        self._run_spider("spiders.google", "GoogleSearchSpider",
                         extra_setup=lambda s: setattr(s, 'max_pages', 5))

    def _run_alibaba(self):
        """Alibaba search — Scrapling Spider (Fetcher only, no browser)"""
        max_p = max(1, self.target_count // 20 + 1)
        self._run_spider("spiders.b2b", "AlibabaSpider",
                         extra_setup=lambda s: setattr(s, 'max_pages', max_p))

    def _run_madeinchina(self):
        """Made-in-China search — Scrapling Spider (Fetcher only)"""
        max_p = max(1, self.target_count // 20 + 1)
        self._run_spider("spiders.b2b", "MadeInChinaSpider",
                         extra_setup=lambda s: setattr(s, 'max_pages', max_p))

    def _run_tradekey(self):
        """TradeKey search — Scrapling Spider (Fetcher only)"""
        max_p = max(1, self.target_count // 20 + 1)
        self._run_spider("spiders.b2b", "TradeKeySpider",
                         extra_setup=lambda s: setattr(s, 'max_pages', max_p))

    def _run_googlemaps(self):
        """Google Maps search — Scrapling Spider (StealthyFetcher + scrolling)"""
        query = f"{self.keyword} {self.region}" if self.region else self.keyword
        max_scrolls = max(3, self.target_count // 5)

        def setup(s):
            s.keyword = query
            s.max_scrolls = max_scrolls

        self._run_spider("spiders.google_maps", "GoogleMapsSpider", extra_setup=setup)

    def _run_1688(self):
        """1688 search — CDP mode (user's logged-in Chrome required)"""
        try:
            scraper = Scraper1688()
            results = scraper.search(
                keyword=self.keyword,
                target_count=self.target_count,
                region=self.region,
                log_callback=lambda msg: self.log_signal.emit(msg),
                progress_callback=lambda cur, tot: self.progress_signal.emit(cur, tot),
                stop_check=lambda: not self._is_running,
            )
            self.finished_signal.emit(len(results))
        except Exception as e:
            self.log_signal.emit(f"[Error] {e}")
            self.finished_signal.emit(0)

    def _run_instagram(self):
        """Instagram 采集：把关键词当作 hashtag 使用"""
        try:
            # Instagram 默认有界面模式
            scraper = InstagramScraper(headless=False)
            # 按逗号/空格拆分关键词为多个 hashtag
            tags = [t.strip().lstrip("#") for t in self.keyword.replace(",", " ").split() if t.strip()]
            if not tags:
                tags = ["cardealer", "carexport"]
            results = scraper.search(
                keyword="",
                hashtags=tags,
                target_count=self.target_count,
                log_callback=lambda msg: self.log_signal.emit(msg),
                progress_callback=lambda cur, tot: self.progress_signal.emit(cur, tot),
                stop_check=lambda: not self._is_running,
            )
            self.finished_signal.emit(len(results))
        except Exception as e:
            self.log_signal.emit(f"[错误] 采集异常: {e}")
            self.finished_signal.emit(0)

    def _run_whatsapp(self):
        """WhatsApp 采集：通过 Google 搜索 WhatsApp 号码和群链接"""
        try:
            # WhatsApp 默认有界面模式（方便查看采集过程）
            scraper = WhatsAppScraper(headless=False)
            results = scraper.search(
                keyword=self.keyword,
                target_count=self.target_count,
                region=self.region,
                log_callback=lambda msg: self.log_signal.emit(msg),
                progress_callback=lambda cur, tot: self.progress_signal.emit(cur, tot),
                stop_check=lambda: not self._is_running,
            )
            self.finished_signal.emit(len(results))
        except Exception as e:
            self.log_signal.emit(f"[错误] 采集异常: {e}")
            self.finished_signal.emit(0)

    def stop(self):
        self._is_running = False
        self.log_signal.emit("[Task] Stop requested; waiting for current request to finish")


class ScrapePage(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        self._last_run_count = 0
        self._run_was_stopped = False
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # 统计卡片
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(32)
        self.stat_numbers = []
        stats = [
            ("今日采集", "0", "#3b82f6"),
            ("累计客户", "0", "#22c55e"),
            ("进行中", "0", "#f59e0b"),
        ]
        for label, value, color in stats:
            card, num_lbl = self._setup_stat_card(label, value, color)
            self.stat_numbers.append(num_lbl)
            stats_layout.addWidget(card)

        # 刷新按钮
        self.refresh_stats_btn = QPushButton("刷新")
        self.refresh_stats_btn.setObjectName("primary_btn")
        self.refresh_stats_btn.setMinimumWidth(120)
        self.refresh_stats_btn.setStyleSheet("font-size: 18px; font-weight: 600;")
        self.refresh_stats_btn.clicked.connect(self.refresh_stats)
        stats_layout.addWidget(self.refresh_stats_btn)
        stats_layout.addStretch()
        layout.addLayout(stats_layout)

        # 采集配置
        config_group = QGroupBox("采集配置")
        config_layout = QVBoxLayout(config_group)
        config_layout.setContentsMargins(16, 16, 16, 16)
        config_layout.setSpacing(10)

        # 平台选择
        platform_row = QHBoxLayout()
        lbl = QLabel("目标平台:")
        lbl.setFixedWidth(72)
        platform_row.addWidget(lbl)
        self.platform_combo = QComboBox()
        self.platform_combo.addItems(["Google", "Alibaba", "MadeInChina", "TradeKey", "Google Maps", "1688", "Instagram", "WhatsApp"])
        self.platform_combo.setMinimumWidth(200)
        platform_row.addWidget(self.platform_combo)
        platform_row.addStretch()
        config_layout.addLayout(platform_row)

        # 关键词
        keyword_row = QHBoxLayout()
        lbl = QLabel("关键词:")
        lbl.setFixedWidth(72)
        keyword_row.addWidget(lbl)
        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("Google/Maps: car exporter Dubai  |  B2B: auto parts  |  IG: cardealer, carexport")
        keyword_row.addWidget(self.keyword_input)
        config_layout.addLayout(keyword_row)

        # 数量和地区
        params_row = QHBoxLayout()
        lbl = QLabel("采集数量:")
        lbl.setFixedWidth(72)
        params_row.addWidget(lbl)
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 200)
        self.count_spin.setValue(20)
        params_row.addWidget(self.count_spin)
        lbl = QLabel("地区过滤:")
        lbl.setFixedWidth(72)
        params_row.addWidget(lbl)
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
        log_layout.setContentsMargins(16, 16, 16, 16)
        self.log_area = QTextEdit()
        self.log_area.setObjectName("log_area")
        self.log_area.setReadOnly(True)
        self.log_area.setMinimumHeight(200)
        log_layout.addWidget(self.log_area)
        layout.addWidget(log_group, stretch=1)

    def start_scrape(self):
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self, "提示", "已有采集任务正在运行")
            return

        keyword = self.keyword_input.text().strip()
        platform = self.platform_combo.currentText()
        count = self.count_spin.value()
        region = self.region_input.text().strip()

        if not keyword:
            QMessageBox.warning(self, "提示", "请输入关键词")
            return

        # 记录当前平台，供日志转发使用
        self._current_platform = platform

        # 创建任务记录
        self._current_job_id = JobManager.create(keyword, platform, count)

        self.log_area.clear()
        self.progress_bar.setValue(0)
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.stop_btn.setText("停止")
        self._last_run_count = 0
        self._run_was_stopped = False

        self.worker = ScrapeWorker(keyword, platform, count, region)
        self.worker.log_signal.connect(self.append_log)
        self.worker.progress_signal.connect(self.update_progress)
        self.worker.finished_signal.connect(self.on_finished)
        self.worker.finished.connect(self.on_worker_thread_finished)
        self.worker.start()

    def stop_scrape(self):
        if self.worker:
            self.worker.stop()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setText("停止中...")

    def is_task_active(self):
        return self.worker is not None and self.worker.isRunning()

    def shutdown(self, timeout_ms: int = 10000) -> bool:
        if not self.worker:
            return True
        if self.worker.isRunning():
            self.worker.stop()
            return self.worker.wait(timeout_ms)
        return True

    def append_log(self, msg):
        self.log_area.append(msg)
        scrollbar = self.log_area.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        # 如果是 Instagram 采集，转发到 Instagram 监控页面
        if hasattr(self, '_current_platform') and self._current_platform == "Instagram":
            InstagramPage.emit_log(msg)
        # 如果是 WhatsApp 采集，转发到 WhatsApp 监控页面
        if hasattr(self, '_current_platform') and self._current_platform == "WhatsApp":
            WhatsAppPage.emit_log(msg)

    def update_progress(self, current, total):
        pct = int(current / total * 100) if total > 0 else 0
        self.progress_bar.setValue(pct)

    def on_finished(self, count):
        self._last_run_count = count
        self._run_was_stopped = self.worker is not None and not self.worker._is_running
        if count > 0:
            self.progress_bar.setValue(100)
        else:
            self.progress_bar.setValue(0)
        self.append_log(f"[任务结束] 共采集 {count} 条，请到「客户池」查看结果")
        # 更新任务记录
        if hasattr(self, "_current_job_id") and self._current_job_id:
            status = "stopped" if self._run_was_stopped else ("completed" if count > 0 else "failed")
            JobManager.update_progress(self._current_job_id, count, status=status)
        self.refresh_stats()

    def on_worker_thread_finished(self):
        self.worker = None
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setText("停止")
        self.refresh_stats()

    def refresh(self):
        self.refresh_stats()

    def refresh_stats(self):
        from core.database import LeadManager, get_connection
        try:
            stats = LeadManager.get_stats()
            total = stats.get("total", 0)

            conn = get_connection()
            try:
                cursor = conn.cursor()
                from datetime import date
                today = date.today().isoformat()
                cursor.execute(
                    "SELECT COUNT(*) as cnt FROM leads WHERE DATE(created_at) = ?",
                    (today,),
                )
                row = cursor.fetchone()
                today_count = row["cnt"] if row else 0
                cursor.execute(
                    "SELECT COUNT(*) as cnt FROM scrape_jobs WHERE status = 'running'"
                )
                row = cursor.fetchone()
                running_count = row["cnt"] if row else 0
            finally:
                conn.close()

            values = [str(today_count), str(total), str(running_count)]
            for i, val in enumerate(values):
                if i < len(self.stat_numbers):
                    self.stat_numbers[i].setText(val)
        except Exception:
            pass

    def _setup_stat_card(self, label, value, color):
        card = QWidget()
        card.setObjectName("stat_card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 16, 20, 16)
        card_layout.setSpacing(12)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        num_lbl = QLabel(value)
        num_lbl.setObjectName("stat_number")
        num_lbl.setStyleSheet(f"color: {color};")
        num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        txt_lbl = QLabel(label)
        txt_lbl.setObjectName("stat_label")
        txt_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(num_lbl)
        card_layout.addWidget(txt_lbl)
        return card, num_lbl
