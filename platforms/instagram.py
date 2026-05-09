"""
Instagram 采集引擎 — 通过 hashtag 搜索 + 个人主页提取联系方式
"""
import re
import random
import time
import yaml
from pathlib import Path
from datetime import date
from typing import List, Dict, Callable, Optional
from core.scraper import ScraperBase
from core.database import LeadManager, get_connection

# Instagram 配置文件
INSTAGRAM_CONFIG = {
    "daily_limit": 20,
    "cooldown_interval": 3,
    "cooldown_seconds": 60,
    "warmup_seconds": 90,
}


def _load_instagram_config():
    """从 settings.yaml 加载 Instagram 安全配置"""
    config_path = Path(__file__).parent.parent / "config" / "settings.yaml"
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        ig_cfg = cfg.get("instagram", {})
        INSTAGRAM_CONFIG["daily_limit"] = ig_cfg.get("daily_limit", 20)
        INSTAGRAM_CONFIG["cooldown_interval"] = ig_cfg.get("cooldown_interval", 3)
        INSTAGRAM_CONFIG["cooldown_seconds"] = ig_cfg.get("cooldown_seconds", 60)
        INSTAGRAM_CONFIG["warmup_seconds"] = ig_cfg.get("warmup_seconds", 90)
    except Exception:
        pass  # 配置文件不存在或格式错误，使用默认值


_load_instagram_config()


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


class LoginRequiredError(Exception):
    """登录态失效，需要重新登录"""
    pass


