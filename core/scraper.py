import time
import random
import yaml
import os
import socket
from pathlib import Path
from playwright.sync_api import sync_playwright, BrowserContext, Page
from playwright_stealth import Stealth

_stealth = Stealth()

CONFIG_PATH = Path(__file__).parent.parent / "config" / "settings.yaml"
USER_DATA_DIR = Path(__file__).parent.parent / "data" / "browser_profile"


def _parse_proxy_env(env_value: str):
    """从环境变量解析代理地址，例如 http://127.0.0.1:7890"""
    if not env_value:
        return None
    env_value = env_value.strip()
    if env_value.startswith("http://"):
        ptype = "http"
        addr = env_value[7:]
    elif env_value.startswith("https://"):
        ptype = "https"
        addr = env_value[8:]
    elif env_value.startswith("socks5://"):
        ptype = "socks5"
        addr = env_value[9:]
    else:
        ptype = "http"
        addr = env_value
    if "@" in addr:
        auth, addr = addr.split("@", 1)
        username, password = auth.split(":", 1) if ":" in auth else (auth, "")
    else:
        username = password = ""
    if ":" in addr:
        host, port_str = addr.rsplit(":", 1)
        try:
            port = int(port_str)
        except ValueError:
            port = 7890
    else:
        host = addr
        port = 7890
    result = {"server": f"{ptype}://{host}:{port}"}
    if username:
        result["username"] = username
    if password:
        result["password"] = password
    return result


def load_proxy_config():
    """加载代理配置，返回 Playwright 需要的 proxy 字典，或 None"""
    if not CONFIG_PATH.exists():
        return None

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
    except Exception:
        return None

    proxy = cfg.get("proxy", {})
    if not proxy.get("enabled", True):
        return None

    # 如果关闭了自动检测，直接使用配置文件中的参数
    if not proxy.get("auto_detect", True):
        host = proxy.get("host", "127.0.0.1")
        port = proxy.get("port", 7890)
        ptype = proxy.get("type", "http")
        username = proxy.get("username", "")
        password = proxy.get("password", "")

        proxy_url = f"{ptype}://{host}:{port}"
        result = {"server": proxy_url}
        if username:
            result["username"] = username
        if password:
            result["password"] = password
        return result

    # 自动检测模式：优先读取系统环境变量
    for env_name in ["HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"]:
        env_val = os.environ.get(env_name)
        if env_val:
            parsed = _parse_proxy_env(env_val)
            if parsed:
                return parsed

    # 其次使用增强检测：注册表 + 端口扫描
    try:
        from core.proxy import detect_best_proxy
        candidates = detect_best_proxy()
        if candidates:
            best = candidates[0]
            server = best["server"]
            # detect_best_proxy 返回的可能是 "http://127.0.0.1:7890" 或 "http=127.0.0.1:7890"
            # 统一处理
            if "=" in server and "://" not in server:
                # 注册表格式 "http=127.0.0.1:7890"
                server = server.split("=", 1)[-1]
            if "://" not in server:
                server = f"http://{server}"
            return {"server": server}
    except ImportError:
        pass

    return None


