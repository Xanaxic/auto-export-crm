"""Google Maps 商家搜索 Spider — Scrapling StealthyFetcher

Google Maps 是纯 JS 渲染，必须使用 StealthyFetcher（隐身 Chromium）。
搜索 → 等待 JS 渲染 → 滚动加载更多 → 提取商家信息。
"""

import re
import urllib.parse
from typing import AsyncGenerator, Optional

from scrapling.spiders import Request
from spiders.base import BaseExportSpider

# ── Google Maps 结果卡片选择器 ──────────────────────────────────────────
# Google Maps 侧边栏结果 DOM 结构（可能随版本变化，保留多套备用）

RESULT_CARD_SELECTORS = [
    "div[role='feed'] > div > div > a",                    # 2023+ layout
    "div[aria-label*='Results for'] a[href*='/maps/place/']",
    "a[aria-label][href*='/maps/place/']",
    "div.Nv2PK a",                                          # older layout
]

BUSINESS_NAME_SELECTORS = [
    ".fontHeadlineSmall",
    ".qBF1Pd",
    ".fontHeadlineSmall span",
    "div[class*='fontHeadline']",
    "h1.fontHeadlineSmall",
]

ADDRESS_SELECTORS = [
    "button[data-item-id='address']",
    "div[class*='rogA2c']",
    "div.Io6YTe",
]

PHONE_SELECTORS = [
    "button[data-item-id*='phone']",
    "button[data-tooltip*='Phone']",
    "a[href^='tel:']",
]

WEBSITE_SELECTORS = [
    "a[data-item-id*='authority']",
    "a[aria-label*='Website']",
    "a[href^='http'][data-value]",
]


