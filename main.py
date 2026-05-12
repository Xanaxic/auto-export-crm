import sys
from pathlib import Path

# 确保项目根目录在 Python 路径中
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# 启动时检查 Scrapling 依赖（Google 采集需要）
_scrapling_ok = False
try:
    import scrapling  # noqa: F401
    _scrapling_ok = True
except ImportError:
    pass

from ui.main_window import run

if __name__ == "__main__":
    if not _scrapling_ok:
        print("[WARNING] Scrapling not found — Google search will not work.")
        print("  Install: venv\\Scripts\\pip install scrapling curl_cffi patchright")
    run()
