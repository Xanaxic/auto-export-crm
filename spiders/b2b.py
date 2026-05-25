"""B2B 平台 Spider — 阿里巴巴国际站 / Made-in-China / TradeKey 等

全部使用 Fetcher (curl_cffi) 轻量采集，无需浏览器。
"""
import re
import urllib.parse
from typing import AsyncGenerator, Optional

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
        self.configure_light_session(manager, default=True)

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
                "contact": "",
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


# ═══════════════════════════════════════════════════════════════════════════════
# MadeInChinaSpider — 中国制造网
# ═══════════════════════════════════════════════════════════════════════════════

class MadeInChinaSpider(BaseExportSpider):
    """Made-in-China.com 产品搜索

    搜索 URL:
        /productdirectory.do?subaction=hunt&style=b&mode=and&code=0
        &comProvince=nolimit&order=0&isOpenCorrection=1&org=top
        &searchType=0&word=KEYWORD

    产品卡片: div.catlog-prod → .prod-name (标题) + a[href] (链接)
    翻页: 页面含分页链接

    用法:
        spider = MadeInChinaSpider()
        spider.keyword = "auto parts"
        spider.target_count = 20
    """

    name = "made-in-china"
    platform = "MadeInChina"

    keyword: str = ""
    max_pages: int = 5

    concurrent_requests: int = 4
    concurrent_requests_per_domain: int = 2
    download_delay: float = 1.0

    _item_count: int = 0
    _page_count: int = 0
    _seen_pids: set = set()

    def configure_sessions(self, manager):
        """只用 light session — MIC 页面是服务端渲染 HTML"""
        self.configure_light_session(manager, default=True)

    # ── 入口 ─────────────────────────────────────────────────────────

    async def start_requests(self) -> AsyncGenerator[Request, None]:
        self._item_count = 0
        self._page_count = 0
        self._seen_pids = set()

        query = urllib.parse.quote(self.keyword)
        url = (
            "https://www.made-in-china.com/productdirectory.do"
            f"?subaction=hunt&style=b&mode=and&code=0"
            f"&comProvince=nolimit&order=0&isOpenCorrection=1"
            f"&org=top&searchType=0&word={query}"
        )
        self._emit_log(f"[MadeInChina] Search: {self.keyword}")
        self._emit_log(f"[MadeInChina] URL: {url}")

        yield Request(url, sid="light", callback=self.parse_list,
                      meta={"page": 1})

    # ── 列表页解析 ──────────────────────────────────────────────────

    async def parse_list(self, response) -> AsyncGenerator:
        page = response.meta.get("page", 1)
        self._page_count = page
        self._emit_log(f"[MIC] Parsing page {page}...")

        # 检测验证页
        if self._check_captcha(response):
            self._emit_log("[MIC] ⚠ CAPTCHA/验证页 — 采集中断")
            return

        # 提取产品卡片: div.catlog-prod (catlog-prod-hot / catlog-prod-second)
        cards = response.css("div.catlog-prod")
        self._emit_log(f"[MIC] Page {page}: {len(cards)} cards")

        for card in cards:
            if self._should_stop() or self._item_count >= self.target_count:
                break

            html = str(card)

            # 提取标题: .prod-name.ellipsis
            title = self._extract_title(card, html)

            # 提取链接
            link = self._extract_link(card, html)
            if not link:
                continue

            # 去重（用链接或标题 MD5）
            dedup_key = link or title
            if dedup_key in self._seen_pids:
                continue
            self._seen_pids.add(dedup_key)

            # 提取公司名
            company = self._extract_company(html)

            self._item_count += 1
            yield {
                "name": title or f"MIC Product #{self._item_count}",
                "source_url": link,
                "contact": "",
                "country": self.country,
                "keyword": self.keyword,
                "note": f"page={page} | company={company}",
            }

        # 翻页
        if page < self.max_pages and self._item_count < self.target_count and not self._should_stop():
            next_url = self._extract_next_page(response, page)
            if next_url:
                self._emit_log(f"[MIC] Next page: {page + 1}")
                yield Request(next_url, sid="light", callback=self.parse_list,
                              meta={"page": page + 1})

    # ── 提取辅助 ────────────────────────────────────────────────────

    @staticmethod
    def _check_captcha(response) -> bool:
        """检测是否被重定向到验证页"""
        try:
            url = response.url.lower()
            if "captcha" in url or "verification" in url:
                return True
            body = (response.body or b"")[:2000].decode("utf-8", errors="replace").lower()
            if "captcha" in body or "verify you are human" in body:
                return True
        except Exception:
            pass
        return False

    @staticmethod
    def _extract_title(card, html: str) -> str:
        """从产品卡片提取标题"""
        # 方法 1: .prod-name.ellipsis 选择器
        try:
            name_el = card.css(".prod-name")
            if name_el:
                text = name_el.get_all_text().strip()
                if text:
                    return text[:200]
        except Exception:
            pass
        # 方法 2: img alt 属性
        m = re.search(r'alt="([^"]{5,200})"', html, re.I)
        if m:
            return m.group(1).strip()
        # 方法 3: 卡片内文本第一行
        try:
            text = card.get_all_text()
            if text:
                lines = [l.strip() for l in text.split("\n") if len(l.strip()) > 5]
                for line in lines:
                    return line[:200]
        except Exception:
            pass
        return ""

    @staticmethod
    def _extract_link(card, html: str) -> str:
        """从产品卡片提取产品链接"""
        # 查找 /product/... 或 /products-search/... 链接
        m = re.search(r'href="(//www\.made-in-china\.com/[^"]*product[^"]*)"', html, re.I)
        if m:
            link = m.group(1)
            if not link.startswith("http"):
                link = "https:" + link
            return link
        # 备选：任意相对链接
        m = re.search(r'href="(//www\.made-in-china\.com/[^"]+)"', html)
        if m:
            link = m.group(1)
            if not link.startswith("http"):
                link = "https:" + link
            return link
        return ""

    @staticmethod
    def _extract_company(html: str) -> str:
        """从产品卡片提取公司名"""
        # MIC 公司链接通常形如 /company/... 或 showroom/
        m = re.search(r'made-in-china\.com/(?:company|showroom)/([^/"\s]+)', html, re.I)
        if m:
            return m.group(1).replace("-", " ").title()
        return ""

    def _extract_next_page(self, response, current_page: int) -> Optional[str]:
        """提取下一页 URL"""
        next_page = current_page + 1
        query = urllib.parse.quote(self.keyword)
        return (
            "https://www.made-in-china.com/productdirectory.do"
            f"?subaction=hunt&style=b&mode=and&code=0"
            f"&comProvince=nolimit&order=0&isOpenCorrection=1"
            f"&org=top&searchType=0&word={query}"
            f"&page={next_page}"
        )

    # ── 生命周期 ────────────────────────────────────────────────────

    async def on_start(self, resuming: bool = False) -> None:
        await super().on_start(resuming)
        self._item_count = 0
        self._page_count = 0
        self._seen_pids = set()

    async def parse(self, response) -> AsyncGenerator:
        raise NotImplementedError("Use start_requests with custom callbacks")
        yield


