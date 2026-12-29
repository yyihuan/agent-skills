"""在 Apple Silicon 上优先加载当前架构的 ZBar，不改变调用方环境。"""
import os
from pathlib import Path
import platform
import sys


def load():
    lib = Path("/opt/homebrew/lib/libzbar.dylib")
    if sys.platform != "darwin" or platform.machine() != "arm64" or not lib.is_file():
        from pyzbar import pyzbar
        return pyzbar

    var = "DYLD_LIBRARY_PATH"
    previous = os.environ.get(var)
    os.environ[var] = str(lib.parent) + (os.pathsep + previous if previous else "")
    try:
        from pyzbar import pyzbar
        return pyzbar
    finally:
        if previous is None:
            os.environ.pop(var, None)
        else:
            os.environ[var] = previous


pyzbar = load()
