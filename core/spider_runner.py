"""SpiderRunner — Scrapling 异步 Spider → PyQt6 QThread 桥接层

在 QThread 中运行 Scrapling 的异步 Spider，通过 Qt Signals 实时推送:
  - log_emit(str):         日志消息
  - item_emit(dict):       新采集的客户
  - progress_emit(int,int): 进度 (current, total)
  - finished_emit(dict):   采集完成统计
  - error_emit(str):       错误信息
"""
from typing import Optional
import anyio

from PyQt6.QtCore import QThread, pyqtSignal


class SpiderRunner(QThread):
    """在后台线程中运行 Scrapling Spider，通过 Signal 与 UI 通信

    用法:
        spider = GoogleSearchSpider()
        spider.keyword = "auto parts"
        spider.target_count = 20

        runner = SpiderRunner(spider)
        runner.log_emit.connect(lambda msg: print(msg))
        runner.item_emit.connect(lambda item: print(item))
        runner.finished_emit.connect(lambda stats: print("Done!"))
        runner.start()  # 启动后台线程

        # 稍后停止
        runner.stop()
    """

    # ── Signals ───────────────────────────────────────────────────────
    log_emit = pyqtSignal(str)
    item_emit = pyqtSignal(dict)
    progress_emit = pyqtSignal(int, int)
    finished_emit = pyqtSignal(dict)
    error_emit = pyqtSignal(str)

    def __init__(self, spider):
        """
        Args:
            spider: BaseExportSpider 子类实例（已配置 keyword / target_count 等）
        """
        super().__init__()
        self.spider = spider
        self._stop_flag = False
        self._item_count = 0

        # 注入 UI 回调到 Spider
        self.spider.log_callback = lambda msg: self.log_emit.emit(msg)
        self.spider.progress_callback = lambda c, t: self.progress_emit.emit(c, t)
        self.spider.stop_check = lambda: self._stop_flag

    # ── QThread 入口 ──────────────────────────────────────────────────

    def run(self) -> None:
        """QThread.run() — 启动 anyio 事件循环"""
        try:
            anyio.run(self._async_run)
        except Exception as e:
            self.error_emit.emit(f"Spider error: {e}")

    async def _async_run(self) -> None:
        """异步主循环：stream() 逐个获取 item → emit Signal"""
        self.log_emit.emit(f"[SpiderRunner] Starting: {self.spider.name}")

        item_count = 0
        error_count = 0
        paused = False

        try:
            async for item in self.spider.stream():
                if self._stop_flag:
                    self.log_emit.emit("[SpiderRunner] Stop requested, finishing current items...")
                    paused = True
                    break

                item_count += 1
                self._item_count = item_count
                self.item_emit.emit(item)

                # 检查是否达到目标数
                target = getattr(self.spider, 'target_count', 0)
                if target > 0 and item_count >= target:
                    self.log_emit.emit(f"[SpiderRunner] Target {target} reached, stopping")
                    paused = True
                    break

        except GeneratorExit:
            # stream() 被外部关闭（正常退出）
            pass
        except Exception as e:
            error_count += 1
            self.error_emit.emit(f"Spider error: {e}")

        finally:
            # 收集统计
            stats = {"total": item_count, "errors": error_count, "paused": paused}
            try:
                crawl_stats = self.spider.stats
                stats["pages"] = crawl_stats.pages_crawled
                stats["requests"] = crawl_stats.requests_count
            except Exception:
                stats["pages"] = 0
                stats["requests"] = 0

            self.log_emit.emit(
                f"[SpiderRunner] Done: {item_count} items, "
                f"{stats['pages']} pages, {error_count} errors"
            )
            self.finished_emit.emit(stats)

    # ── 控制 ──────────────────────────────────────────────────────────

    def stop(self) -> None:
        """请求停止采集（不阻塞，不杀线程）"""
        self._stop_flag = True
        self.log_emit.emit("[SpiderRunner] 正在停止...")

    @property
    def count(self) -> int:
        """实时采集计数"""
        return self._item_count
