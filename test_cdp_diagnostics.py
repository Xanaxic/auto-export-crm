"""
CDP 模式诊断测试脚本
在 Windows CMD 中运行:
  venv\Scripts\python test_cdp_diagnostics.py
"""
import sys
import subprocess
import socket
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

print("=" * 55)
print("  CDP 模式诊断测试")
print("=" * 55)
print()

# ── Step 1: 检查 Chrome 进程 ──
print("[1/5] 检查 Chrome 进程...")
try:
    result = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq chrome.exe", "/FO", "CSV", "/NH"],
        capture_output=True, text=True, shell=True
    )
    chrome_lines = [l for l in result.stdout.strip().split('\n') if l.strip()]
    print(f"       找到 {len(chrome_lines)} 个 Chrome 进程")
except Exception as e:
    print(f"       检查失败: {e}")

# ── Step 2: 检查 9222 端口 ──
print()
print("[2/5] 检查 CDP 端口 9222...")
port_open = False
try:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(3)
    result = sock.connect_ex(("127.0.0.1", 9222))
    sock.close()
    if result == 0:
        port_open = True
        print("       ✓ 端口 9222 已打开")
    else:
        print("       ✗ 端口 9222 未打开")
except Exception as e:
    print(f"       ✗ 检查失败: {e}")

# ── Step 3: HTTP 探测 ──
print()
print("[3/5] HTTP 探测 CDP 端点...")
if port_open:
    try:
        import urllib.request
        resp = urllib.request.urlopen("http://127.0.0.1:9222/json/version", timeout=5)
        data = resp.read().decode()
        print(f"       ✓ CDP 响应: {data[:200]}")
    except Exception as e:
        print(f"       ✗ HTTP 探测失败: {e}")
        port_open = False
else:
    print("       ⊘ 跳过（端口未打开）")

# ── Step 4: Playwright 连接测试 ──
print()
print("[4/5] Playwright CDP 连接测试...")
if not port_open:
    print("       ⊘ 跳过（端口未打开）")
    print()
    print("=" * 55)
    print("  请先启动 CDP 模式的 Chrome：")
    print("  1. 完全关闭所有 Chrome 窗口")
    print("  2. 双击运行 Chrome_CDP.bat")
    print("  3. 确认 Chrome 窗口出现后，重新运行本脚本")
    print("=" * 55)
    sys.exit(1)

from playwright.sync_api import sync_playwright

try:
    pw = sync_playwright().start()
    print("       Playwright 已启动")

    cdp_url = "http://127.0.0.1:9222"
    browser = pw.chromium.connect_over_cdp(cdp_url)
    print(f"       ✓ CDP 连接成功")

    contexts = browser.contexts
    print(f"       上下文数: {len(contexts)}")

    if contexts:
        ctx = contexts[0]
        pages = ctx.pages
        print(f"       页面数: {len(pages)}")

        if pages:
            page = pages[0]
            url = page.url
            title = page.title()
            print(f"       当前页面: {title[:50]}")
            print(f"       当前 URL : {url[:80]}")

            # 测试导航
            print()
            print("[5/5] 导航测试...")
            page.goto("https://www.google.com", wait_until="domcontentloaded", timeout=15000)
            print(f"       ✓ 导航成功 → {page.title()[:50]}")
        else:
            print("       ⚠ 没有打开的页面，创建新页面...")
            page = ctx.new_page()
            page.goto("https://www.google.com", wait_until="domcontentloaded", timeout=15000)
            print(f"       ✓ 新页面导航成功 → {page.title()[:50]}")
    else:
        print("       ⚠ 没有浏览器上下文")
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto("https://www.google.com", wait_until="domcontentloaded", timeout=15000)
        print(f"       ✓ 创建新上下文 + 导航成功 → {page.title()[:50]}")

    browser.close()
    pw.stop()
    print()
    print("=" * 55)
    print("  ✓ CDP 模式工作正常！")
    print("=" * 55)

except Exception as e:
    print(f"       ✗ Playwright 连接失败: {e}")
    print()
    print("=" * 55)
    print("  可能的原因：")
    print("  1. Chrome 版本与 Playwright Chromium 不兼容")
    print("  2. 检查 venv 中的 Playwright 版本：")
    print("     venv\\Scripts\\pip show playwright")
    print("  3. 尝试更新 Playwright：")
    print("     venv\\Scripts\\pip install --upgrade playwright")
    print("=" * 55)
    sys.exit(1)
