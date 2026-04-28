"""
Instagram 采集引擎 — 通过 hashtag 搜索 + 个人主页提取联系方式
"""
import re
import random
import time
from pathlib import Path
from typing import List, Dict, Callable, Optional
from core.scraper import ScraperBase
from core.database import LeadManager


# 汽车出口相关 hashtag
DEFAULT_HASHTAGS = [
    "cardealer",
    "carexport",
    "autodealer",
    "carforsale",
    "usedcars",
    "carimport",
    "autotrader",
    "luxurycars",
    "carauction",
    "carsales",
    "cardealership",
    "autowholesale",
]


class InstagramScraper(ScraperBase):
    """Instagram 采集器（hashtag 搜索 + 个人主页提取）"""

    def __init__(self, headless: bool = False):
        # Instagram 反爬极严，默认有界面模式
        super().__init__(headless=headless)
        self._debug_dir = Path(__file__).parent.parent / "data" / "debug_screenshots"
        self._debug_dir.mkdir(parents=True, exist_ok=True)
        self._logged_in = False
        self._login_url = "https://www.instagram.com/"

    # ── 公开入口 ──────────────────────────────────────────

    def search(
        self,
        keyword: str = "",
        hashtags: Optional[List[str]] = None,
        target_count: int = 20,
        log_callback: Optional[Callable[[str], None]] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> List[Dict]:
        """执行 Instagram 采集。keyword 或 hashtags 至少提供一个"""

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
        tags = hashtags or []
        if keyword and keyword not in tags:
            tags.append(keyword)
        if not tags:
            tags = DEFAULT_HASHTAGS[:5]

        log(f"[启动] Instagram 采集 | hashtag: {tags[:3]}... | 目标: {target_count}")
        self.start()

        try:
            # 1. 确保登录
            if not self._ensure_login(log, should_stop):
                log("[停止] 登录失败或取消")
                return results

            # 2. 遍历 hashtag
            visited_usernames = set()
            for tag in tags:
                if should_stop():
                    break
                if len(results) >= target_count:
                    break

                log(f"\n[Hashtag] #{tag}")
                try:
                    self._search_hashtag(tag, log)
                except Exception as e:
                    log(f"[跳过] 访问 #{tag} 失败: {e}")
                    continue

                # 3. 滚动加载帖子
                profiles = self._scroll_and_collect_profiles(
                    tag, log, should_stop, max_scrolls=10
                )

                # 4. 访问个人主页提取联系方式
                for username in profiles:
                    if should_stop():
                        break
                    if len(results) >= target_count:
                        break
                    if username in visited_usernames:
                        continue
                    visited_usernames.add(username)

                    log(f"  [主页] @{username}")
                    info = self._visit_profile(username, log)
                    if not info:
                        continue

                    # 提取联系方式
                    contact = info.get("email") or info.get("phone") or info.get("website", "")
                    if not contact:
                        contact = f"https://www.instagram.com/{username}/"
                        log(f"    - 未找到联系方式")
                    elif info.get("email"):
                        log(f"    ✓ 邮箱: {info['email'][:50]}")
                    elif info.get("phone"):
                        log(f"    ✓ 电话: {info['phone'][:30]}")
                    elif info.get("website"):
                        log(f"    ✓ 网站: {info['website'][:50]}")

                    # 存入数据库
                    lead_id = LeadManager.add(
                        name=info.get("full_name", username),
                        platform="Instagram",
                        source_url=f"https://www.instagram.com/{username}/",
                        contact=contact,
                        country="",
                        keyword=tag,
                        note=info.get("bio", "")[:200],
                    )

                    if lead_id:
                        results.append({
                            "username": username,
                            "name": info.get("full_name", username),
                            "source_url": f"https://www.instagram.com/{username}/",
                            "contact": contact,
                            "bio": info.get("bio", ""),
                            "website": info.get("website", ""),
                            "followers": info.get("followers", ""),
                        })
                        progress(len(results), target_count)
                        log(f"  ✓ {len(results)}. {info.get('full_name', username)[:40]}")

                    # 个人主页间长延迟
                    self.random_delay(5, 12)

                # hashtag 间长延迟
                self.random_delay(8, 15)

        except Exception as e:
            log(f"[异常] {e}")
        finally:
            self.close()

        log(f"\n[完成] 共采集 {len(results)} 条记录")
        return results

    # ── 登录 ──────────────────────────────────────────────

    def _ensure_login(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
    ) -> bool:
        """检测登录状态，未登录则弹出窗口让用户手动登录"""
        if self._logged_in:
            return True

        log("[登录] 检查登录状态...")
        try:
            self.page.goto(self._login_url, wait_until="domcontentloaded", timeout=30000)
            self.random_delay(3, 5)
        except Exception as e:
            log(f"[登录] 访问 Instagram 失败: {e}")
            return False

        # 检测是否已登录：主页应包含 "Log in" 按钮或已显示 feed
        if self._is_logged_in():
            log("[登录] 已登录（复用持久化 Cookie）")
            self._logged_in = True
            return True

        # 未登录 → 弹出窗口让用户手动登录
        log("")
        log("╔═══════════════════════════════════════════════╗")
        log("║     检测到 Instagram 未登录                     ║")
        log("║                                               ║")
        log("║   请在浏览器窗口中手动登录你的 Instagram 账号      ║")
        log("║   登录成功后，Cookie 会自动保存，下次无需重复登录  ║")
        log("║   软件将在检测到登录成功后自动继续...             ║")
        log("╚═══════════════════════════════════════════════╝")
        log("")

        # 如果当前是无头模式，弹窗
        if self.headless:
            log("[登录] 正在弹出浏览器窗口...")
            self.relaunch_headful(goto_url=self._login_url)
            log("[登录] 请在窗口完成登录")

        # 等待登录完成
        return self._wait_for_login(log, stop_check)

    def _is_logged_in(self) -> bool:
        """检测当前是否已登录 Instagram"""
        try:
            # 已登录的特征：没有 "Log in" 按钮，或者有导航栏图标
            page_text = self.page.locator("body").inner_text(timeout=5000).lower()
            # 未登录会有这些
            if "log in" in page_text[:500] or "sign up" in page_text[:500]:
                # 但要排除已登录页面中的 "Log in"（如 Settings 页面）
                if "search" not in page_text[:500] and "home" not in page_text[:500]:
                    return False
            # 已登录特征：有搜索框、通知图标、创建按钮等
            indicators = [
                "[aria-label='Search']",
                "[aria-label='Notifications']",
                "[aria-label='New post']",
                "[aria-label='Home']",
                "svg[aria-label]",
            ]
            for sel in indicators:
                if self.page.locator(sel).count() > 0:
                    return True
            # URL 包含 /accounts/ 说明可能在登录页
            if "/accounts/" in self.page.url:
                return False
            # 如果有 feed 内容则视为已登录
            if self.page.locator("article").count() > 0:
                return True
            return "log in" not in page_text[:300]
        except Exception:
            return False

    def _wait_for_login(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
        timeout_sec: int = 300,
    ) -> bool:
        """等待用户手动完成登录"""
        log(f"[等待] 最多等待 {timeout_sec} 秒完成登录...")
        start = time.time()
        last_notify = 0

        while time.time() - start < timeout_sec:
            if stop_check():
                log("[等待] 用户取消任务")
                return False

            time.sleep(3)

            try:
                if self._is_logged_in():
                    log("[登录] ✓ 登录成功！Cookie 已保存，下次自动登录")
                    self._logged_in = True
                    self.random_delay(2, 4)
                    return True
            except Exception as e:
                log(f"[等待] 浏览器状态异常（可能已关闭）: {e}")
                return False

            elapsed = int(time.time() - start)
            if elapsed - last_notify >= 20:
                remaining = timeout_sec - elapsed
                log(f"[等待] 仍在等待登录... 剩余 {remaining} 秒")
                last_notify = elapsed

        log("[超时] 登录等待超时")
        return False

    # ── Hashtag 搜索 ──────────────────────────────────────

    def _search_hashtag(self, tag: str, log: Callable[[str], None]):
        """导航到 hashtag 页面"""
        clean_tag = tag.strip().lstrip("#")
        url = f"https://www.instagram.com/explore/tags/{clean_tag}/"
        try:
            self.page.goto(url, wait_until="domcontentloaded", timeout=30000)
            self.random_delay(4, 8)
            # 处理可能的弹窗
            self._dismiss_popups()
        except Exception as e:
            log(f"[错误] 访问 #{clean_tag} 失败: {e}")
            raise

    def _scroll_and_collect_profiles(
        self,
        tag: str,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
        max_scrolls: int = 10,
    ) -> List[str]:
        """滚动 hashtag 页面，收集帖子作者用户名"""
        usernames = []
        scroll_count = 0

        while scroll_count < max_scrolls:
            if stop_check():
                break

            # 解析当前可见帖子的作者
            new_users = self._parse_post_authors()
            for u in new_users:
                if u not in usernames:
                    usernames.append(u)

            if scroll_count == 0:
                log(f"  首屏发现 {len(new_users)} 个用户")
            scroll_count += 1

            # 滚动
            self.page.evaluate("window.scrollBy(0, window.innerHeight * 0.8)")
            self.random_delay(2, 5)

            # 检测是否触底或被限制
            if self._is_instagram_rate_limited():
                log("  [警告] 可能触发了 Instagram 速率限制")
                break

            if scroll_count % 3 == 0:
                log(f"  已滚动 {scroll_count}/{max_scrolls}，累计 {len(usernames)} 个用户")

        log(f"  共收集 {len(usernames)} 个用户名")
        return usernames

    def _parse_post_authors(self) -> List[str]:
        """从当前页面提取帖子作者用户名"""
        authors = []
        try:
            # Instagram 帖子通常包含指向作者的链接
            links = self.page.locator("a[href^='/'][href*='/']").all()
            seen = set()
            for link in links:
                try:
                    href = link.get_attribute("href") or ""
                    href = href.split("?")[0]
                    # 匹配 /username/ 格式，排除已知路径
                    skip_prefixes = [
                        "/explore/", "/accounts/", "/p/", "/reel/",
                        "/stories/", "/about/", "/legal/",
                    ]
                    if any(href.startswith(p) for p in skip_prefixes):
                        continue
                    # 提取纯用户名
                    parts = [p for p in href.strip("/").split("/") if p]
                    if len(parts) == 1 and parts[0] not in seen:
                        username = parts[0]
                        # 过滤明显不是用户名的
                        if len(username) >= 2 and not username.startswith("#"):
                            seen.add(username)
                            authors.append(username)
                except Exception:
                    continue
        except Exception:
            pass
        return authors

    # ── 个人主页 ──────────────────────────────────────────

    def _visit_profile(self, username: str, log: Callable[[str], None]) -> Optional[Dict]:
        """访问个人主页，提取联系方式"""
        url = f"https://www.instagram.com/{username}/"
        page = None
        try:
            # 新标签页访问，不影响当前页面
            page = self.context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=20000)
            self.random_delay(2, 4)
            self._dismiss_popups_on_page(page)

            # 提取信息
            info = {
                "username": username,
                "full_name": self._extract_full_name(page),
                "bio": self._extract_bio(page),
                "website": self._extract_website(page),
                "followers": self._extract_followers(page),
            }

            # 从 bio 和页面文本提取联系方式
            bio_text = info["bio"]
            page_text = ""
            try:
                page_text = page.inner_text("body", timeout=8000)
            except Exception:
                pass

            combined = f"{bio_text}\n{page_text}"
            info["email"] = self._extract_email(combined)
            info["phone"] = self._extract_phone(combined)

            # 如果 bio 中有邮箱且未被提取，尝试专门匹配
            if not info["email"]:
                info["email"] = self._extract_email_from_bio(bio_text)

            return info

        except Exception as e:
            log(f"    [错误] {e}")
            return None
        finally:
            if page:
                try:
                    page.close()
                except Exception:
                    pass

    def _extract_full_name(self, page) -> str:
        try:
            # Instagram 个人主页的显示名称通常在 header 中
            selectors = ["header h1", "header h2", "[data-testid='UserName']", "h1", "h2"]
            for sel in selectors:
                el = page.locator(sel).first
                if el.count() > 0:
                    name = el.inner_text(timeout=3000).strip()
                    if name and len(name) < 100:
                        return name
        except Exception:
            pass
        return ""

    def _extract_bio(self, page) -> str:
        try:
            # 个人简介
            selectors = [
                "header section div[dir='auto']",
                "header div[dir='auto']",
                "[data-testid='UserBio']",
                "header span[dir='auto']",
            ]
            for sel in selectors:
                el = page.locator(sel).first
                if el.count() > 0:
                    text = el.inner_text(timeout=3000).strip()
                    if text and len(text) > 1:
                        return text
        except Exception:
            pass
        return ""

    def _extract_website(self, page) -> str:
        try:
            # 个人主页的网站链接
            links = page.locator("header a[href^='http']").all()
            for link in links:
                href = link.get_attribute("href") or ""
                if href and "instagram.com" not in href and "facebook.com" not in href:
                    return href
            # 备用：从 bio 文本中提取 URL
            bio = self._extract_bio(page)
            url_match = re.search(r'https?://[^\s\n]+', bio)
            if url_match:
                return url_match.group(0).rstrip('.')
        except Exception:
            pass
        return ""

    def _extract_followers(self, page) -> str:
        try:
            # 粉丝数通常在 meta 或 header 的链接中
            links = page.locator("header a[href*='followers']").all()
            for link in links:
                text = link.inner_text(timeout=3000).strip()
                if text:
                    return text
            # 备用：从 title 属性
            meta = page.locator("meta[name='description']")
            if meta.count() > 0:
                content = meta.get_attribute("content") or ""
                match = re.search(r'([\d,]+)\s*[Ff]ollowers', content)
                if match:
                    return match.group(1)
        except Exception:
            pass
        return ""

    def _extract_email_from_bio(self, bio: str) -> str:
        """更激进地从 bio 中提取邮箱（处理 emoji 和换行干扰）"""
        if not bio:
            return ""
        # 清理：去掉换行、多余空格，但要保留 @ 符号
        cleaned = bio.replace("\n", " ").replace("\r", " ")
        return self._extract_email(cleaned)

    # ── 弹窗处理 ──────────────────────────────────────────

    def _dismiss_popups(self):
        """关闭 Instagram 常见弹窗（Cookie、通知等）"""
        self._dismiss_popups_on_page(self.page)

    def _dismiss_popups_on_page(self, page):
        """在指定页面关闭弹窗"""
        dismiss_selectors = [
            "button:has-text('Not Now')",
            "button:has-text('Allow')",
            "button:has-text('Allow All Cookies')",
            "button:has-text('Decline optional cookies')",
            "[aria-label='Dismiss']",
            "div[role='dialog'] button:first-child",
            "button:has-text('Save Info')",
            "button:has-text('Turn On')",
        ]
        for sel in dismiss_selectors:
            try:
                locator = page.locator(sel)
                if locator.count() > 0:
                    locator.first.click(timeout=3000)
                    time.sleep(0.5)
            except Exception:
                continue

    def _is_instagram_rate_limited(self) -> bool:
        """检测是否被限流"""
        try:
            body = self.page.locator("body").inner_text(timeout=3000).lower()
            rate_limit_keywords = [
                "try again later",
                "please wait a few minutes",
                "we limit how often",
                "too many requests",
                "feedback_required",
                "challenge_required",
            ]
            return any(kw in body for kw in rate_limit_keywords)
        except Exception:
            return False

    # ── 联系方式提取（复用静态方法）───────────────────────

    @staticmethod
    def _extract_email(text: str) -> str:
        if not text:
            return ""
        pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        match = re.search(pattern, text)
        return match.group(0) if match else ""

    @staticmethod
    def _extract_phone(text: str) -> str:
        if not text:
            return ""
        pattern = r'\+?[\d][\d\s\-\(\)\.]{6,25}'
        for match in re.finditer(pattern, text):
            candidate = match.group(0).strip().rstrip('.')
            digits_only = re.sub(r'\D', '', candidate)
            if len(digits_only) < 7:
                continue
            if re.match(r'^(?:19|20)\d{2}\s*[\-–]\s*(?:19|20)\d{2}$', candidate):
                continue
            if re.match(r'^\d{1,3}\.\d{1,3}\.\d{1,3}', candidate) and candidate.count('.') >= 2:
                continue
            if re.match(r'^(?:19|20)\d{2}$', candidate):
                continue
            return candidate
        return ""
