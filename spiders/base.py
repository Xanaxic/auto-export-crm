"""外贸获客 Spider 基类 — 双 Session 架构 + 自动入库

每个平台 Spider 继承此类，自动获得:
  - 双 Session: "stealth" (隐身浏览器, JS重页面) + "light" (curl_cffi, 静态页面)
  - 联系方式提取: _extract_email / _extract_phone
  - 自动写入 SQLite: on_scraped_item() → LeadManager.add()
  - 代理集成: 从 config/settings.yaml 自动加载
  - UI 回调: log_callback / progress_callback / stop_check
"""
import re
from typing import Dict, Optional, List, AsyncGenerator, Any, Union

from scrapling.spiders import Spider, SessionManager, Request
from scrapling.fetchers import FetcherSession, AsyncStealthySession

from core.scraper import load_proxy_config
from core.database import LeadManager

# ── Scrapling Response 类型引用 ──────────────────────────────────────────
# 在 Spider 子类的 parse() callback 中 response 的实际类型
# from scrapling.spiders.request import Response


class BaseExportSpider(Spider):
    """外贸获客 Spider 基类

    子类最少需要:
      - 设置 name / platform / start_urls (或重写 start_requests)
      - 实现 parse() 方法

    可选覆盖:
      - is_blocked() — 自定义封禁检测
      - retry_blocked_request() — 封禁后退避重试策略
      - on_scraped_item() — 自定义入库逻辑
    """

    # ── 子类必须设置 ──────────────────────────────────────────────────
    name: str = "base"                    # Spider 唯一标识
    platform: str = ""                    # 平台名（对应 leads.platform）
    keyword: str = ""                     # 搜索关键词
    country: str = ""                     # 目标国家
    target_count: int = 20                # 目标采集数

    # ── 并发控制 ──────────────────────────────────────────────────────
    concurrent_requests: int = 6          # 全局并发数
    concurrent_requests_per_domain: int = 3  # 单域名并发数
    download_delay: float = 0.5           # 请求间延迟（秒）
    max_blocked_retries: int = 2          # 被封后重试次数

    # ── UI 回调（由 SpiderRunner 注入） ──────────────────────────────
    log_callback: Optional[callable] = None       # (msg: str) -> None
    progress_callback: Optional[callable] = None  # (current: int, total: int) -> None
    stop_check: Optional[callable] = None         # () -> bool

    # ── Session 配置 ──────────────────────────────────────────────────

    def configure_sessions(self, manager: SessionManager) -> None:
        """设置双 Session: stealth（隐身浏览器）+ light（轻量 HTTP）"""
        proxy = load_proxy_config()  # Playwright 格式 dict 或 None

        # Session 1: 隐身浏览器 — 用于 Google 搜索页、Google Maps 等 JS 重页面
        stealth_kwargs: Dict[str, Any] = {"headless": True}
        if proxy:
            stealth_kwargs["proxy"] = proxy
            stealth_kwargs["block_webrtc"] = True
        manager.add(
            "stealth",
            AsyncStealthySession(**stealth_kwargs),
            default=True,
        )

        self.configure_light_session(manager, proxy=proxy)

    def configure_light_session(
        self,
        manager: SessionManager,
        *,
        default: bool = False,
        proxy: Optional[Dict] = None,
    ) -> None:
        """配置轻量 HTTP session，并复用全局代理设置。"""
        if proxy is None:
            proxy = load_proxy_config()

        light_kwargs: Dict[str, Any] = {}
        proxy_str = self._format_proxy(proxy)
        if proxy_str:
            light_kwargs["proxy"] = proxy_str
        manager.add(
            "light",
            FetcherSession(**light_kwargs),
            default=default,
        )

    # ── 入库 Hook ─────────────────────────────────────────────────────

    async def on_scraped_item(self, item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """自动写入 SQLite。返回 None 表示去重丢弃。"""
        lead_id = LeadManager.add(
            name=item.get("name", ""),
            platform=self.platform,
            source_url=item.get("source_url", ""),
            contact=item.get("contact", ""),
            country=item.get("country", self.country),
            keyword=item.get("keyword", self.keyword),
            note=item.get("note", ""),
        )
        if lead_id:
            item["lead_id"] = lead_id
            self._emit_log(f"  + #{lead_id} {item.get('name', '')[:40]}")
            return item
        else:
            self._emit_log(f"  - skip dup: {item.get('name', '')[:40]}")
            return None

    # ── 封禁检测（子类可覆盖） ────────────────────────────────────────

    async def is_blocked(self, response) -> bool:
        """默认封禁检测：HTTP 状态码"""
        blocked_codes = {401, 403, 407, 429}
        if response.status in blocked_codes:
            return True
        return False

    async def retry_blocked_request(self, request: Request, response) -> Request:
        """封禁后重试：指数退避后交给当前 session 重试。"""
        from core.backoff import ExponentialBackoff
        import asyncio

        if not hasattr(self, '_backoff') or self._backoff is None:
            self._backoff = ExponentialBackoff()

        delay = self._backoff.next_delay()
        self._emit_log(f"[退避] 等待 {delay:.1f}s 后重试: {request.url[:60]}")
        remaining = delay
        while remaining > 0:
            if self._should_stop():
                return request
            step = min(1.0, remaining)
            await asyncio.sleep(step)
            remaining -= step

        return request

    # ── 联系方式提取（静态方法，同时兼容同步/异步调用） ──────────────

    @staticmethod
    def _extract_email(text: str) -> str:
        """从文本中提取第一个邮箱地址"""
        if not text:
            return ""
        pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        match = re.search(pattern, text)
        return match.group(0) if match else ""

    @staticmethod
    def _extract_phone(text: str) -> str:
        """从文本中提取电话号码（过滤年份/IP/短数字假阳性）"""
        if not text:
            return ""
        pattern = r'\+?[\d][\d\s\-\(\)\.]{6,25}'
        for match in re.finditer(pattern, text):
            candidate = match.group(0).strip().rstrip('.')
            digits_only = re.sub(r'\D', '', candidate)
            if len(digits_only) < 7:
                continue
            # 过滤年份范围: 2004-2026
            if re.match(r'^(?:19|20)\d{2}\s*[\-–]\s*(?:19|20)\d{2}$', candidate):
                continue
            # 过滤 IP 片段: 34.3.167.xxx
            if re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}', candidate) and candidate.count('.') >= 2:
                continue
            # 过滤纯年份
            if re.match(r'^(?:19|20)\d{2}$', candidate):
                continue
            return candidate
        return ""

    # ── 代理格式转换 ──────────────────────────────────────────────────

    @staticmethod
    def _format_proxy(proxy: Optional[Dict]) -> Optional[str]:
        """Playwright 代理 dict → Scrapling Fetcher 代理字符串

        Playwright: {"server": "http://127.0.0.1:7890", "username": "u", "password": "p"}
        Scrapling:  "http://u:p@127.0.0.1:7890"
        """
        if not proxy:
            return None
        server = proxy.get("server", "")
        if not server:
            return None
        username = proxy.get("username", "")
        password = proxy.get("password", "")
        if username and password:
            return server.replace("://", f"://{username}:{password}@", 1)
        return server

    # ── 内部辅助 ──────────────────────────────────────────────────────

    def _emit_log(self, msg: str) -> None:
        """向 UI 发送日志"""
        if self.log_callback:
            self.log_callback(msg)

    def _should_stop(self) -> bool:
        """检查是否被用户中断"""
        if self.stop_check:
            return self.stop_check()
        return False