class GoogleMapsSpider(BaseExportSpider):
    """Google Maps 商家搜索 Spider

    使用 StealthyFetcher（隐身 Chromium）处理 JS 渲染。
    搜索结果从侧边栏滚动加载的 DOM 中提取。

    提取字段:
        - name: 商家名称
        - address: 地址
        - phone: 电话
        - website: 网站 URL
        - rating: 评分
        - review_count: 评论数

    用法:
        spider = GoogleMapsSpider()
        spider.keyword = "car dealer Dubai"
        spider.target_count = 20
    """

    name = "google-maps"
    platform = "Google Maps"

    keyword: str = ""
    target_count: int = 20
    max_scrolls: int = 10       # 最大滚动次数（每次加载更多结果）

    concurrent_requests: int = 2
    concurrent_requests_per_domain: int = 1
    download_delay: float = 2.0  # Google Maps 需要较慢的速度

    _item_count: int = 0
    _scroll_count: int = 0
    _seen_places: set = set()

    def configure_sessions(self, manager):
        """只用 stealth session — Google Maps 需要 JS 渲染"""
        from scrapling.fetchers import AsyncStealthySession
        stealth_kwargs = {"headless": True}
        # 代理集成（从 config/settings.yaml 自动加载）
        from core.scraper import load_proxy_config
        proxy = load_proxy_config()
        if proxy:
            stealth_kwargs["proxy"] = proxy
            stealth_kwargs["block_webrtc"] = True
        manager.add("stealth", AsyncStealthySession(**stealth_kwargs), default=True)

    # ── 入口 ─────────────────────────────────────────────────────────

    async def start_requests(self) -> AsyncGenerator[Request, None]:
        self._item_count = 0
        self._scroll_count = 0
        self._seen_places = set()

        query = urllib.parse.quote(self.keyword)
        # Google Maps 搜索 URL
        url = f"https://www.google.com/maps/search/{query}/"

        self._emit_log(f"[GoogleMaps] Search: {self.keyword}")
        self._emit_log(f"[GoogleMaps] URL: {url}")
        self._emit_log(f"[GoogleMaps] Loading map results (JS rendering)...")

        yield Request(
            url,
            sid="stealth",
            callback=self.parse_results,
            meta={"query": self.keyword},
        )

    # ── 搜索结果页解析 ───────────────────────────────────────────────

    async def parse_results(self, response) -> AsyncGenerator:
        """解析 Google Maps 搜索结果页面

        Google Maps 侧边栏有两种模式:
        1. 结果列表在 div[role='feed'] 内 — 滚动加载更多
        2. 结果以卡片形式展示 — 逐个提取后点进详情

        策略: 先提取当前可见的结果卡片，然后尝试滚动加载更多。
        """
        import asyncio

        self._emit_log(f"[GoogleMaps] Waiting for results to render...")
        await asyncio.sleep(3)  # 等待 JS 渲染

        # 检测验证
        if await self.is_blocked(response):
            self._emit_log("[GoogleMaps] ⚠ Google 安全验证 — 采集中断")
            return

        while self._scroll_count < self.max_scrolls:
            if self._should_stop() or self._item_count >= self.target_count:
                break

            self._scroll_count += 1
            self._emit_log(f"[GoogleMaps] Scroll {self._scroll_count}/{self.max_scrolls}")

            # 提取当前可见的结果卡片
            cards = self._find_result_cards(response)
            new_cards = 0

            for card in cards:
                if self._should_stop() or self._item_count >= self.target_count:
                    break

                html = str(card)

                # 提取商家名称
                name = self._extract_name(card, html)
                if not name:
                    continue

                # 去重
                if name in self._seen_places:
                    continue
                self._seen_places.add(name)

                # 提取链接: /maps/place/... 
                place_link = self._extract_place_link(html)

                # 提取评分和评论数
                rating = self._extract_rating(html)
                review_count = self._extract_review_count(html)

                # 提取地址/电话/网站（从卡片中可能不完整）
                address = self._extract_address_from_card(html)

                self._item_count += 1
                new_cards += 1

                yield {
                    "name": name,
                    "source_url": place_link or response.url,
                    "contact": "",
                    "country": self.country,
                    "keyword": self.keyword,
                    "note": (
                        f"rating={rating} | reviews={review_count} | address={address} "
                        f"| scroll={self._scroll_count}"
                    ),
                }

            self._emit_log(
                f"[GoogleMaps] Scroll {self._scroll_count}: "
                f"+{new_cards} new, {self._item_count} total"
            )

            if self._item_count >= self.target_count:
                break

            # 滚动加载更多结果
            scrolled = await self._scroll_feed(response)
            if not scrolled:
                self._emit_log("[GoogleMaps] No more results to load")
                break

            await asyncio.sleep(2)  # 等待新结果渲染

    # ── 卡片查找 ─────────────────────────────────────────────────────

    def _find_result_cards(self, response) -> list:
        """多用选择器查找结果卡片"""
        for selector in RESULT_CARD_SELECTORS:
            try:
                cards = response.css(selector)
                if cards:
                    return cards
            except Exception:
                continue
        # 回退：找所有指向 /maps/place/ 的链接
        try:
            cards = response.css("a[href*='/maps/place/']")
        except Exception:
            cards = []
        return cards

    # ── 提取方法 ─────────────────────────────────────────────────────

    @staticmethod
    def _extract_name(card, html: str) -> str:
        """提取商家名称"""
        # 方法 1: aria-label 属性
        m = re.search(r'aria-label="([^"]{3,120})"', html)
        if m:
            label = m.group(1).strip()
            # 过滤非名称类 aria-label（如 "Directions to", "Share" 等）
            skip_prefixes = ("directions", "share", "save", "close", "search", "more")
            if not label.lower().startswith(skip_prefixes):
                return label

        # 方法 2: CSS 选择器提取
        for sel in BUSINESS_NAME_SELECTORS:
            try:
                el = card.css(sel)
                if el:
                    text = el.get_all_text().strip()
                    if text:
                        return text[:200]
            except Exception:
                continue

        # 方法 3: 卡片内文本
        try:
            text = card.get_all_text().strip()
            if text:
                lines = text.split("\n")
                for line in lines:
                    line = line.strip()
                    if len(line) > 2:
                        return line[:200]
        except Exception:
            pass

        return ""

    @staticmethod
    def _extract_place_link(html: str) -> str:
        """提取 /maps/place/... 链接"""
        m = re.search(r'href="(/maps/place/[^"]+)"', html)
        if m:
            return "https://www.google.com" + m.group(1)
        return ""

    @staticmethod
    def _extract_rating(html: str) -> str:
        """提取评分（如 4.5）"""
        # Google Maps 评分格式: "4.5" 或 "4.5 (123)"
        m = re.search(r'(\d+\.?\d*)\s*\(\d+', html)
        if m:
            return m.group(1)
        # 备选: aria-label 中的评分
        m = re.search(r'(\d+\.?\d*)\s*stars', html, re.I)
        if m:
            return m.group(1)
        return ""

    @staticmethod
    def _extract_review_count(html: str) -> str:
        """提取评论数"""
        m = re.search(r'\((\d[\d,]*)\)', html)
        if m:
            return m.group(1)
        m = re.search(r'(\d[\d,]*)\s*reviews?', html, re.I)
        if m:
            return m.group(1)
        return ""

    @staticmethod
    def _extract_address_from_card(html: str) -> str:
        """从卡片中提取地址信息"""
        # Google Maps 结果卡片中的地址通常在名称下方的几行文本中
        # 回退方案：提取卡片内可能包含地址的长行
        lines = re.findall(r'>([^<]{10,100})<', html)
        for line in lines:
            line = line.strip()
            # 地址通常含街道/城市关键词或数字
            if re.search(r'(street|road|ave|blvd|district|city|dubai|uae|china)', line, re.I):
                return line
        return ""

    # ── 滚动加载 ─────────────────────────────────────────────────────

    async def _scroll_feed(self, response) -> bool:
        """滚动侧边栏加载更多结果

        通过 JS evaluate 滚动 div[role='feed']。
        返回 True 如果成功滚动，False 如果无法滚动。
        """
        import asyncio
        try:
            # 尝试多种滚动方式
            scripts = [
                # 滚动 feed 容器到底部
                """
                (function() {
                    var feed = document.querySelector("div[role='feed']");
                    if (feed) {
                        var before = feed.children.length;
                        feed.scrollTop = feed.scrollHeight;
                        return before;
                    }
                    return null;
                })()
                """,
                # 通用页面滚动
                "(() => { window.scrollBy(0, 800); return true; })()",
            ]
            for script in scripts:
                try:
                    result = await response.evaluate(script)
                    if result:
                        return True
                except Exception:
                    continue

            return False
        except Exception:
            return False

    # ── 验证检测 ─────────────────────────────────────────────────────

    async def is_blocked(self, response) -> bool:
        """检测 Google Maps 验证/限流"""
        if response.status in {429, 403}:
            self._emit_log(f"[GoogleMaps] BLOCKED: HTTP {response.status}")
            return True

        try:
            body = (response.body or b"")[:5000].decode("utf-8", errors="replace").lower()
            if "unusual traffic" in body or "recaptcha" in body:
                self._emit_log("[GoogleMaps] BLOCKED: security challenge detected")
                return True
            url = response.url.lower()
            if "/sorry/" in url:
                self._emit_log("[GoogleMaps] BLOCKED: redirected to /sorry/")
                return True
        except Exception:
            pass

        return False

    # ── 生命周期 ────────────────────────────────────────────────────

    async def on_start(self, resuming: bool = False) -> None:
        await super().on_start(resuming)
        self._item_count = 0
        self._scroll_count = 0
        self._seen_places = set()

    async def parse(self, response) -> AsyncGenerator:
        raise NotImplementedError("Use start_requests with custom callbacks")
        yield
