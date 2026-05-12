"""B2B 平台 Spider — 阿里巴巴国际站 / Made-in-China / TradeKey 等

全部使用 Fetcher (curl_cffi) 轻量采集，无需浏览器。
"""
import re
import urllib.parse
from typing import AsyncGenerator

from scrapling.spiders import Request
from spiders.base import BaseExportSpider


class AlibabaSpider(BaseExportSpider):
    """阿里巴巴国际站供应商搜索

    用法:
        spider = AlibabaSpider()
        spider.keyword = "auto parts"
        spider.target_count = 20
        spider.max_pages = 5
    """

    name = "alibaba"
    platform = "Alibaba"

    keyword: str = ""
    max_pages: int = 5

    concurrent_requests: int = 6
    concurrent_requests_per_domain: int = 4
    download_delay: float = 0.5

    _item_count: int = 0
    _page_count: int = 0
    _seen_pids: set = set()

    def configure_sessions(self, manager):
        """只使用 light session — Alibaba 是静态 HTML"""
        from scrapling.fetchers import FetcherSession
        manager.add("light", FetcherSession(), default=True)

    # ── 入口 ─────────────────────────────────────────────────────────

    async def start_requests(self) -> AsyncGenerator[Request, None]:
        self._item_count = 0
        self._page_count = 0
        self._seen_pids = set()

        query = urllib.parse.quote(self.keyword)
        url = f"https://www.alibaba.com/trade/search?SearchText={query}"
        self._emit_log(f"[Alibaba] Search: {self.keyword}")
        self._emit_log(f"[Alibaba] URL: {url}")

        yield Request(url, sid="light", callback=self.parse_list,
                      meta={"page": 1})

    # ── 列表页解析 ──────────────────────────────────────────────────

    async def parse_list(self, response) -> AsyncGenerator:
        page = response.meta.get("page", 1)
        self._page_count = page
        self._emit_log(f"[Alibaba] Parsing page {page}...")

        cards = response.css("div[class*=organic-list] div[class*=card]")
        self._emit_log(f"[Alibaba] Page {page}: {len(cards)} cards")

        for card in cards:
            if self._should_stop() or self._item_count >= self.target_count:
                break

            html = str(card)

            # 提取 product ID — 从 href URL 或 pid 属性
            pid = ""
            # 方式1: pid 属性（广告位）
            pid_match = re.search(r'pid="(\d+)"', html)
            if pid_match:
                pid = pid_match.group(1)
            # 方式2: product-detail/_XXXXXXXXX.html（有机结果）
            if not pid:
                url_match = re.search(r'/product-detail/[^"]*?_(\d+)\.html', html)
                if url_match:
                    pid = url_match.group(1)
            if not pid:
                continue
            if pid in self._seen_pids:
                continue
            self._seen_pids.add(pid)

            # 提取标题
            title = self._extract_card_title(html, card)

            # 提取公司名
            company = self._extract_company_name(html)

            # 构造产品页 URL
            url = f"https://www.alibaba.com/product-detail/_{pid}.html"

            self._item_count += 1
            yield {
                "name": title or f"Alibaba Product {pid}",
                "source_url": url,
                "contact": company or url,
                "country": self.country,
                "keyword": self.keyword,
                "note": f"pid={pid} | company={company}",
            }

        # 翻页
        if page < self.max_pages and self._item_count < self.target_count and not self._should_stop():
            next_page = page + 1
            query = urllib.parse.quote(self.keyword)
            next_url = f"https://www.alibaba.com/trade/search?SearchText={query}&page={next_page}"
            self._emit_log(f"[Alibaba] Next page: {next_page}")
            yield Request(next_url, sid="light", callback=self.parse_list,
                          meta={"page": next_page})

    # ── 提取辅助 ────────────────────────────────────────────────────

    @staticmethod
    def _extract_card_title(html: str, card) -> str:
        """从产品卡片提取标题"""
        # 方法 1: 从 HTML 中匹配 h2/h3 标题
        m = re.search(r'<h[23][^>]*class="[^"]*title[^"]*"[^>]*>(.*?)</h[23]>', html, re.I | re.S)
        if m:
            text = re.sub(r'<[^>]+>', '', m.group(1)).strip()
            if text:
                return text
        # 方法 2: 用 card.get_all_text() 取第一行
        try:
            text = card.get_all_text()
            if text:
                lines = [l.strip() for l in text.split('\n') if l.strip() and len(l.strip()) > 3]
                for line in lines:
                    if len(line) > 15:
                        return line[:100]
        except Exception:
            pass
        return ""

    @staticmethod
    def _extract_company_name(html: str) -> str:
        """从产品卡片提取公司名"""
        # company_profile.html 链接附近通常有公司名
        m = re.search(r'//([a-z0-9-]+)\.en\.alibaba\.com/company_profile', html)
        if m:
            return m.group(1)
        # 备选：从文本中找 "by XXXX" 模式
        m = re.search(r'[Bb]y\s+([A-Z][a-zA-Z\s&.-]{3,40})', html)
        if m:
            return m.group(1).strip()
        return ""

    # ── 生命周期 ────────────────────────────────────────────────────

    async def on_start(self, resuming: bool = False) -> None:
        await super().on_start(resuming)
        self._item_count = 0
        self._page_count = 0
        self._seen_pids = set()

    async def parse(self, response) -> AsyncGenerator:
        raise NotImplementedError("Use start_requests with custom callbacks")
        yield
