"""Google 搜索 Spider — Scrapling 双 Session 架构

搜索页: StealthyFetcher（隐身 Chromium，处理 JS 渲染 + 反检测）
公司页: Fetcher（curl_cffi，轻量高速，并发请求）
"""
import re
import urllib.parse
from typing import AsyncGenerator, Optional

from scrapling.spiders import Request

from spiders.base import BaseExportSpider


# ── Google 搜索结果页选择器（兼容多种 Google 页面版本） ────────────────
RESULT_CARD_SELECTORS = [
    "div.g",
    "div.MjjYud",
    "div[data-result-index]",
    "div#search div[data-sokoban-container]",
    "div.g.Ww4FFb",
]
TITLE_SELECTORS = ["h3", "h3.LC20lb", "[role='heading']"]
SNIPPET_SELECTORS = [".VwiC3b", ".s3v94d", "span.aCOpRe", ".ISZcjZ"]

# reCAPTCHA / 安全验证检测关键词
CHALLENGE_KEYWORDS = [
    "unusual traffic", "recaptcha", "captcha",
    "sorry/index", "sorry/IndexRedirect",
]
CHALLENGE_CODES = {429}


class GoogleSearchSpider(BaseExportSpider):
    """Google 搜索采集 Spider

    用法:
        spider = GoogleSearchSpider()
        spider.keyword = "auto parts"
        spider.country = "UAE"
        spider.target_count = 20

        runner = SpiderRunner(spider)
        runner.start()
    """

    name = "google"
    platform = "Google"

    # ── 搜索参数 ──────────────────────────────────────────────────────
    keyword: str = ""
    country: str = ""
    language: str = "en"       # Google hl 参数
    max_pages: int = 5         # 最大翻页数（防无限循环）

    # ── 并发控制（StealthyFetcher 较重，降低并发） ───────────────────
    concurrent_requests: int = 4
    concurrent_requests_per_domain: int = 2
    download_delay: float = 1.0

    # ── 内部状态 ─────────────────────────────────────────────────────
    _visited_urls: set = set()       # 去重
    _item_count: int = 0
    _page_count: int = 0

    # ── 入口 ─────────────────────────────────────────────────────────

    async def start_requests(self) -> AsyncGenerator[Request, None]:
        """构造 Google 搜索 URL，启动搜索"""
        query = self.keyword.strip()
        if self.country:
            query = f"{query} {self.country}"

        url = self._build_search_url(query)
        self._emit_log(f"[Google] Search: {query}")
        self._emit_log(f"[Google] URL: {url}")

        self._visited_urls = set()
        self._item_count = 0
        self._page_count = 0

        yield Request(
            url,
            sid="stealth",
            callback=self.parse_results,
            meta={"query": query, "page": 1},
        )

    # ── 搜索结果页解析 ───────────────────────────────────────────────

    async def parse_results(self, response) -> AsyncGenerator:
        """解析 Google 搜索结果页面"""
        page = response.meta.get("page", 1)
        query = response.meta.get("query", self.keyword)
        self._page_count = page

        self._emit_log(f"[Google] Parsing page {page}...")

        # 调试：打印响应开头 300 字符
        try:
            body_preview = (response.body or b"")[:300]
            body_text = body_preview.decode("utf-8", errors="replace") if isinstance(body_preview, bytes) else str(body_preview)[:300]
        except Exception:
            body_text = "(decode error)"
        self._emit_log(f"[Google] Response preview: {body_text[:200]}")

        # 查找结果卡片
        cards = []
        for sel in RESULT_CARD_SELECTORS:
            try:
                cards = response.css(sel)
                if cards:
                    self._emit_log(f"[Google] Matched selector: {sel} ({len(cards)} cards)")
                    break
            except Exception:
                continue

        if not cards:
            # 尝试更宽泛的匹配
            try:
                cards = response.css("div#search div:has(h3)")
            except Exception:
                pass

        self._emit_log(f"[Google] Page {page}: {len(cards)} result cards")

        card_idx = 0
        for card in cards:
            card_idx += 1
            if self._should_stop():
                break
            if self._item_count >= self.target_count:
                break

            # 提取标题
            title = self._extract_title(card)

            # 提取链接
            link = self._extract_link(card)

            # 提取摘要
            snippet = self._extract_snippet(card)

            # 调试前 3 个卡片
            if card_idx <= 3:
                t = title[:60] if title else "(EMPTY)"
                l = link[:60] if link else "(EMPTY)"
                self._emit_log(f"[Google] Card #{card_idx}: title='{t}' link='{l}'")

            if not title or not link:
                continue

            # 过滤非结果卡片（ads / "People also ask" / section headers）
            if not self._is_valid_result_card(card):
                continue

            # 去重
            if link in self._visited_urls:
                continue
            self._visited_urls.add(link)

            # 先尝试从 snippet 提取联系方式
            email = self._extract_email(snippet)
            phone = self._extract_phone(snippet)

            if email or phone:
                # snippet 中已有联系方式，直接产出
                self._item_count += 1
                yield {
                    "name": title,
                    "source_url": link,
                    "contact": email or phone or link,
                    "country": self.country,
                    "keyword": self.keyword,
                    "note": snippet[:200],
                }
            else:
                # 需要访问公司网站深度提取
                yield Request(
                    link,
                    sid="light",
                    callback=self.parse_company_page,
                    meta={
                        "title": title,
                        "snippet": snippet[:200],
                        "query": query,
                    },
                )

        # 翻页
        if page >= self.max_pages:
            self._emit_log(f"[Google] Reached max pages ({self.max_pages}), stopping pagination")
        elif self._item_count < self.target_count and not self._should_stop():
            next_url = self._extract_next_page(response, query, page)
            if next_url:
                self._emit_log(f"[Google] Next page: {page + 1}")
                yield Request(
                    next_url,
                    sid="stealth",
                    callback=self.parse_results,
                    meta={"query": query, "page": page + 1},
                )

    # ── 公司页面深度提取 ─────────────────────────────────────────────

    async def parse_company_page(self, response) -> AsyncGenerator:
        """访问公司网站提取联系方式"""
        if self._should_stop():
            return
        if self._item_count >= self.target_count:
            return

        title = response.meta.get("title", "")
        snippet = response.meta.get("snippet", "")

        try:
            text = response.get_all_text() or ""
        except Exception:
            text = ""

        email = self._extract_email(text)
        phone = self._extract_phone(text)

        contact = email or phone or response.url
        self._item_count += 1

        yield {
            "name": title,
            "source_url": response.url,
            "contact": contact,
            "country": self.country,
            "keyword": self.keyword,
            "note": snippet,
        }

    # ── 验证检测 ─────────────────────────────────────────────────────

    async def is_blocked(self, response) -> bool:
        """检测 Google reCAPTCHA / 安全验证"""
        if response.status in CHALLENGE_CODES:
            self._emit_log(f"[Google] BLOCKED: HTTP {response.status}")
            return True

        try:
            body = response.body[:10000].decode("utf-8", errors="replace").lower()
        except Exception:
            return False

        for kw in CHALLENGE_KEYWORDS:
            if kw in body:
                self._emit_log(f"[Google] BLOCKED: detected '{kw}'")
                return True

        # 检查 URL 是否被重定向到验证页
        try:
            url = response.url.lower()
            if "/sorry/" in url:
                self._emit_log(f"[Google] BLOCKED: redirected to /sorry/")
                return True
        except Exception:
            pass

        return False

    async def retry_blocked_request(self, request: Request, response) -> Request:
        """验证后重试：增加延迟，尝试切换 session"""
        self._emit_log(f"[Google] Retrying after block, waiting...")
        import asyncio
        await asyncio.sleep(10)
        return request

    # ── 内部辅助 ─────────────────────────────────────────────────────

    @staticmethod
    def _is_valid_result_card(card) -> bool:
        """过滤非真正搜索结果的卡片（ads / People also ask / section headers）"""
        try:
            text = (card.get_all_text() or "").strip()
            if len(text) < 10:
                return False
            skip_markers = [
                "People also ask", "Related searches", "Images for",
                "Videos", "Top stories", "Twitter Results",
                "Ad ·", "Sponsored ·",
            ]
            for marker in skip_markers:
                if marker.lower() in text.lower():
                    return False
            html = str(card)
            if "/url?q=" not in html and 'href="http' not in html:
                return False
            return True
        except Exception:
            return False

    @staticmethod
    def _build_search_url(query: str, language: str = "en") -> str:
        """构造 Google 搜索 URL"""
        params = {
            "q": query,
            "hl": language,
        }
        return f"https://www.google.com/search?{urllib.parse.urlencode(params)}"

    def _extract_title(self, card) -> str:
        """从结果卡片提取标题"""
        for sel in TITLE_SELECTORS:
            try:
                el = card.css(sel)
                if el:
                    text = el.get_all_text() or ""
                    text = text.strip()
                    if text:
                        return text
            except Exception:
                continue
        # 回退：用整个卡片的文本取第一行
        try:
            text = (card.get_all_text() or "").strip()
            if text:
                first_line = text.split("\n")[0].strip()
                return first_line[:100]
        except Exception:
            pass
        return ""

    def _extract_link(self, card) -> str:
        """从结果卡片提取目标链接（用正则从 HTML 提取 /url?q= 链接）"""
        try:
            # 获取卡片的 HTML 字符串
            html = str(card)
            # Google 搜索结果链接格式: href="/url?q=https://example.com&..."
            import re as _re
            matches = _re.findall(r'/url\?q=(https?://[^"&\s]+)', html)
            for url in matches:
                if "google.com" not in url:
                    return url
            # 备选：直接的 http 链接
            matches2 = _re.findall(r'href="(https?://[^"]+)"', html)
            for url in matches2:
                if "google.com" not in url and "google." not in url:
                    return url
        except Exception:
            pass
        return ""

    def _extract_snippet(self, card) -> str:
        """从结果卡片提取摘要文本"""
        for sel in SNIPPET_SELECTORS:
            try:
                el = card.css(sel)
                if el:
                    text = el.get_all_text() or ""
                    text = text.strip()
                    if len(text) > 5:
                        return text
            except Exception:
                continue
        # 回退：取卡片内所有文本，排除标题行
        try:
            text = (card.get_all_text() or "").strip()
            if text:
                return text[:500]
        except Exception:
            pass
        return ""

    def _extract_next_page(self, response, query: str, current_page: int) -> Optional[str]:
        """提取 Google 搜索结果的下一页链接"""
        # 方案 1: 找 "Next" 链接
        try:
            links = response.css("a[href]")
            for link in links:
                try:
                    text = (link.get_all_text() or "").lower().strip()
                    href = link.attrib.get("href", "")
                except Exception:
                    continue
                if text in ("next", "more results", ">"):
                    if href.startswith("/search?"):
                        return f"https://www.google.com{href}"
        except Exception:
            pass

        # 方案 2: 直接构造翻页 URL（start 参数）
        start = current_page * 10
        params = {"q": query, "hl": self.language, "start": str(start)}
        return f"https://www.google.com/search?{urllib.parse.urlencode(params)}"

    # ── 关联指标（供 UI 显示） ────────────────────────────────────────

    async def on_start(self, resuming: bool = False) -> None:
        await super().on_start(resuming)
        self._visited_urls = set()
        self._item_count = 0
        self._page_count = 0

    async def parse(self, response) -> AsyncGenerator:
        """默认回调 — 由 start_requests 的 custom callbacks 替代"""
        raise NotImplementedError("Use GoogleSearchSpider.start_requests() instead")
        yield  # type check