def load_cdp_config():
    """加载 CDP 配置，返回 (enabled, port, chrome_path)"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
    except Exception:
        return False, 9222, ""

    cdp = cfg.get("browser", {}).get("cdp", {})
    return cdp.get("enabled", False), cdp.get("port", 9222), cdp.get("chrome_path", "")


# 真实的桌面端 User-Agent 池（Chrome 稳定版）
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
]

# 真实屏幕分辨率池
SCREEN_SIZES = [
    {"width": 1920, "height": 1080},
    {"width": 2560, "height": 1440},
    {"width": 1366, "height": 768},
    {"width": 1440, "height": 900},
    {"width": 1536, "height": 864},
]


class ScraperBase:
    """通用浏览器采集基类（持久化 Profile + 自然行为版）"""

    def __init__(self, headless: bool = True):
        self.headless = headless
        self.context: BrowserContext = None
        self.page: Page = None
        self._playwright = None
        self._browser = None  # CDP 模式下的 browser 对象
        self._is_cdp = False
        self._skip_warmup = False  # 验证接管时跳过预热

    def start(self, use_cdp: bool = True):
        """启动浏览器。use_cdp=False 强制使用内置浏览器（如 Google）。
        use_cdp=True 时检查 config 决定是否走 CDP（如 Instagram/WhatsApp）。"""
        self._playwright = sync_playwright().start()

        if use_cdp:
            cdp_enabled, cdp_port, chrome_path = load_cdp_config()
            if cdp_enabled:
                self._start_cdp(cdp_port, chrome_path)
                return

        self._start_builtin()

    def _start_cdp(self, port: int, chrome_path: str = ""):
        """CDP 模式：连接 Chrome。未运行则自动启动（使用用户真实Profile）"""
        self._is_cdp = True
        self.headless = False

        cdp_url = f"http://127.0.0.1:{port}"
        print(f"[CDP] 连接 Chrome ({cdp_url})...")

        try:
            self._browser = self._playwright.chromium.connect_over_cdp(cdp_url)
            print("[CDP] ✓ 已连接到 Chrome")
        except Exception:
            print("[CDP] Chrome 未连接，自动启动独立实例...")
            self._launch_chrome_cdp(port, chrome_path)
            self._browser = self._playwright.chromium.connect_over_cdp(cdp_url)
            print("[CDP] ✓ Chrome 已自动启动并连接")

        if self._browser.contexts:
            self.context = self._browser.contexts[0]
            pages = self.context.pages
            print(f"[CDP] 复用浏览器会话（{len(pages)} 个标签页）")
        else:
            self.context = self._browser.new_context()
            pages = []
            print("[CDP] 创建新上下文")

        # 使用已有的 page 或新建
        if pages:
            self.page = pages[0]
        else:
            self.page = self.context.new_page()

        print("[CDP] 使用真实浏览器，无需预热")
        self.random_delay(1, 3)

    def _launch_chrome_cdp(self, port: int, chrome_path: str = ""):
        """启动 Chrome CDP。策略：优先真实 Profile（日常指纹），
        检测到 Chrome 进程冲突时退回临时 Profile（深拷贝数据保留指纹）。"""
        chrome_exe = self._find_chrome_exe(chrome_path)
        if not chrome_exe:
            raise Exception("找不到 Chrome，请在 settings.yaml 的 chrome_path 手动指定")
        print(f"[CDP] Chrome: {chrome_exe}")

        # ── 策略 1：真实 Profile ──
        if self._try_launch_real_profile(chrome_exe, port):
            return

        # ── 策略 2：临时 Profile（深拷贝） ──
        print("[CDP] 切换到临时 Profile 模式...")
        self._launch_temp_profile(chrome_exe, port)

    # ── 策略 1：真实 Profile ────────────────────────────────────

    def _try_launch_real_profile(self, chrome_exe: str, port: int) -> bool:
        """用真实 Chrome Profile 启动浏览器（完整指纹：扩展/历史/偏好全在）。
        返回 True 表示端口就绪；返回 False 表示被已有 Chrome 进程吞掉。"""
        import subprocess

        real_profile = Path(os.path.expandvars(
            r"%LOCALAPPDATA%\\Google\\Chrome\\User Data"))

        # 检测真实 Profile 是否被运行的 Chrome 锁定
        if self._is_profile_locked(real_profile):
            print("[CDP] Chrome 正在运行（Profile 锁定），跳过真实 Profile")
            return False

        print("[CDP] 使用真实 Profile 启动 Chrome...")
        proc = subprocess.Popen(
            [chrome_exe, f"--remote-debugging-port={port}",
             "--remote-allow-origins=*",
             "--no-first-run", "--no-default-browser-check"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        # 短期等待：如果 Chrome 被已有进程吞掉，端口永远不会就绪
        print(f"[CDP] 等待端口 {port}（最多 8 秒）...")
        for i in range(10):
            time.sleep(0.8)
            if self._port_ready(port):
                print(f"[CDP] ✓ 端口 {port} 就绪（真实 Profile，{int((i+1)*0.8)}s）")
                return True

        # 端口未就绪 → 进程被后台 Chrome 吞掉了
        print("[CDP] 端口未就绪（进程被后台 Chrome 吞掉）")
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except Exception:
            pass
        return False

    def _is_profile_locked(self, profile_path: Path) -> bool:
        """检测 Chrome Profile 是否被正在运行的 Chrome 进程锁定"""
        # 方法 1：SingletonLock 文件（Chrome 全局互斥锁）
        lock_file = profile_path / "SingletonLock"
        if lock_file.exists():
            return True

        # 方法 2：Cookies 数据库排他锁（Chrome 运行时锁定 SQLite）
        cookies_db = profile_path / "Default" / "Cookies"
        if cookies_db.exists():
            try:
                import sqlite3
                conn = sqlite3.connect(str(cookies_db))
                conn.close()
            except Exception:
                return True

        return False

    # ── 策略 2：临时 Profile（深拷贝） ──────────────────────────

    def _launch_temp_profile(self, chrome_exe: str, port: int):
        """用临时 Profile 启动 Chrome，深拷贝数据保留真实浏览器指纹"""
        import subprocess
        import shutil

        temp_profile = Path(os.environ.get("TEMP", ".")) / "chrome_cdp_profile"
        is_new = not (temp_profile / "Default").exists()
        temp_profile.mkdir(parents=True, exist_ok=True)

        if is_new:
            real_profile = Path(os.path.expandvars(
                r"%LOCALAPPDATA%\\Google\\Chrome\\User Data"))
            print("[CDP] 首次创建临时Profile，深拷贝真实Chrome数据...")
            self._deep_copy_profile(real_profile, temp_profile)
        else:
            print("[CDP] 复用已有临时Profile（保留上次登录态）")

        subprocess.Popen(
            [chrome_exe, f"--remote-debugging-port={port}",
             "--remote-allow-origins=*",
             f"--user-data-dir={temp_profile}",
             "--no-first-run", "--no-default-browser-check"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        print(f"[CDP] 等待端口 {port}...")
        for i in range(30):
            time.sleep(1)
            if self._port_ready(port):
                print(f"[CDP] ✓ 端口 {port} 就绪（临时Profile，{i+1}s）")
                return
        raise Exception(f"端口 {port} 超时未就绪（30s）")

    def _deep_copy_profile(self, src: Path, dst: Path):
        """深拷贝 Chrome Profile 数据：不只是 Cookies，而是完整指纹
        （Preferences / History / Web Data / 扩展数据 / Local Storage 等）"""
        import shutil

        # 核心文件（必须）
        critical_files = [
            "Local State",
            "Default/Preferences",
            "Default/Bookmarks",
            "Default/Cookies",
            "Default/Login Data",
            "Default/Web Data",
            "Default/History",
            "Default/Favicons",
            "Default/Shortcuts",
            "Default/Top Sites",
        ]

        # 浏览器指纹目录（扩展设置、站点存储等）
        fingerprint_dirs = [
            "Default/Local Storage",
            "Default/Session Storage",
            "Default/Extension Rules",
            "Default/Extension State",
            "Default/Local Extension Settings",
            "Default/Managed Extension Settings",
            "Default/Sync Extension Settings",
        ]

        copied = 0
        failed = 0

        for rel in critical_files:
            s = src / rel
            d = dst / rel
            if s.exists():
                try:
                    d.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(str(s), str(d))
                    copied += 1
                except Exception:
                    failed += 1

        for rel in fingerprint_dirs:
            s_dir = src / rel
            if s_dir.is_dir():
                d_dir = dst / rel
                try:
                    d_dir.mkdir(parents=True, exist_ok=True)
                    for item in s_dir.iterdir():
                        try:
                            dest = d_dir / item.name
                            if item.is_file():
                                shutil.copy2(str(item), str(dest))
                            elif item.is_dir():
                                shutil.copytree(str(item), str(dest), dirs_exist_ok=True)
                        except Exception:
                            pass
                    copied += 1
                except Exception:
                    failed += 1

        print(f"[CDP] Profile 深拷贝完成: {copied} 项成功, {failed} 项跳过（可忽略）")

    def _port_ready(self, port: int) -> bool:
        """检测 TCP 端口是否正在监听"""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.3)
        result = sock.connect_ex(("127.0.0.1", port))
        sock.close()
        return result == 0

    @staticmethod
    def _find_chrome_exe(preferred: str = "") -> str:
        """查找 Chrome 可执行文件路径"""
        import subprocess

        # 优先使用配置的路径
        if preferred and Path(preferred).exists():
            return preferred

        # 标准安装路径
        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        for p in candidates:
            if Path(p).exists():
                return p

        # 从注册表查找
        try:
            result = subprocess.run(
                ['reg', 'query',
                 r'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe',
                 '/ve'],
                capture_output=True, text=True, timeout=5
            )
            for line in result.stdout.splitlines():
                if 'REG_SZ' in line or 'REG_EXPAND_SZ' in line:
                    path = line.strip().split('    ')[-1].strip()
                    if Path(path).exists():
                        return path
        except Exception:
            pass

        return ""

    def _start_builtin(self):
        """内置模式：Playwright 自启 Chromium"""
        self._is_cdp = False
        proxy = load_proxy_config()
        USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

        if proxy:
            print(f"[代理] 使用代理: {proxy['server']}")
        else:
            print("[代理] 未检测到代理，将直连网络")

        chosen_ua = random.choice(USER_AGENTS)
        screen = random.choice(SCREEN_SIZES)
        # viewport 略小于屏幕，模拟真实用户不会全屏最大化
        viewport = {
            "width": screen["width"] - random.randint(100, 400),
            "height": screen["height"] - random.randint(100, 300),
        }

        # 精简启动参数：只保留必要的，去掉一堆 disable-* 防止成为检测信号
        args = [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--window-size={screen['width']},{screen['height']}",
            "--start-maximized",
            "--disable-features=InterestFeedContentSuggestions",
            "--disable-features=TranslateUI",
        ]

        # 持久化上下文配置
        context_options = {
            "headless": self.headless,
            "args": args,
            "viewport": viewport,
            "screen": screen,
            "locale": "en-US",
            "timezone_id": "America/New_York",
            "permissions": [],
            "color_scheme": "light",
            "user_agent": chosen_ua,
            "java_script_enabled": True,
            "bypass_csp": True,
            "accept_downloads": True,
        }
        if proxy:
            context_options["proxy"] = proxy

        self.context = self._playwright.chromium.launch_persistent_context(
            str(USER_DATA_DIR),
            **context_options
        )

        # 注入 stealth（覆盖指纹：navigator.webdriver、plugins、webgl 等）
        _stealth.apply_stealth_sync(self.context)

        self.page = self.context.new_page()
        self.random_delay(1, 3)

        # 预热（验证接管时跳过）
        if not self._skip_warmup:
            self._warm_up()
        self._skip_warmup = False  # 重置

    def _warm_up(self):
        """预热：先访问几个正常网站，建立正常用户画像，最后到 Google 首页"""
        # 先访问一个中立网站（如维基百科或新闻），让浏览器"热身"
        warm_sites = [
            "https://en.wikipedia.org/wiki/Main_Page",
            "https://www.bbc.com",
            "https://www.reddit.com",
        ]
        try:
            site = random.choice(warm_sites)
            print(f"[预热] 访问 {site}")
            self.page.goto(site, wait_until="domcontentloaded", timeout=25000)
            self.random_delay(3, 6)
            # 随机滚动
            self.scroll_down(random.randint(1, 3))
            self.random_delay(2, 4)
        except Exception as e:
            print(f"[预热] 访问热身网站失败（可忽略）: {e}")

        # 然后访问 Google 首页，模拟真实用户"打开 Google 准备搜索"
        try:
            print("[预热] 访问 Google 首页...")
            self.page.goto("https://www.google.com", wait_until="domcontentloaded", timeout=25000)
            self.random_delay(4, 8)
            # 随机滚动
            self.scroll_down(random.randint(0, 2))
            self.random_delay(1, 3)
            # 偶尔点击一下首页的某个链接（极低概率）
            if random.random() < 0.15:
                try:
                    links = self.page.locator("a[href^='https']").all()
                    if links:
                        random.choice(links).click(timeout=5000)
                        self.random_delay(2, 4)
                        self.page.go_back(wait_until="domcontentloaded", timeout=15000)
                        self.random_delay(2, 4)
                except Exception:
                    pass
        except Exception as e:
            print(f"[预热] 访问 Google 首页失败（可忽略）: {e}")

    def close(self):
        """关闭浏览器会话。CDP 模式只断开连接不关浏览器"""
        if self._is_cdp:
            # CDP 模式：只关闭我们打开的页面，不动用户的浏览器
            if self.page and not self.page.is_closed():
                try:
                    self.page.close()
                except Exception:
                    pass
            self.page = None
            self.context = None
            if self._browser:
                try:
                    self._browser.close()  # 断开 CDP 连接，不关浏览器
                except Exception:
                    pass
                self._browser = None
        else:
            if self.context:
                self.context.close()
                self.context = None

        if self._playwright:
            self._playwright.stop()
            self._playwright = None

    def relaunch_headful(self, goto_url: str = ""):
        """检测到人机验证时，切换到有界面模式"""
        if self._is_cdp:
            # CDP 模式：浏览器已经是有界面的，导航到验证页即可
            print("[切换] CDP 模式，浏览器已可见，等待用户处理验证...")
            if goto_url:
                try:
                    self.page.goto(goto_url, wait_until="domcontentloaded", timeout=30000)
                except Exception:
                    pass
            return

        print("[切换] 检测到人机验证，切换到有界面模式...")
        self.close()
        self.headless = False
        self._skip_warmup = True  # 验证接管时不预热
        self.start(use_cdp=self._is_cdp)
        if goto_url:
            try:
                self.page.goto(goto_url, wait_until="domcontentloaded", timeout=30000)
                self.random_delay(2, 4)
            except Exception as e:
                print(f"[切换] 恢复之前页面失败: {e}")
        print("[切换] 已弹出浏览器窗口，请手动完成验证")

    def relaunch_headless(self, goto_url: str = ""):
        """验证通过后，切回无头模式"""
        if self._is_cdp:
            # CDP 模式：不需要切换
            if goto_url:
                try:
                    self.page.goto(goto_url, wait_until="domcontentloaded", timeout=30000)
                except Exception:
                    pass
            return

        print("[切换] 验证已通过，关闭浏览器窗口，切回无头模式...")
        self.close()
        self.headless = True
        self._skip_warmup = True  # 切回无头时也不预热
        self.start(use_cdp=self._is_cdp)
        if goto_url:
            try:
                self.page.goto(goto_url, wait_until="domcontentloaded", timeout=30000)
                self.random_delay(2, 4)
            except Exception as e:
                print(f"[切换] 恢复页面失败: {e}")
        print("[切换] 已切回无头模式，继续采集")

    def random_delay(self, min_sec: float = 2.0, max_sec: float = 5.0):
        """随机延迟，模拟人类行为"""
        time.sleep(random.uniform(min_sec, max_sec))

    def safe_goto(self, url: str, timeout: int = 30000):
        """安全打开网页，带重试和随机行为"""
        for attempt in range(3):
            try:
                self.page.goto(url, wait_until="domcontentloaded", timeout=timeout)
                self.random_delay(1, 2)
                if random.random() > 0.5:
                    self.scroll_down(random.randint(1, 3))
                return True
            except Exception as e:
                if attempt == 2:
                    raise e
                self.random_delay(3, 6)
        return False

    def scroll_down(self, times: int = 1):
        """向下滚动，模拟人类阅读"""
        for _ in range(times):
            self.page.mouse.wheel(0, random.randint(600, 1200))
            self.random_delay(0.5, 1.5)

    def scroll_up(self, times: int = 1):
        """向上滚动"""
        for _ in range(times):
            self.page.mouse.wheel(0, -random.randint(400, 800))
            self.random_delay(0.3, 1.0)

    def random_click(self, selector: str, probability: float = 0.3):
        """随机点击某个元素，模拟人类行为"""
        if random.random() < probability:
            try:
                el = self.page.locator(selector).first
                if el.count() > 0:
                    el.click(timeout=5000)
                    self.random_delay(1, 3)
            except Exception:
                pass

    def get_page_text(self) -> str:
        """获取当前页面全部文本"""
        try:
            return self.page.inner_text("body", timeout=10000)
        except Exception:
            return ""
