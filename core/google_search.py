"""Google 搜索交互 Mixin — 为 WhatsApp/Instagram 等提供 Google SERP 操作能力

使用 Playwright page/context，复用于任何继承 ScraperBase 的采集器。
"""
import re
import time
import random
from pathlib import Path
from typing import List, Dict, Callable, Optional


class GoogleSearchMixin:
    """Google 搜索交互方法集 — 混入 ScraperBase 子类使用

    要求宿主类拥有:
      - self.page, self.context (Playwright)
      - self.headless
      - self.random_delay(min, max)
      - self.scroll_down(n)
      - self.relaunch_headful(goto_url)
      - self.relaunch_headless(goto_url)
    """

    def _init_google_mixin(self):
        """在 __init__ 中调用以初始化调试目录"""
        if not hasattr(self, '_debug_dir'):
            self._debug_dir = Path(__file__).parent.parent / "data" / "debug_screenshots"
            self._debug_dir.mkdir(parents=True, exist_ok=True)

    # ── 搜索交互 ──────────────────────────────────────────────────

    def _perform_search(self, query: str, log: Optional[Callable[[str], None]] = None):
        """模拟真实用户在 Google 搜索框输入并搜索"""
        def _log(msg: str):
            if log:
                log(msg)

        current_url = self.page.url
        if "google.com" not in current_url:
            _log("[Search] Navigating to Google...")
            self.page.goto("https://www.google.com", wait_until="domcontentloaded", timeout=30000)
            self.random_delay(3, 6)

        self.scroll_down(random.randint(0, 2))
        self.random_delay(1, 3)
        self._handle_cookie_consent()

        search_selectors = [
            "textarea[name='q']", "input[name='q']",
            "[aria-label*='Search']", "[title='Search']",
        ]
        search_box = None
        for sel in search_selectors:
            try:
                el = self.page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=3000):
                    search_box = el
                    break
            except Exception:
                continue

        if not search_box:
            if self._check_security_challenge():
                return False
            _log("[Search] Using URL direct search...")
            encoded_query = query.replace(" ", "+")
            self.page.goto(
                f"https://www.google.com/search?q={encoded_query}&num=10&hl=en",
                wait_until="domcontentloaded", timeout=30000)
            self.random_delay(3, 6)
            return True

        search_box.click(timeout=10000)
        self.random_delay(0.5, 1.5)
        try:
            search_box.fill("", timeout=5000)
            self.random_delay(0.3, 0.8)
        except Exception:
            pass

        for char in query:
            search_box.type(char, delay=random.randint(50, 200))
            if random.random() < 0.1:
                self.random_delay(0.3, 1.0)

        self.random_delay(1, 3)
        self.page.keyboard.press("Enter")
        self.page.wait_for_load_state("domcontentloaded", timeout=30000)
        self.random_delay(3, 6)
        self._handle_cookie_consent()
        return True

    # ── 翻页 ──────────────────────────────────────────────────────

    def _go_to_next_page(self) -> bool:
        try:
            for sel in [
                "a:has-text('Next')", "a:has-text('下一页')",
                "a[aria-label='Next page']", "a#pnnext",
                "a:has(> span:has-text('Next'))",
            ]:
                el = self.page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=3000):
                    el.click(timeout=10000)
                    self.page.wait_for_load_state("domcontentloaded", timeout=30000)
                    self.random_delay(3, 6)
                    return True
            return False
        except Exception:
            return False

    # ── Cookie 处理 ──────────────────────────────────────────────

    def _handle_cookie_consent(self):
        try:
            for btn in [
                'button:has-text("Reject all")', 'button:has-text("Accept all")',
                'button:has-text("拒绝全部")', 'button:has-text("接受全部")',
                '[id*="reject"]', '[id*="accept"]',
                'form[action*="consent"] button', 'div[role="dialog"] button',
            ]:
                locator = self.page.locator(btn)
                if locator.count() > 0:
                    try:
                        locator.first.click(timeout=5000)
                        self.random_delay(0.5, 1.5)
                        break
                    except Exception:
                        continue
        except Exception:
            pass

    # ── 安全验证检测 ──────────────────────────────────────────────

    def _check_security_challenge(self) -> bool:
        try:
            url = self.page.url.lower()
        except Exception:
            return True

        if any(p in url for p in [
            "sorry/index", "google.com/sorry",
            "accounts.google.com/interstitials", "google.com/unsupported",
        ]):
            return True

        is_normal = (
            "/search?" in url or "/webhp?" in url
            or url.rstrip("/") in ("https://www.google.com", "https://google.com")
        )
        if is_normal:
            try:
                body_text = self.page.locator("body").inner_text(timeout=3000).lower()
                if any(kw in body_text for kw in [
                    "unusual traffic", "our systems have detected",
                    "unusual activity", "automated requests", "异常流量",
                ]):
                    return True
            except Exception:
                pass
            return False

        if "google.com" in url:
            try:
                if self.page.locator(
                    ".recaptcha-checkbox-border, .g-recaptcha, "
                    "iframe[src*='recaptcha'][width]:not([width='0']), "
                    "#captcha-form, [data-captcha]"
                ).count() > 0:
                    return True
            except Exception:
                pass
            try:
                title = self.page.title().lower()
                if any(kw in title for kw in ["sorry", "captcha", "before you continue"]):
                    return True
            except Exception:
                pass
            return False

        try:
            if self.page.locator(
                ".recaptcha-checkbox-border, .g-recaptcha, "
                "iframe[src*='recaptcha'][width]:not([width='0'])"
            ).count() > 0:
                return True
        except Exception:
            pass

        try:
            body_text = self.page.locator("body").inner_text(timeout=5000).lower()
            title = self.page.title().lower()
            for kw in [
                "unusual traffic", "captcha", "i'm not a robot",
                "verify you're a human", "before you continue",
                "我不是机器人", "异常流量", "人机验证",
            ]:
                if kw in body_text:
                    return True
            for kw in ["verify", "captcha", "robot", "unusual", "sorry"]:
                if kw in title:
                    return True
        except Exception:
            pass

        return False

    # ── 验证处理 ──────────────────────────────────────────────────

    def _handle_challenge(self, query, log, stop_check, context_desc=""):
        def _log(msg):
            if log: log(msg)

        _log("")
        _log("=" * 50)
        _log("  Google security challenge detected!")
        _log("  Browser window will pop up for manual verification")
        _log("=" * 50)
        _log("")

        self._save_debug_screenshot("challenge_detected")

        if self.headless:
            _log(f"[Verify] {context_desc} - launching visible browser...")
            current_url = self.page.url
            self.relaunch_headful(goto_url=current_url)
        else:
            _log(f"[Verify] {context_desc} - please complete in browser window")

        if not self._wait_for_manual_challenge_resolution(log, stop_check):
            raise Exception("Verification timeout or cancelled")

        _log("[Verify] Challenge passed, switching back to headless...")
        need_research = "/search?" not in self.page.url.lower()
        current_url = self.page.url
        self.relaunch_headless(goto_url=current_url)

        if need_research:
            _log("[Verify] Page reset, re-searching...")
            if not self._perform_search(query, log) or self._check_security_challenge():
                raise Exception("Still challenged after re-search")

    def _wait_for_manual_challenge_resolution(self, log, stop_check, timeout_sec=300):
        def _log(msg):
            if log: log(msg)

        _log(f"[Wait] Max {timeout_sec}s, please complete verification in browser...")
        start = time.time()
        last_notify = 0

        while time.time() - start < timeout_sec:
            if stop_check():
                return False
            time.sleep(3)

            try:
                self.page.evaluate("1")
            except Exception:
                _log("[Wait] Browser window closed, verification interrupted")
                return False

            try:
                if not self._check_security_challenge():
                    try:
                        url = self.page.url.lower()
                        if "/search?" in url or "google.com" == url.rstrip("/"):
                            self.random_delay(2, 3)
                            return True
                        if self.page.locator("div.g, div[data-result-index], h3").count() > 0:
                            self.random_delay(2, 3)
                            return True
                    except Exception:
                        pass
                    self.random_delay(2, 3)
                    return True
            except Exception:
                return False

            elapsed = int(time.time() - start)
            if elapsed - last_notify >= 15:
                _log(f"[Wait] Still waiting... {timeout_sec - elapsed}s remaining")
                last_notify = elapsed

        _log("[Wait] Timeout")
        return False

    # ── 搜索结果解析 ──────────────────────────────────────────────

    def _parse_results(self) -> List[Dict]:
        if self._check_security_challenge():
            raise Exception("Google security challenge triggered")

        selectors = [
            "div.g", "div[data-result-index]", "div[data-header-feature] + div",
            "div#search div[data-sokoban-container]", "div#search div[data-ved]",
            "div.MjjYud", "div.g.Ww4FFb",
        ]
        cards = []
        for sel in selectors:
            try:
                cards = self.page.locator(sel).all()
                if cards: break
            except Exception:
                continue
        if not cards:
            try:
                cards = self.page.locator("div#search div:has(h3)").all()
            except Exception:
                pass

        results = []
        for card in cards:
            try:
                title = ""
                for ts in ["h3", "a h3", "[role='heading']", "h3.LC20lb"]:
                    try:
                        el = card.locator(ts).first
                        if el.count() > 0:
                            txt = el.inner_text(timeout=3000).strip()
                            if txt: title = txt; break
                    except Exception: continue

                link = ""
                for ls in ["a[href]", "a"]:
                    try:
                        for a_el in card.locator(ls).all():
                            href = a_el.get_attribute("href") or ""
                            if href.startswith("http") and "google." not in href:
                                link = href; break
                        if link: break
                    except Exception: continue

                snippet = ""
                for ss in [".VwiC3b", ".s3v94d", "span", ".aCOpRe", ".ISZcjZ"]:
                    try:
                        el = card.locator(ss).first
                        if el.count() > 0:
                            text = el.inner_text(timeout=3000).strip()
                            if len(text) > 5: snippet = text; break
                    except Exception: continue

                if title and link:
                    results.append({
                        "name": title, "source_url": link,
                        "contact": link, "snippet": snippet, "country": "",
                    })
            except Exception:
                continue
        return results

    # ── 辅助 ──────────────────────────────────────────────────────

    def _save_debug_screenshot(self, name: str):
        try:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filepath = self._debug_dir / f"{name}_{timestamp}.png"
            self.page.screenshot(path=str(filepath), full_page=True)
        except Exception:
            pass