# ═══════════════════════════════════════════════════════════════════════════════
# TradeKeySpider — TradeKey.com
# ═══════════════════════════════════════════════════════════════════════════════

class TradeKeySpider(BaseExportSpider):
    """TradeKey.com 产品搜索

    搜索 URL:
        /search/index.html?action=product_search&search_in=1&wit=
        &pag=PAGE&criteria=2&type=product&keyword=KEYWORD

    产品卡片: div.col-12.col-md-4.col-lg-3.col-xl-2.item → img[alt] (标题) + a[href] (链接)
    翻页: 通过 pag=N 参数

    用法:
        spider = TradeKeySpider()
        spider.keyword = "auto parts"
        spider.target_count = 20
    """

    name = "tradekey"
    platform = "TradeKey"

    keyword: str = ""
    max_pages: int = 5

    concurrent_requests: int = 4
    concurrent_requests_per_domain: int = 2
    download_delay: float = 1.0

    _item_count: int = 0
    _page_count: int = 0
    _seen_urls: set = set()

    def configure_sessions(self, manager):
        """只用 light session"""
        self.configure_light_session(manager, default=True)

    # ── 入口 ─────────────────────────────────────────────────────────

    async def start_requests(self) -> AsyncGenerator[Request, None]:
        self._item_count = 0
        self._page_count = 0
        self._seen_urls = set()

        query = urllib.parse.quote(self.keyword)
        url = (
            "https://www.tradekey.com/search/index.html"
            f"?action=product_search&search_in=1&wit="
            f"&pag=1&criteria=2&type=product&keyword={query}"
        )
        self._emit_log(f"[TradeKey] Search: {self.keyword}")
        self._emit_log(f"[TradeKey] URL: {url}")

        yield Request(url, sid="light", callback=self.parse_list,
                      meta={"page": 1})

    # ── 列表页解析 ──────────────────────────────────────────────────

    async def parse_list(self, response) -> AsyncGenerator:
        page = response.meta.get("page", 1)
        self._page_count = page
        self._emit_log(f"[TradeKey] Parsing page {page}...")

        # 产品卡片: div.col-12.col-md-4.col-lg-3.col-xl-2.item
        cards = response.css("div.item")
        self._emit_log(f"[TradeKey] Page {page}: {len(cards)} cards")

        for card in cards:
            if self._should_stop() or self._item_count >= self.target_count:
                break

            html = str(card)

            # 提取标题: img alt 属性（TradeKey 的产品名在图片 alt 中）
            title = self._extract_title(html)

            # 提取链接: a[href] → /product_view/Name-ID.html
            link = self._extract_link(html)

            if not link:
                continue

            if link in self._seen_urls:
                continue
            self._seen_urls.add(link)

            self._item_count += 1
            yield {
                "name": title or f"TradeKey Product #{self._item_count}",
                "source_url": link,
                "contact": "",
                "country": self.country,
                "keyword": self.keyword,
                "note": f"page={page}",
            }

        # 翻页
        if page < self.max_pages and self._item_count < self.target_count and not self._should_stop():
            next_url = self._build_page_url(page + 1)
            self._emit_log(f"[TradeKey] Next page: {page + 1}")
            yield Request(next_url, sid="light", callback=self.parse_list,
                          meta={"page": page + 1})

    # ── 提取辅助 ────────────────────────────────────────────────────

    @staticmethod
    def _extract_title(html: str) -> str:
        """从产品卡片提取标题（img alt 属性）"""
        m = re.search(r'alt="([^"]{3,200})"', html, re.I)
        if m:
            title = m.group(1).strip()
            # 过滤非标题类 alt（如 "Product Image", "Photo" 等）
            skip = {"product image", "photo", "image", "picture", "logo", "icon"}
            if title.lower() not in skip and len(title) > 3:
                return title
        return ""

    @staticmethod
    def _extract_link(html: str) -> str:
        """从产品卡片提取产品链接"""
        m = re.search(r'href="((?:https?:)?//www\.tradekey\.com/product_view/[^"]+)"', html, re.I)
        if m:
            link = m.group(1)
            if link.startswith("//"):
                link = "https:" + link
            return link
        # 备选：任意 product_view 链接
        m = re.search(r'href="(/product_view/[^"]+)"', html)
        if m:
            return "https://www.tradekey.com" + m.group(1)
        return ""

    def _build_page_url(self, page: int) -> str:
        """构造翻页 URL"""
        query = urllib.parse.quote(self.keyword)
        return (
            "https://www.tradekey.com/search/index.html"
            f"?action=product_search&search_in=1&wit="
            f"&pag={page}&criteria=2&type=product&keyword={query}"
        )

    # ── 生命周期 ────────────────────────────────────────────────────

    async def on_start(self, resuming: bool = False) -> None:
        await super().on_start(resuming)
        self._item_count = 0
        self._page_count = 0
        self._seen_urls = set()

    async def parse(self, response) -> AsyncGenerator:
        raise NotImplementedError("Use start_requests with custom callbacks")
        yield
