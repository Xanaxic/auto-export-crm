"""1688.com 采集器 — CDP 模式连接用户已登录 Chrome

1688 搜索必须登录，因此使用 CDP 复用用户真实浏览器的登录态。
类似 Instagram 的 CDP 方案：连接日常 Chrome → 搜索 → 解析 → 提取。
"""
import re
import time
import random
from pathlib import Path
from typing import List, Dict, Callable, Optional

from core.scraper import ScraperBase
from core.database import LeadManager


class Scraper1688(ScraperBase):
    """1688 产品搜索采集器（CDP 模式）"""

    def __init__(self):
        super().__init__(headless=False)

    def search(
        self,
        keyword: str,
        target_count: int = 20,
        region: str = "",
        log_callback: Optional[Callable[[str], None]] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> List[Dict]:
        """搜索 1688 产品并提取信息

        使用 CDP 连接用户 Chrome（需要已登录 1688）
        """
        def log(msg: str):
            if log_callback:
                log_callback(msg)

        def progress(current: int, total: int):
            if progress_callback:
                progress_callback(current, total)

        def should_stop() -> bool:
            if stop_check:
                return stop_check()
            return False

        results: List[Dict] = []
        query = keyword
        if region:
            query = f"{keyword} {region}"

        log(f"[1688] Search: {query} | Target: {target_count}")
        log("[1688] Connecting to Chrome (CDP)...")
        self.start(use_cdp=True)

        try:
            # 构造搜索 URL
            import urllib.parse
            encoded = urllib.parse.quote(query)
            search_url = f"https://s.1688.com/selloffer/offer_search.htm?keywords={encoded}&n=y"
            
            log(f"[1688] Opening search page...")
            self.page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            self.random_delay(3, 6)

            # 检查是否需要登录
            current_url = self.page.url.lower()
            if "login" in current_url:
                log("[1688] Login required! Please log in to 1688 in the Chrome window.")
                log("[1688] Waiting for login (max 300s)...")
                if not self._wait_for_login(log, should_stop):
                    log("[1688] Login timeout or cancelled")
                    return results

            page_num = 1
            while len(results) < target_count:
                if should_stop():
                    break

                log(f"[1688] Parsing page {page_num}...")
                page_results = self._parse_results()
                log(f"[1688] Page {page_num}: {len(page_results)} products")

                for item in page_results:
                    if should_stop() or len(results) >= target_count:
                        break

                    # 访问产品详情页获取更多信息
                    if item.get("url"):
                        detail = self._extract_detail(item["url"], log)
                        if detail.get("price"):
                            item["price"] = detail["price"]
                        if detail.get("company"):
                            item["company"] = detail["company"]

                    lead_id = LeadManager.add(
                        name=item.get("title", ""),
                        platform="1688",
                        source_url=item.get("url", ""),
                        contact=item.get("company", item.get("url", "")),
                        country=region or "CN",
                        keyword=keyword,
                        note=item.get("price", ""),
                    )
                    if lead_id:
                        results.append(item)
                        progress(len(results), target_count)
                        log(f"  + #{lead_id} {item.get('title', '')[:40]} | {item.get('price', '')}")

                    self.random_delay(1, 3)

                # 翻页
                if len(results) < target_count and not should_stop():
                    if not self._next_page(log):
                        log("[1688] No more pages")
                        break
                    page_num += 1
                    self.random_delay(2, 5)

        except Exception as e:
            log(f"[1688] Error: {e}")
        finally:
            self.close()

        log(f"[1688] Done: {len(results)} products")
        return results

    # ── 解析 ────────────────────────────────────────────────────────

    def _parse_results(self) -> List[Dict]:
        """解析当前页面的产品列表"""
        results = []
        try:
            # 1688 产品卡片选择器
            cards = self.page.locator(
                "div[class*=offer-list] div[class*=offer-item], "
                "div[class*=sm-offer-item], "
                "div.offer-list-item"
            ).all()

            if not cards:
                # 备选
                cards = self.page.locator(
                    "div[class*=offer], div[class*=list-item], div[class*=product]"
                ).all()

            for card in cards[:50]:
                try:
                    inner = card.inner_text(timeout=3000)
                    if not inner or len(inner) < 10:
                        continue

                    # 提取标题
                    title = ""
                    for sel in ["h3", ".offer-title", "[class*=title]", "a[class*=title]"]:
                        try:
                            el = card.locator(sel).first
                            if el.count() > 0:
                                title = el.inner_text(timeout=2000).strip()
                                if title:
                                    break
                        except Exception:
                            continue
                    if not title:
                        lines = [l.strip() for l in inner.split("\n") if l.strip()]
                        title = lines[0] if lines else ""

                    # 提取链接
                    url = ""
                    try:
                        a_els = card.locator("a[href]").all()
                        for a_el in a_els:
                            href = a_el.get_attribute("href") or ""
                            if "/offer/" in href and "1688.com" in href:
                                url = href.split("?")[0]
                                break
                    except Exception:
                        pass

                    # 提取价格
                    price = ""
                    for sel in ["[class*=price]", ".price", "em"]:
                        try:
                            el = card.locator(sel).first
                            if el.count() > 0:
                                price = el.inner_text(timeout=2000).strip()
                                if price and any(c.isdigit() for c in price):
                                    break
                        except Exception:
                            continue

                    if title:
                        results.append({
                            "title": title,
                            "url": url,
                            "price": price,
                            "company": "",
                        })
                except Exception:
                    continue
        except Exception:
            pass

        return results

    def _extract_detail(self, url: str, log) -> Dict:
        """访问产品详情页提取价格和公司信息"""
        result = {"price": "", "company": ""}
        if not url:
            return result

        try:
            page = self.context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=15000)
            self.random_delay(1, 3)

            text = page.inner_text("body", timeout=5000)

            # 提取价格
            price_match = re.search(
                r'[¥￥]\s*[\d,.]+(?:\s*[-–~]\s*[¥￥]?\s*[\d,.]+)?', text
            )
            if price_match:
                result["price"] = price_match.group(0)

            # 提取公司名
            company_match = re.search(
                r'(?:公司|工厂|厂家|企业)[名称]?[：:\s]*([^\n]{4,30})', text
            )
            if company_match:
                result["company"] = company_match.group(1).strip()

            page.close()
        except Exception:
            pass

        return result

    # ── 翻页 ────────────────────────────────────────────────────────

    def _next_page(self, log) -> bool:
        """点击下一页"""
        try:
            next_btn = self.page.locator(
                "a.next, a[class*=next], .pagination a:has-text('>'), "
                ".pagination a:has-text('next'), [class*=next-page]"
            ).first
            if next_btn.count() > 0 and next_btn.is_visible(timeout=2000):
                next_btn.click(timeout=5000)
                self.random_delay(3, 6)
                return True
        except Exception:
            pass

        log("[1688] Next page button not found")
        return False

    # ── 登录等待 ────────────────────────────────────────────────────

    def _wait_for_login(self, log, should_stop, timeout_sec=300) -> bool:
        """等待用户手动登录 1688"""
        start = time.time()
        last_remind = 0
        while time.time() - start < timeout_sec:
            if should_stop():
                return False

            try:
                url = self.page.url.lower()
            except Exception:
                return False

            if "login" not in url and "1688.com" in url:
                log("[1688] Login successful!")
                return True

            elapsed = int(time.time() - start)
            if elapsed - last_remind > 20:
                remaining = timeout_sec - elapsed
                log(f"[1688] Waiting for login... {remaining}s remaining")
                last_remind = elapsed

            time.sleep(3)

        log("[1688] Login timeout")
        return False
