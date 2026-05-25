"""代理检测与验证模块 — Windows 系统代理 + 常见端口扫描 + 连通性测试"""
import socket
import time
import urllib.request
import os
from typing import Optional, Dict, List

# ── 常见代理端口（按优先级排列） ──
# Clash / Clash Verge / Clash Meta: 7890(http) 7891(socks5) 9090(mixed)
# V2Ray / V2RayN / Nekoray: 10808(http) 10809(socks5)
# Shadowsocks / SSR: 1080(socks5) 1086
# Privoxy: 8118
# 通用 HTTP 代理: 8080, 3128, 8888
COMMON_PORTS: Dict[str, List[int]] = {
    "http": [7890, 10808, 8118, 8080, 3128, 8888, 9090],
    "socks5": [7891, 10809, 1080],
}


def detect_windows_system_proxy() -> Optional[Dict]:
    """读取 Windows 系统代理设置（注册表 Internet Settings）"""
    if os.name != "nt":
        return None
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
        )
        enabled = False
        server = ""
        try:
            enabled_val, _ = winreg.QueryValueEx(key, "ProxyEnable")
            enabled = bool(enabled_val)
        except OSError:
            pass
        try:
            server, _ = winreg.QueryValueEx(key, "ProxyServer")
        except OSError:
            pass
        winreg.CloseKey(key)

        if enabled and server:
            # ProxyServer 格式: "127.0.0.1:7890" 或 "http=127.0.0.1:7890;https=..."
            addr = server.strip()
            if "=" in addr:
                # 多协议格式，取 http= 部分
                for part in addr.split(";"):
                    part = part.strip()
                    if part.lower().startswith("http="):
                        addr = part[5:]
                        break
            if ":" in addr:
                host, port_str = addr.rsplit(":", 1)
                try:
                    port = int(port_str)
                    return {"server": f"http://{host}:{port}", "source": "注册表系统代理"}
                except ValueError:
                    pass
    except Exception:
        pass
    return None


def scan_local_ports(proxy_type: str = "http", timeout: float = 0.5) -> List[Dict]:
    """扫描常见本地代理端口，返回所有开放的"""
    results = []
    ports = COMMON_PORTS.get(proxy_type, COMMON_PORTS["http"])
    for port in ports:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            ret = sock.connect_ex(("127.0.0.1", port))
            sock.close()
            if ret == 0:
                results.append({
                    "server": f"{proxy_type}://127.0.0.1:{port}",
                    "type": proxy_type,
                    "port": port,
                })
        except Exception:
            continue
    return results


def detect_best_proxy() -> List[Dict]:
    """综合检测所有可用代理（注册表 + 端口扫描），返回列表"""
    candidates: List[Dict] = []

    # 1. 环境变量
    for env_name in ["HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"]:
        val = os.environ.get(env_name)
        if val:
            candidates.append({"server": val, "source": f"环境变量 {env_name}"})

    # 2. Windows 注册表系统代理
    sys_proxy = detect_windows_system_proxy()
    if sys_proxy:
        candidates.append(sys_proxy)

    # 3. 端口扫描（http + socks5）
    for ptype in ["http", "socks5"]:
        for found in scan_local_ports(ptype):
            found["source"] = f"端口扫描 {found['port']}"
            # 去重：同 server 不重复加
            if not any(c.get("server") == found["server"] for c in candidates):
                candidates.append(found)

    return candidates


def validate_proxy(proxy_url: str, test_url: str = "https://www.google.com",
                   timeout: int = 8) -> Dict:
    """通过实际 HTTP 请求验证代理是否可用，返回 {ok, latency_ms, error}"""
    result = {"ok": False, "latency_ms": 0, "error": ""}
    try:
        # 解析代理 URL
        from urllib.parse import urlparse
        parsed = urlparse(proxy_url)
        proxy_type = parsed.scheme or "http"
        proxy_host = parsed.hostname
        proxy_port = parsed.port

        # 构造代理 handler
        if proxy_type in ("http", "https"):
            proxy_handler = urllib.request.ProxyHandler({
                "http": f"{proxy_type}://{proxy_host}:{proxy_port}",
                "https": f"{proxy_type}://{proxy_host}:{proxy_port}",
            })
        elif proxy_type == "socks5":
            proxy_handler = urllib.request.ProxyHandler({
                "http": f"socks5://{proxy_host}:{proxy_port}",
                "https": f"socks5://{proxy_host}:{proxy_port}",
            })
        else:
            result["error"] = f"不支持的代理类型: {proxy_type}"
            return result

        opener = urllib.request.build_opener(proxy_handler)
        req = urllib.request.Request(test_url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        })

        start = time.time()
        resp = opener.open(req, timeout=timeout)
        elapsed = int((time.time() - start) * 1000)
        resp.close()

        if 200 <= resp.status < 400:
            result["ok"] = True
            result["latency_ms"] = elapsed
        else:
            result["error"] = f"HTTP {resp.status}"
    except urllib.error.URLError as e:
        result["error"] = f"无法连接: {e.reason}"
    except Exception as e:
        result["error"] = str(e)[:80]

    return result


def test_and_rank_proxies(test_url: str = "https://www.google.com",
                          timeout: int = 8) -> List[Dict]:
    """检测所有代理并按连通性排序，返回 [{server, source, ok, latency_ms}]"""
    candidates = detect_best_proxy()
    results = []
    for c in candidates:
        server = c["server"]
        # 如果 server 是原始 URL（如 http://host:port），直接验证
        if "://" in server:
            validation = validate_proxy(server, test_url, timeout)
        else:
            validation = validate_proxy(f"http://{server}", test_url, timeout)
        results.append({
            "server": server,
            "source": c.get("source", "未知"),
            "ok": validation["ok"],
            "latency_ms": validation["latency_ms"],
            "error": validation["error"],
        })
    # 可用的排前面，按延迟排序
    results.sort(key=lambda r: (not r["ok"], r["latency_ms"]))
    return results


class ProxyPool:
    """代理池 — 自动检测、排序、容错切换。"""

    def __init__(self):
        self._proxies: list = []
        self._current_index: int = 0
        self._failures: dict = {}

    def initialize(self):
        self._proxies = test_and_rank_proxies()
        self._current_index = 0
        self._failures = {}

    @property
    def available(self) -> bool:
        return any(p["ok"] for p in self._proxies)

    def get_current(self) -> dict | None:
        for i in range(len(self._proxies)):
            idx = (self._current_index + i) % len(self._proxies)
            p = self._proxies[idx]
            if p["ok"] and self._failures.get(p["server"], 0) < 3:
                self._current_index = idx
                return {"server": p["server"]}
        return None

    def report_failure(self, server: str):
        self._failures[server] = self._failures.get(server, 0) + 1

    def next_proxy(self) -> dict | None:
        if not self._proxies:
            return None
        self._current_index = (self._current_index + 1) % len(self._proxies)
        return self.get_current()
