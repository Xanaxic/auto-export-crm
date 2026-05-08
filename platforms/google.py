import re
import random
import time
from pathlib import Path
from typing import List, Dict, Callable, Optional
from core.scraper import ScraperBase
from core.database import LeadManager


class GoogleScraper(ScraperBase):
    """Google 搜索结果采集器（持久化 Profile + 自然行为版）"""

    def __init__(self, headless: bool = True):
        super().__init__(headless=headless)
        self._debug_dir = Path(__file__).parent.parent / "data" / "debug_screenshots"
        self._debug_dir.mkdir(parents=True, exist_ok=True)

    def search(
        self,
        keyword: str,
        target_count: int = 20,
        region: str = "",
        log_callback: Optional[Callable[[str], None]] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> List[Dict]:
        """
        执行 Google 搜索采集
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

        log(f"[启动] 关键词: {query} | 目标: {target_count}")
        self.start(use_cdp=False)

        try:
            log("[行为] 模拟真实用户搜索...")
            search_ok = self._perform_search(query, log)

            # 搜索后检测验证
            if not search_ok or self._check_security_challenge():
                self._handle_challenge(query, log, should_stop, "首次搜索")

            page_idx = 1
            visited_urls = set()  # 已访问 URL 去重，避免重复请求
            while len(results) < target_count:
                if should_stop():
                    log("[停止] 用户取消任务")
                    break

                # 检查是否触发验证
                if self._check_security_challenge():
                    self._handle_challenge(query, log, should_stop, f"第{page_idx}页")
                    continue  # 回到循环开头重新解析当前页

                # 解析搜索结果
                page_results = self._parse_results()
                log(f"[解析] 第 {page_idx} 页提取到 {len(page_results)} 条结果")

                if not page_results:
                    log("[结束] 没有更多结果")
                    break

                for item in page_results:
                    if should_stop():
                        break
                    if len(results) >= target_count:
                        break

                    # 去重：已在本次会话中处理过的 URL 直接跳过
                    url = item["source_url"]
                    if url in visited_urls:
                        log(f"  跳过重复: {item['name'][:40]}")
                        continue
                    visited_urls.add(url)

                    # 访问实际页面提取联系方式（新标签页，不影响搜索页）
                    log(f"  [访问] {item['name'][:35]}...")
                    contacts = self._extract_from_page(item["source_url"])
                    if contacts["email"]:
                        item["contact"] = contacts["email"]
                        log(f"    ✓ 邮箱: {contacts['email'][:50]}")
                    elif contacts["phone"]:
                        item["contact"] = contacts["phone"]
                        log(f"    ✓ 电话: {contacts['phone'][:30]}")
                    else:
                        item["contact"] = item.get("contact", item["source_url"])
                        log(f"    - 未找到联系方式，使用URL")

                    # 存入数据库
                    lead_id = LeadManager.add(
                        name=item["name"],
                        platform="Google",
                        source_url=item["source_url"],
                        contact=item["contact"],
                        country=region or "",
                        keyword=keyword,
                        note=item.get("snippet", "")[:200],
                    )

                    if lead_id:
                        results.append(item)
                        progress(len(results), target_count)
                        log(f"  ✓ {len(results)}. {item['name'][:40]}")
                    else:
                        log(f"  跳过重复: {item['name'][:40]}")

                    # 页面访问 + 结果间隔延迟
                    self.random_delay(2.0, 5.0)

                if len(results) >= target_count:
                    break

                # 翻页
                if not self._go_to_next_page():
                    log("[结束] 无法翻页或到达末尾")
                    break
                page_idx += 1
                self.random_delay(4, 8)  # 翻页后更长的等待

        except Exception as e:
            log(f"[异常] {e}")
        finally:
            self.close()

        log(f"[完成] 共采集 {len(results)} 条记录")
        return results

    def _perform_search(self, query: str, log: Optional[Callable[[str], None]] = None):
        """模拟真实用户在 Google 搜索框输入并搜索（增强版）"""
        def _log(msg: str):
            if log:
                log(msg)

        # 首先确保我们在 Google 首页，并做一些自然行为
        current_url = self.page.url
        if "google.com" not in current_url:
            _log("[搜索] 导航到 Google 首页...")
            self.page.goto("https://www.google.com", wait_until="domcontentloaded", timeout=30000)
            self.random_delay(3, 6)

        # 在首页做一些随机滚动，模拟看到页面后的自然反应
        self.scroll_down(random.randint(0, 2))
        self.random_delay(1, 3)

        # 处理 Cookie 弹窗（如果还有）
        self._handle_cookie_consent()

        # 定位搜索框
        search_selectors = [
            "textarea[name='q']",
            "input[name='q']",
            "[aria-label*='Search']",
            "[title='Search']",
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
            # 如果找不到搜索框，可能已经在结果页或触发验证
            if self._check_security_challenge():
                return False  # 让 search() 方法统一处理验证
            # 备用方案：直接通过 URL 搜索
            _log("[搜索] 未找到搜索框，使用 URL 直接搜索")
            encoded_query = query.replace(" ", "+")
            search_url = f"https://www.google.com/search?q={encoded_query}&num=10&hl=en"
            self.page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            self.random_delay(3, 6)
            return True

        # 点击搜索框（模拟用户看到输入框后点击的动作）
        search_box.click(timeout=10000)
        self.random_delay(0.5, 1.5)

        # 清空现有内容（如果有）
        try:
            search_box.fill("", timeout=5000)
            self.random_delay(0.3, 0.8)
        except Exception:
            pass

        # 逐字输入，模拟真实打字（每个字符随机延迟）
        for char in query:
            search_box.type(char, delay=random.randint(50, 200))
            # 偶尔停顿模拟思考
            if random.random() < 0.1:
                self.random_delay(0.3, 1.0)

        self.random_delay(1, 3)

        # 按 Enter 提交（偶尔会有用户用鼠标点击搜索按钮，但 Enter 更常见）
        self.page.keyboard.press("Enter")

        # 等待结果页加载
        self.page.wait_for_load_state("domcontentloaded", timeout=30000)
        self.random_delay(3, 6)

        # 处理 Cookie 弹窗
        self._handle_cookie_consent()
        return True

    def _go_to_next_page(self) -> bool:
        """点击下一页按钮"""
        try:
            next_selectors = [
                "a:has-text('Next')",
                "a:has-text('下一页')",
                "a[aria-label='Next page']",
                "a#pnnext",
                "a:has(> span:has-text('Next'))",
            ]
            for sel in next_selectors:
                el = self.page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=3000):
                    el.click(timeout=10000)
                    self.page.wait_for_load_state("domcontentloaded", timeout=30000)
                    self.random_delay(3, 6)
                    return True
            return False
        except Exception:
            return False

    def _handle_cookie_consent(self):
        """处理 Google Cookie 同意弹窗"""
        try:
            buttons = [
                'button:has-text("Reject all")',
                'button:has-text("I decline")',
                'button:has-text("Accept all")',
                'button:has-text("拒绝全部")',
                'button:has-text("接受全部")',
                '[id*="reject"]',
                '[id*="accept"]',
                'form[action*="consent"] button',
                'div[role="dialog"] button',
            ]
            for btn in buttons:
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

    def _check_security_challenge(self) -> bool:
        """检测是否触发了 Google 安全验证（验证码/人机检测）"""
        # 保护：浏览器窗口可能被用户关闭
        try:
            url = self.page.url.lower()
        except Exception:
            return True  # 页面不可访问，保守认为仍在验证中

        # 明确的安全验证 URL 特征
        challenge_url_patterns = [
            "sorry/index",
            "google.com/sorry",
            "accounts.google.com/interstitials",
            "google.com/unsupported",
        ]
        if any(p in url for p in challenge_url_patterns):
            return True

        # ── 快速出口：URL 是正常的 Google 搜索/首页 → 大概率已通过验证 ──
        # 用更宽泛的匹配覆盖 Google 搜索的各种 URL 变体
        is_normal_google = (
            "/search?" in url           # /search?q=, /search?tbm=, 等
            or "/webhp?" in url         # Google 备选搜索入口
            or url.rstrip("/") in ("https://www.google.com", "https://google.com")
        )
        if is_normal_google:
            # 页面可能是正常搜索页，但仍需检查是否有异常流量叠层
            try:
                body_text = self.page.locator("body").inner_text(timeout=3000).lower()
                strong_signals = [
                    "unusual traffic",
                    "our systems have detected",
                    "unusual activity",
                    "automated requests",
                    "异常流量",
                ]
                if any(kw in body_text for kw in strong_signals):
                    return True
            except Exception:
                pass
            return False

        # ── 如果 URL 不在已知挑战 URL 中，且在 google.com 上 → 宽松处理 ──
        if "google.com" in url and not any(p in url for p in challenge_url_patterns):
            # 不在此处立即返回 False，而是只检查可见的验证 UI 元素
            # 避免在过渡页（验证完成后的跳转中）误判
            try:
                visible_challenge = self.page.locator(
                    ".recaptcha-checkbox-border, .g-recaptcha, "
                    "iframe[src*='recaptcha'][width]:not([width='0']), "
                    "#captcha-form, [data-captcha]"
                ).count()
                if visible_challenge > 0:
                    return True
            except Exception:
                pass

            # 检查标题是否为已知挑战页标题
            try:
                title = self.page.title().lower()
                challenge_titles = ["sorry", "verify you're human", "captcha", "before you continue"]
                if any(kw in title for kw in challenge_titles):
                    return True
            except Exception:
                pass

            # URL 是 google.com 但没有可见验证元素 → 视为安全
            return False

        # ── 非 google.com 页面 → 检查可见 reCAPTCHA 元素 ──
        # （排除 #recaptcha-anchor —— 永驻徽章，验证通过后仍存在）
        try:
            visible = self.page.locator(
                ".recaptcha-checkbox-border, .g-recaptcha, "
                "iframe[src*='recaptcha'][width]:not([width='0'])"
            ).count()
            if visible > 0:
                return True
        except Exception:
            pass

        # 页面文本和标题检测（仅在非 google.com 页面使用宽泛关键词）
        try:
            body_text = self.page.locator("body").inner_text(timeout=5000).lower()
            title = self.page.title().lower()

            challenge_keywords = [
                "unusual traffic",
                "captcha",
                "i'm not a robot",
                "verify you're a human",
                "our systems have detected",
                "unusual activity",
                "before you continue",
                "prove you're not a robot",
                "type the text",
                "select all images",
                "press and hold",
                "我不是机器人",
                "异常流量",
                "人机验证",
                "automated requests",
            ]
            if any(kw in body_text for kw in challenge_keywords):
                return True

            title_keywords = ["verify", "captcha", "robot", "unusual", "before you continue", "sorry"]
            if any(kw in title for kw in title_keywords):
                return True
        except Exception:
            pass

        return False

    def _handle_challenge(
        self,
        query: str,
        log: Optional[Callable[[str], None]],
        stop_check: Callable[[], bool],
        context_desc: str = "",
    ):
        """
        统一处理验证流程：无头模式下切换到有界面模式，等待用户手动完成验证"""

        def _log(msg: str):
            if log:
                log(msg)

        _log("")
        _log("╔═══════════════════════════════════════════════╗")
        _log("║     检测到 Google 安全验证（人机验证）          ║")
        _log("║                                               ║")
        _log("║   即将弹出浏览器窗口，请手动完成验证              ║")
        _log("║   验证通过后，软件将自动继续采集...             ║")
        _log("╚═══════════════════════════════════════════════╝")
        _log("")

        # 先截图保存调试信息
        self._save_debug_screenshot("challenge_detected")

        # 如果当前是无头模式，切换到有界面模式
        if self.headless:
            _log(f"[验证] {context_desc} 触发验证，正在弹出浏览器窗口...")
            current_url = self.page.url
            self.relaunch_headful(goto_url=current_url)
            _log("[验证] 浏览器已弹出，请在窗口中完成验证")
        else:
            _log(f"[验证] {context_desc} 触发验证，浏览器窗口已弹出，请手动完成验证")

        # 等待用户手动完成验证
        if not self._wait_for_manual_challenge_resolution(log, stop_check):
            raise Exception("验证超时或被用户取消")

        _log("")
        _log("[恢复] 验证已通过，正在切回无头模式...")

        # 记录当前页面 URL（无头重启后需恢复）
        need_research = "/search?" not in self.page.url.lower()
        current_url = self.page.url

        # 关闭有界面窗口，切回无头模式
        self.relaunch_headless(goto_url=current_url)
        _log("")

        # 验证后页面可能被重置到首页，需要重新搜索
        if need_research:
            _log("[恢复] 页面已重置，重新执行搜索...")
            search_ok = self._perform_search(query, log)
            if not search_ok or self._check_security_challenge():
                raise Exception("重新搜索后仍触发验证")
        else:
            _log("[恢复] 已回到搜索结果页，继续采集...")

        _log("")

    def _wait_for_manual_challenge_resolution(
        self,
        log: Optional[Callable[[str], None]],
        stop_check: Callable[[], bool],
        timeout_sec: int = 300,
    ) -> bool:
        """等待用户手动完成验证，验证通过后返回 True"""

        def _log(msg: str):
            if log:
                log(msg)

        _log(f"[等待] 最多等待 {timeout_sec} 秒，请在浏览器窗口中手动完成验证...")
        start = time.time()
        last_notify = 0

        while time.time() - start < timeout_sec:
            if stop_check():
                _log("[等待] 用户取消任务")
                return False

            time.sleep(3)

            # ── 先做页面存活检测（比 is_closed() 更可靠） ──
            page_dead = False
            try:
                # 简单 JS 求值，页面/浏览器关闭后立即抛异常
                self.page.evaluate("1")
            except Exception:
                page_dead = True

            if page_dead:
                try:
                    if self.page.is_closed():
                        _log("[等待] 浏览器窗口已被关闭，验证已中断")
                    else:
                        _log("[等待] 页面无响应（可能已被关闭），验证已中断")
                except Exception:
                    _log("[等待] 浏览器状态异常，验证已中断")
                return False

            # 检测验证是否已消失
            try:
                still_challenged = self._check_security_challenge()
            except Exception as e:
                _log(f"[等待] 检测异常（可能已关闭窗口）: {e}")
                return False

            if still_challenged:
                # 二次确认：is_closed() 兜底
                try:
                    if self.page.is_closed():
                        _log("[等待] 浏览器窗口已被关闭，验证已中断")
                        return False
                except Exception:
                    _log("[等待] 浏览器窗口异常，验证已中断")
                    return False

            if not still_challenged:
                # 额外确认页面已恢复正常
                try:
                    url = self.page.url.lower()
                    # URL 是搜索结果页或正常 Google 页面
                    if "/search?" in url or url.rstrip("/") in [
                        "https://www.google.com", "https://google.com"
                    ]:
                        self.random_delay(2, 3)
                        return True
                    # 或者页面上有搜索结果元素
                    if self.page.locator("div.g, div[data-result-index], h3").count() > 0:
                        self.random_delay(2, 3)
                        return True
                except Exception:
                    pass
                # 即使没有完全确认，只要没有验证元素也算通过
                self.random_delay(2, 3)
                return True

            elapsed = int(time.time() - start)
            if elapsed - last_notify >= 15:
                remaining = timeout_sec - elapsed
                _log(f"[等待] 仍在等待验证完成... 剩余 {remaining} 秒")
                last_notify = elapsed

        _log("[超时] 验证等待超时")
        return False

    def _parse_results(self) -> List[Dict]:
        """解析当前页面的 Google 搜索结果"""
        results = []

        # 检测是否触发安全验证
        if self._check_security_challenge():
            raise Exception("触发了 Google 安全验证（验证码/人机检测）")

        # 尝试多种 selector，兼容不同版本的 Google 页面
        selectors = [
            "div.g",
            "div[data-result-index]",
            "div[data-header-feature] + div",
            "div#search div[data-sokoban-container]",
            "div#search div[data-ved]",
            "div.MjjYud",
            "div.g.Ww4FFb",
        ]

        cards = []
        for sel in selectors:
            try:
                cards = self.page.locator(sel).all()
                if cards:
                    break
            except Exception:
                continue

        if not cards:
            try:
                cards = self.page.locator("div#search div:has(h3)").all()
            except Exception:
                pass

        for card in cards:
            try:
                title = ""
                for title_sel in ["h3", "a h3", "[role='heading']", "h3.LC20lb"]:
                    try:
                        el = card.locator(title_sel).first
                        if el.count() > 0:
                            txt = el.inner_text(timeout=3000).strip()
                            if txt:
                                title = txt
                                break
                    except Exception:
                        continue

                link = ""
                for link_sel in ["a[href]", "a"]:
                    try:
                        a_els = card.locator(link_sel).all()
                        for a_el in a_els:
                            href = a_el.get_attribute("href") or ""
                            if href.startswith("http") and not href.startswith("https://www.google.") and not href.startswith("https://support.google."):
                                link = href
                                break
                        if link:
                            break
                    except Exception:
                        continue

                snippet = ""
                for snippet_sel in [".VwiC3b", ".s3v94d", "span", ".s", ".st", ".aCOpRe", ".ISZcjZ"]:
                    try:
                        el = card.locator(snippet_sel).first
                        if el.count() > 0:
                            text = el.inner_text(timeout=3000).strip()
                            if len(text) > 5:
                                snippet = text
                                break
                    except Exception:
                        continue

                if not snippet and title and link:
                    try:
                        parent = card.locator("xpath=..").first
                        if parent.count() > 0:
                            for s in [".VwiC3b", ".aCOpRe", ".ISZcjZ", "span"]:
                                try:
                                    pel = parent.locator(s).first
                                    if pel.count() > 0:
                                        pt = pel.inner_text(timeout=3000).strip()
                                        if len(pt) > 5 and pt != title:
                                            snippet = pt
                                            break
                                except Exception:
                                    continue
                    except Exception:
                        pass

                if title and link:
                    email = self._extract_email(snippet)
                    phone = self._extract_phone(snippet)
                    contact = email or phone or link

                    results.append({
                        "name": title,
                        "source_url": link,
                        "contact": contact,
                        "snippet": snippet,
                        "country": "",
                    })
            except Exception:
                continue

        return results

    @staticmethod
    def _extract_email(text: str) -> str:
        if not text:
            return ""
        pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        match = re.search(pattern, text)
        return match.group(0) if match else ""

    @staticmethod
    def _extract_phone(text: str) -> str:
        """提取电话号码（带假阳性过滤：排除年份、IP片段、短数字）"""
        if not text:
            return ""
        # 匹配候选：允许 +, 数字, 空格, -, (, ), .
        pattern = r'\+?[\d][\d\s\-\(\)\.]{6,25}'
        for match in re.finditer(pattern, text):
            candidate = match.group(0).strip().rstrip('.')
            digits_only = re.sub(r'\D', '', candidate)
            # 至少7位数字才是有效电话
            if len(digits_only) < 7:
                continue
            # 过滤年份范围: 2004-2026, 2019–2023
            if re.match(r'^(?:19|20)\d{2}\s*[\-–]\s*(?:19|20)\d{2}$', candidate):
                continue
            # 过滤IP地址片段: 34.3.167.xxx
            if re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}', candidate) and candidate.count('.') >= 2:
                continue
            # 过滤纯数字年份: 只匹配 19xx/20xx 且无其他字符
            if re.match(r'^(?:19|20)\d{2}$', candidate):
                continue
            return candidate
        return ""

    def _extract_from_page(self, url: str) -> Dict:
        """在新标签页中打开目标 URL 提取联系方式，不影响搜索页"""
        contacts = {"email": "", "phone": ""}
        page = None
        try:
            page = self.context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=15000)
            self.random_delay(1, 2)
            body = page.inner_text("body", timeout=10000)
            contacts["email"] = self._extract_email(body)
            contacts["phone"] = self._extract_phone(body)
        except Exception:
            pass
        finally:
            if page:
                try:
                    page.close()
                except Exception:
                    pass
        return contacts

    def _save_debug_screenshot(self, name: str):
        """保存调试截图，方便用户查看触发了什么验证"""
        try:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"{name}_{timestamp}.png"
            filepath = self._debug_dir / filename
            self.page.screenshot(path=str(filepath), full_page=True)
            print(f"[调试] 截图已保存: {filepath}")
        except Exception as e:
            print(f"[调试] 截图保存失败: {e}")