class InstagramScraper(ScraperBase):
    """Instagram 采集器（hashtag 搜索 + 个人主页提取）"""

    def __init__(self, headless: bool = False):
        # Instagram 反爬极严，默认有界面模式
        super().__init__(headless=headless)
        self._debug_dir = Path(__file__).parent.parent / "data" / "debug_screenshots"
        self._debug_dir.mkdir(parents=True, exist_ok=True)
        self._logged_in = False
        self._login_url = "https://www.instagram.com/"
        # Instagram 专用登录态存储（独立于 Google 的浏览器 Profile）
        self._state_file = Path(__file__).parent.parent / "data" / "instagram_state.json"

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
            # 0. 检查每日上限
            if not self._check_daily_limit(log):
                return results

            # 1. 确保登录
            if not self._ensure_login(log, should_stop):
                log("[停止] 登录失败或取消")
                return results

            # 2. 遍历 hashtag（CDP 模式无需预热，真实浏览器指纹已是最佳防御）
            visited_usernames = set()
            profile_count_since_cooldown = 0

            for tag in tags:
                if should_stop():
                    break
                if len(results) >= target_count:
                    break

                # 每次进入新 hashtag 前检测账号状态
                # 先检查可解的人机验证
                if self._check_security_challenge():
                    self._handle_challenge(log, should_stop, f"#{tag}")
                    try:
                        self._search_hashtag(tag, log, should_stop)
                    except LoginRequiredError:
                        if self._handle_login_required(log, should_stop):
                            continue  # 重试当前 hashtag
                        break  # 登录失败，停止
                    except Exception:
                        continue

                # 再检查致命封号
                restriction = self._check_account_restriction()
                if restriction:
                    log("")
                    log("╔═══════════════════════════════════════════════╗")
                    log(f"║     ⚠ 账号异常: {restriction}")
                    log("║     采集已自动暂停，请检查浏览器窗口           ║")
                    log("╚═══════════════════════════════════════════════╝")
                    log("")
                    break

                log(f"\n[Hashtag] #{tag}")
                try:
                    self._search_hashtag(tag, log, should_stop)
                except LoginRequiredError:
                    log(f"[登录] #{tag} 需要登录，正在重新登录...")
                    if self._handle_login_required(log, should_stop):
                        # 重试同一个 hashtag
                        try:
                            self._search_hashtag(tag, log, should_stop)
                        except Exception as e:
                            log(f"[跳过] 访问 #{tag} 失败: {e}")
                            continue
                    else:
                        log("[停止] 登录失败或取消")
                        break
                except Exception as e:
                    log(f"[跳过] 访问 #{tag} 失败: {e}")
                    continue

                # 4. 滚动加载帖子
                profiles = self._scroll_and_collect_profiles(
                    tag, log, should_stop, max_scrolls=10
                )

                # 5. 访问个人主页提取联系方式
                for username in profiles:
                    if should_stop():
                        break
                    if len(results) >= target_count:
                        break
                    if username in visited_usernames:
                        continue

                    # 每日上限实时检查
                    if not self._check_daily_limit(log):
                        return results

                    # 先检查可解的人机验证
                    if self._check_security_challenge():
                        self._handle_challenge(log, should_stop, f"@{username}")
                        # 验证后继续下一个用户（当前 hashtag 页可能丢失，重新导航）
                        try:
                            self._search_hashtag(tag, log, should_stop)
                        except Exception:
                            pass
                        continue

                    # 再检查致命封号
                    restriction = self._check_account_restriction()
                    if restriction:
                        log(f"\n  ⚠ [{restriction}] — 致命错误，采集自动暂停")
                        return results

                    # 会话冷却：每 N 个主页后休息
                    if profile_count_since_cooldown > 0 and profile_count_since_cooldown % INSTAGRAM_CONFIG["cooldown_interval"] == 0:
                        log("")
                        self._natural_browse(log, INSTAGRAM_CONFIG["cooldown_seconds"])
                        log("")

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

                    # 个人主页间长延迟（拟人：8-20 秒随机）
                    self.random_delay(8, 20)
                    profile_count_since_cooldown += 1

                # hashtag 间长延迟（拟人：12-25 秒随机）
                self.random_delay(12, 25)

        except Exception as e:
            log(f"[异常] {e}")
        finally:
            log("[系统] 正在关闭浏览器...")
            self.close()
            log("[系统] 浏览器已关闭")

        log(f"\n[完成] 共采集 {len(results)} 条记录")
        return results

    # ── 登录 ──────────────────────────────────────────────

    def _handle_login_required(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
    ) -> bool:
        """统一处理登录失效"""
        self._logged_in = False
        if not self._is_cdp:
            # 内置模式：删除旧 Cookie 文件
            if self._state_file.exists():
                try:
                    self._state_file.unlink()
                    log("[登录] 已删除过期 Cookie")
                except Exception:
                    pass
        return self._ensure_login(log, stop_check)

    def _ensure_login(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
    ) -> bool:
        """检测登录状态。CDP模式信任浏览器现有登录态，内置模式用Cookie文件"""
        if self._logged_in:
            return True

        # ── CDP 模式：浏览器是用户自己的，信任现有登录态 ──
        if self._is_cdp:
            return self._ensure_login_cdp(log, stop_check)

        # ── 内置模式：用 Cookie 文件恢复登录态 ──
        if self._load_login_state():
            log("[登录] 正在验证保存的登录态...")
            try:
                self.page.goto(self._login_url, wait_until="domcontentloaded", timeout=30000)
                self.random_delay(2, 3)
                self._wait_for_redirect(3)
                self.random_delay(1, 2)
                if self._is_truly_logged_in():
                    log("[登录] ✓ 登录态有效，已自动恢复")
                    self._logged_in = True
                    return True
                else:
                    log("[登录] Cookie 已失效，需要重新登录")
                    if self._state_file.exists():
                        try:
                            self._state_file.unlink()
                        except Exception:
                            pass
            except Exception as e:
                log(f"[登录] 验证登录态失败: {e}")

        return self._login_prompt(log, stop_check)

    def _ensure_login_cdp(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
    ) -> bool:
        """CDP 模式：检测浏览器当前页面是否已登录 Instagram"""
        log("[登录] CDP 模式 — 检查浏览器当前登录状态...")

        try:
            current_url = self.page.url.lower()

            # 如果不在 Instagram，导航过去
            if "instagram.com" not in current_url:
                log("[登录] 当前不在 Instagram，正在打开...")
                self.page.goto(self._login_url, wait_until="domcontentloaded", timeout=30000)
                # 等待 Instagram 完成重定向（未登录时 → /accounts/login/）
                self.random_delay(2, 3)
                self._wait_for_redirect(3)
                self.random_delay(1, 2)

            # 检测是否已登录
            if self._is_truly_logged_in():
                log("[登录] ✓ 检测到已登录的 Instagram 账号")
                self._logged_in = True
                return True

            # 在安全验证页
            if "/challenge/" in self.page.url.lower():
                log("[登录] 检测到安全验证页面，请先在浏览器中完成验证...")
                for _ in range(60):
                    if stop_check():
                        return False
                    time.sleep(3)
                    try:
                        if "/challenge/" not in self.page.url.lower():
                            if self._is_truly_logged_in():
                                log("[登录] ✓ 验证通过，已登录")
                                self._logged_in = True
                                return True
                            break
                    except Exception:
                        pass
                log("[登录] 验证超时或未完成")

            # 未登录 → 等待用户在浏览器中手动登录
            log("")
            log("╔═══════════════════════════════════════════════╗")
            log("║     Instagram 未登录                            ║")
            log("║                                                ║")
            log("║   请在 Chrome 浏览器中手动登录 Instagram          ║")
            log("║   登录成功后会自动继续采集                       ║")
            log("╚═══════════════════════════════════════════════╝")
            log("")
            if not self._wait_for_login_cdp(log, stop_check):
                return False
            log("[登录] ✓ 登录成功！")
            self._logged_in = True
            return True

        except Exception as e:
            err = str(e)
            if "closed" in err.lower():
                log("[登录] 浏览器已关闭")
            else:
                log(f"[登录] 检测失败: {e}")
            return False

    def _login_prompt(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
    ) -> bool:
        """内置模式：弹出登录提示，等待用户手动登录"""
        log("")
        log("╔═══════════════════════════════════════════════╗")
        log("║     检测到 Instagram 未登录                     ║")
        log("║                                               ║")
        log("║   请在浏览器窗口中手动登录你的 Instagram 账号      ║")
        log("║   登录成功后，登录态将自动保存，下次无需重复登录  ║")
        log("║   （请勿关闭浏览器窗口，登录完成前勿操作软件）     ║")
        log("╚═══════════════════════════════════════════════╝")
        log("")

        # 如果当前是无头模式，弹窗
        if self.headless:
            log("[登录] 正在弹出浏览器窗口...")
            self.relaunch_headful(goto_url=self._login_url)
            log("[登录] 请在窗口完成登录")

        # 等待登录完成
        return self._wait_for_login(log, stop_check)

    def _wait_for_redirect(self, max_sec: int = 5) -> None:
        """等待页面 URL 稳定（Instagram 重定向完成）"""
        prev_url = self.page.url
        for _ in range(max_sec):
            time.sleep(1)
            try:
                cur_url = self.page.url
                if cur_url == prev_url:
                    return  # URL 已稳定
                prev_url = cur_url
            except Exception:
                return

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

    def _is_truly_logged_in(self) -> bool:
        """硬验证：软检测 + URL 检查 + 页面内容验证，避免假阳性"""
        if not self._is_logged_in():
            return False
        url = self.page.url.lower()
        # 如果在 /accounts/ 路径上，一定是登录/注册页
        if "/accounts/" in url:
            return False
        # 如果 URL 只是 Instagram 根域名（未登录时重定向尚未完成），
        # 必须验证页面有实际已登录内容（feed）才算数
        url_path = url.replace("https://www.instagram.com", "").replace("https://instagram.com", "")
        if url_path in ("", "/"):
            # 裸根域名，检查是否有 feed 内容
            if self.page.locator("article, div[role='feed']").count() == 0:
                return False
        return True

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
                # 如果当前在安全验证页，不检测登录，等用户完成
                current_url = self.page.url.lower()
                if "/challenge/" in current_url:
                    elapsed = int(time.time() - start)
                    if elapsed - last_notify >= 15:
                        log("[等待] 检测到安全验证，请完成验证后继续...")
                        last_notify = elapsed
                    continue

                if self._is_truly_logged_in():
                    log("[登录] ✓ 登录成功！登录态已保存，下次自动登录")
                    self._logged_in = True
                    self._save_login_state()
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

    def _wait_for_login_cdp(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
        timeout_sec: int = 300,
    ) -> bool:
        """CDP 模式：等待用户在浏览器中手动登录（不保存 state 文件）。
        检测到验证时立刻醒目提示；登录成功后做会话预热。"""
        log(f"[等待] 最多等待 {timeout_sec} 秒完成登录...")
        start = time.time()
        last_notify = 0
        challenge_seen = False  # 第一次看到验证页时立刻弹醒目提示

        while time.time() - start < timeout_sec:
            if stop_check():
                log("[等待] 用户取消任务")
                return False

            time.sleep(3)

            try:
                current_url = self.page.url.lower()

                # ── 安全验证页（图片验证等） ──
                if "/challenge/" in current_url or "checkpoint" in current_url:
                    if not challenge_seen:
                        log("")
                        log("╔═══════════════════════════════════════════════╗")
                        log("║     ⚠ 检测到安全验证                           ║")
                        log("║                                                ║")
                        log("║   请在 Chrome 浏览器中完成图片验证               ║")
                        log("║   （选择正确图片后点击确认，可能需要多轮）        ║")
                        log("╚═══════════════════════════════════════════════╝")
                        log("")
                        challenge_seen = True
                    elapsed = int(time.time() - start)
                    if elapsed - last_notify >= 15:
                        log(f"[等待] 仍在等待完成验证... 剩余 {timeout_sec - elapsed} 秒")
                        last_notify = elapsed
                    continue

                # ── 检测登录成功 ──
                if self._is_truly_logged_in():
                    log("[登录] ✓ 验证通过！正在初始化会话...")
                    if self._session_warmup_cdp(log, stop_check):
                        return True
                    # 预热期间会话失效 → 回到等待循环，让用户重新登录
                    log("[登录] 会话初始化失败，请重新登录...")
                    challenge_seen = False
                    continue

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

    def _session_warmup_cdp(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
        warmup_sec: int = 30,
    ) -> bool:
        """CDP 模式：登录后在 Instagram 首页自然浏览，建立会话信任。
        Instagram 对新登录的会话非常敏感，直接跳到 hashtag 容易触发重新验证。
        返回 True 表示会话稳定可继续，False 表示预热期间会话失效。"""
        try:
            # 确保在 Instagram 首页
            current_url = self.page.url.lower()
            if "instagram.com" not in current_url:
                self.page.goto("https://www.instagram.com/",
                               wait_until="domcontentloaded", timeout=30000)
            self.random_delay(1, 2)

            # 关弹窗（"保存登录信息"、"打开通知"等）
            self._dismiss_popups()

            log(f"[预热] 在首页浏览 {warmup_sec} 秒建立会话信任...")
            t0 = time.time()

            while time.time() - t0 < warmup_sec:
                if stop_check():
                    return False

                try:
                    # 模拟自然滚动（看帖）
                    scroll = random.randint(200, 500)
                    self.page.evaluate(f"window.scrollBy(0, {scroll})")
                except Exception:
                    pass

                time.sleep(random.uniform(1.5, 3.5))

                # 偶尔回滚（像在仔细看某个帖子）
                if random.random() < 0.3:
                    try:
                        self.page.evaluate(
                            f"window.scrollBy(0, -{random.randint(80, 250)})")
                    except Exception:
                        pass

            # 验证会话仍然有效
            self.random_delay(1, 2)
            if not self._is_truly_logged_in():
                log("[预热] ⚠ 会话在预热期间失效（Instagram 可能已登出）")
                return False

            log(f"[预热] ✓ 会话初始化完成")
            return True
        except Exception as e:
            log(f"[预热] 出错（可忽略，不影响采集）: {e}")
            return True  # 小错不挡路

    def _save_login_state(self):
        """保存当前登录态（Cookies + LocalStorage）到文件"""
        try:
            import json
            state = self.context.storage_state()
            state["_saved_at"] = time.time()
            self._state_file.parent.mkdir(parents=True, exist_ok=True)
            self._state_file.write_text(
                json.dumps(state, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            print(f"[存储] 保存登录态失败: {e}")

    def _load_login_state(self) -> bool:
        """从文件恢复登录态，返回是否成功"""
        try:
            import json
            if not self._state_file.exists():
                return False
            state = json.loads(self._state_file.read_text(encoding="utf-8"))
            cookies = state.get("cookies", [])
            if not cookies:
                return False
            self.context.add_cookies(cookies)
            # 恢复 localStorage（如果有 origins 数据）
            origins = state.get("origins", [])
            for origin in origins:
                try:
                    # 需要先导航到对应域名才能设置 localStorage
                    pass  # 在 _ensure_login 中 navigate 后再做
                except Exception:
                    pass
            return True
        except Exception as e:
            print(f"[存储] 恢复登录态失败: {e}")
            return False

    # ── Hashtag 搜索 ──────────────────────────────────────

    def _search_hashtag(self, tag: str, log: Callable[[str], None],
                        stop_check: Callable[[], bool] = None):
        """导航到 hashtag 页面。登录失效抛 LoginRequiredError，验证页等待用户完成"""
        clean_tag = tag.strip().lstrip("#")
        url = f"https://www.instagram.com/explore/tags/{clean_tag}/"

        self.page.goto(url, wait_until="domcontentloaded", timeout=30000)
        self.random_delay(4, 8)
        self._dismiss_popups()

        current_url = self.page.url.lower()

        # 登录页 → 抛 LoginRequiredError，由 search() 主循环统一重登录
        if "/accounts/login/" in current_url:
            raise LoginRequiredError(f"#{clean_tag} 需要登录")

        # 安全验证页 → 等待用户完成，不抛异常
        if "/challenge/" in current_url or "challenge_required" in current_url:
            log(f"[验证] #{clean_tag} 触发安全验证，请在浏览器中完成...")
            for i in range(60):  # 最多等 3 分钟
                if stop_check and stop_check():
                    raise LoginRequiredError("用户取消")
                time.sleep(3)
                try:
                    new_url = self.page.url.lower()
                    if "/challenge/" not in new_url and "challenge_required" not in new_url:
                        log("[验证] ✓ 验证已通过")
                        # 验证通过后检查是否回到了登录页
                        if "/accounts/login/" in new_url:
                            raise LoginRequiredError("验证后仍需登录")
                        return
                except Exception:
                    pass
                if i % 10 == 9:
                    log(f"[验证] 仍在等待... ({ (i+1)*3 }秒)")
            raise LoginRequiredError(f"#{clean_tag} 验证超时")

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
            try:
                new_users = self._parse_post_authors()
            except Exception as e:
                log(f"  [警告] 解析帖子作者失败（页面可能已关闭）: {e}")
                break

            for u in new_users:
                if u not in usernames:
                    usernames.append(u)

            if scroll_count == 0:
                log(f"  首屏发现 {len(new_users)} 个用户")
                # 首屏 0 个用户时额外验证：检查页面是否被重定向
                if len(new_users) == 0:
                    try:
                        current_url = self.page.url.lower()
                        if "/accounts/login/" in current_url:
                            log("  [警告] 页面被重定向到登录页")
                            break
                        if "/challenge/" in current_url:
                            log("  [警告] 页面触发验证挑战")
                            break
                    except Exception:
                        break

            scroll_count += 1

            # 滚动（加保护，防止 page 已关闭导致崩溃）
            # 拟人：滚动幅度有变化，偶尔少滚一点（像在看帖）
            try:
                if random.random() < 0.2:
                    # 20% 概率小幅度滚动（像在仔细看某个帖子）
                    self.page.evaluate("window.scrollBy(0, window.innerHeight * 0.3)")
                else:
                    self.page.evaluate("window.scrollBy(0, window.innerHeight * 0.8)")
            except Exception as e:
                log(f"  [警告] 页面滚动失败（页面可能已关闭）: {e}")
                break

            # 偶尔停顿久一点（假装认真看帖）
            if random.random() < 0.15:
                self.random_delay(4, 10)
            else:
                self.random_delay(2, 5)

            # 偶尔回滚一点（像错过什么又回头看）
            if random.random() < 0.1:
                try:
                    self.page.evaluate("window.scrollBy(0, -window.innerHeight * 0.2)")
                    self.random_delay(1, 3)
                except Exception:
                    pass

            # 检测是否触底或被限制
            try:
                if self._is_instagram_rate_limited():
                    log("  [警告] 可能触发了 Instagram 速率限制")
                    break
            except Exception:
                log("  [警告] 页面状态异常，停止滚动")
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

    # ── 账号安全 ──────────────────────────────────────────

    @staticmethod
    def _get_today_instagram_count() -> int:
        """查询今日已采集的 Instagram 客户数"""
        try:
            conn = get_connection()
            cursor = conn.cursor()
            today_str = date.today().isoformat()
            cursor.execute(
                "SELECT COUNT(*) as cnt FROM leads WHERE platform='Instagram' AND DATE(created_at)=?",
                (today_str,),
            )
            row = cursor.fetchone()
            conn.close()
            return row["cnt"] if row else 0
        except Exception:
            return 0

    def _check_daily_limit(self, log: Callable[[str], None]) -> bool:
        """检查当日采集上限，超限返回 False"""
        limit = INSTAGRAM_CONFIG["daily_limit"]
        if limit <= 0:
            return True  # 0 表示不限制
        today_count = self._get_today_instagram_count()
        if today_count >= limit:
            log("")
            log("╔═══════════════════════════════════════════════╗")
            log("║     ⚠ 当日 Instagram 采集已达上限              ║")
            log(f"║     今日已采集: {today_count} / 上限: {limit}                ║")
            log("║     请明天再试，或修改 config/settings.yaml     ║")
            log("╚═══════════════════════════════════════════════╝")
            log("")
            return False
        return True

    def _check_account_restriction(self) -> Optional[str]:
        """检测账号是否被限制/封禁。返回 None=正常，否则返回限制类型"""
        try:
            url = self.page.url.lower()
            body = self.page.locator("body").inner_text(timeout=5000).lower()
        except Exception:
            return "页面不可访问"

        # 强制登出 → 致命
        if "/accounts/login/" in url and "log in" in body[:300]:
            return "强制登出 — 账号可能被限制"

        # 致命封禁关键词
        fatal_keywords = [
            "your account has been disabled",
            "we suspended your account",
            "your account has been temporarily locked",
        ]
        for kw in fatal_keywords:
            if kw in body:
                return f"账号被封: {kw}"

        return None

    def _check_security_challenge(self) -> bool:
        """检测是否有可解的人机验证（非致命，用户可以手动完成）"""
        try:
            url = self.page.url.lower()
            body = self.page.locator("body").inner_text(timeout=5000).lower()
        except Exception:
            return False

        # 可解验证关键词
        solvable_keywords = [
            "action blocked",
            "we detected automated behavior",
            "try again later",
            "this action was blocked",
            "please confirm your identity",
            "suspicious login attempt",
            "confirm it's you",
            "challenge_required",
            "verify your phone",
            "enter the code",
            "enter confirmation code",
            "we sent a code",
            "check your email",
            "security check",
            "help us confirm",
            "not a robot",
            "captcha",
        ]
        for kw in solvable_keywords:
            if kw in body:
                return True

        # reCAPTCHA 检测（排除 #recaptcha-anchor —— 永驻徽章，验证通过后仍存在会导致假阳性）
        try:
            if self.page.locator("iframe[src*='recaptcha'], iframe[src*='google.com/recaptcha']").count() > 0:
                return True
            if self.page.locator(".recaptcha-checkbox-border, .g-recaptcha").count() > 0:
                return True
        except Exception:
            pass

        # URL 特征
        if "/challenge/" in url or "challenge_required" in url:
            return True

        return False

    def _handle_challenge(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
        context_desc: str = "",
    ):
        """处理可解的人机验证：弹窗 → 等待用户 → 恢复无头"""

        log("")
        log("╔═══════════════════════════════════════════════╗")
        log("║     检测到 Instagram 安全验证（人机验证）       ║")
        log("║                                               ║")
        log("║   即将弹出浏览器窗口，请手动完成验证              ║")
        log("║   验证通过后，软件将自动继续采集...             ║")
        log("╚═══════════════════════════════════════════════╝")
        log("")

        # 截图保存
        self._save_debug_screenshot("instagram_challenge")

        # 如果当前是无头模式，弹窗
        if self.headless:
            log(f"[验证] {context_desc} 触发验证，正在弹出浏览器窗口...")
            current_url = self.page.url
            self.relaunch_headful(goto_url=current_url)
            log("[验证] 浏览器已弹出，请在窗口中完成验证")
        else:
            log(f"[验证] {context_desc} 触发验证，请手动完成验证")

        # 等待用户完成验证
        if not self._wait_for_manual_challenge_resolution(log, stop_check):
            raise Exception("验证超时或被用户取消")

        log("")
        log("[恢复] 验证已通过，正在切回无头模式...")

        current_url = self.page.url
        self.relaunch_headless(goto_url=current_url)
        log("[恢复] 已切回无头模式，继续采集...")
        log("")

    def _wait_for_manual_challenge_resolution(
        self,
        log: Callable[[str], None],
        stop_check: Callable[[], bool],
        timeout_sec: int = 300,
    ) -> bool:
        """等待用户手动完成验证"""

        log(f"[等待] 最多等待 {timeout_sec} 秒，请在浏览器窗口中手动完成验证...")
        start = time.time()
        last_notify = 0

        while time.time() - start < timeout_sec:
            if stop_check():
                log("[等待] 用户取消任务")
                return False

            time.sleep(3)

            try:
                still_challenged = self._check_security_challenge()
            except Exception as e:
                log(f"[等待] 浏览器状态异常（可能已关闭窗口）: {e}")
                return False

            # 无论 _check_security_challenge 返回什么，先检测页面是否被用户关闭
            try:
                if self.page.is_closed():
                    log("[等待] 浏览器窗口已被关闭，验证已中断")
                    return False
            except Exception:
                log("[等待] 浏览器窗口异常，验证已中断")
                return False

            if not still_challenged:
                # 确认页面恢复正常
                try:
                    if self._is_truly_logged_in() or self.page.locator("article, div[role='feed']").count() > 0:
                        self.random_delay(2, 3)
                        return True
                except Exception:
                    pass
                self.random_delay(2, 3)
                return True

            elapsed = int(time.time() - start)
            if elapsed - last_notify >= 15:
                remaining = timeout_sec - elapsed
                log(f"[等待] 仍在等待验证完成... 剩余 {remaining} 秒")
                last_notify = elapsed

        log("[超时] 验证等待超时")
        return False

    def _warm_up_instagram(self, log: Callable[[str], None]):
        """采集前预热：模拟真实用户自然浏览（首页→Explore→Reels）"""
        warmup = INSTAGRAM_CONFIG["warmup_seconds"]
        if warmup <= 0:
            return

        log(f"[安全] 账号预热 {warmup} 秒（模拟真实用户浏览）...")
        try:
            # ── 阶段1：首页自然浏览（约 60%）──
            self.page.goto("https://www.instagram.com/", wait_until="domcontentloaded", timeout=30000)
            self.random_delay(3, 6)
            self._dismiss_popups()

            home_time = int(warmup * 0.6)
            elapsed = 0
            while elapsed < home_time:
                scroll_distance = random.randint(200, 600)
                self.page.evaluate(f"window.scrollBy(0, {scroll_distance})")
                self.random_delay(2, 5)

                # 偶尔停下来"看"内容
                if random.random() < 0.35:
                    self.random_delay(4, 10)

                # 偶尔回到顶部
                if random.random() < 0.12:
                    self.page.evaluate("window.scrollTo(0, 0)")
                    self.random_delay(2, 4)

                elapsed += random.randint(4, 8)
            log(f"  [预热] 首页浏览完成，转到 Explore...")

            # ── 阶段2：Explore 页面（约 25%）──
            self.page.goto("https://www.instagram.com/explore/", wait_until="domcontentloaded", timeout=30000)
            self.random_delay(3, 6)
            self._dismiss_popups()

            explore_time = int(warmup * 0.25)
            elapsed = 0
            while elapsed < explore_time:
                self.page.evaluate("window.scrollBy(0, window.innerHeight * 0.6)")
                self.random_delay(3, 7)

                # 偶尔看某个帖子（但不真的点进去）
                if random.random() < 0.15:
                    self.random_delay(5, 10)

                elapsed += random.randint(5, 10)
            log(f"  [预热] Explore 浏览完成，回到首页...")

            # ── 阶段3：回到首页稍作停留（约 15%）──
            self.page.goto("https://www.instagram.com/", wait_until="domcontentloaded", timeout=30000)
            self.random_delay(4, 8)
            self._dismiss_popups()

            remaining = warmup - (int(warmup * 0.6) + int(warmup * 0.25))
            if remaining > 5:
                self.random_delay(remaining, remaining + 5)

            log("[安全] 预热完成 ✓ — 已建立真实用户画像")
            self.random_delay(2, 4)
        except Exception as e:
            log(f"[安全] 预热失败（可忽略）: {e}")

    def _natural_browse(self, log: Callable[[str], None], seconds: int = 30):
        """自然浏览行为：首页 + Explore 随机切换，降低机械化特征"""
        if seconds <= 0:
            return
        log(f"[安全] 自然浏览 {seconds} 秒（降低检测风险）...")
        try:
            # 随机选择首页或 Explore
            dest = random.choice([
                "https://www.instagram.com/",
                "https://www.instagram.com/explore/",
            ])
            self.page.goto(dest, wait_until="domcontentloaded", timeout=30000)
            self.random_delay(2, 5)
            self._dismiss_popups()

            # 随机浏览
            end_time = time.time() + seconds
            while time.time() < end_time:
                scroll_amount = random.randint(150, 500)
                self.page.evaluate(f"window.scrollBy(0, {scroll_amount})")
                self.random_delay(1.5, 4)

                # 偶尔来回滚动
                if random.random() < 0.15:
                    self.page.evaluate("window.scrollTo(0, 0)")
                    self.random_delay(2, 3)

                # 偶尔停很久（假装认真看帖）
                if random.random() < 0.1:
                    self.random_delay(6, 15)

        except Exception as e:
            log(f"[安全] 自然浏览失败（可忽略）: {e}")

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
