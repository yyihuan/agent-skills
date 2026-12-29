#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd -P)"
cd "$root"
uv sync --locked
uv run --locked python scripts/read_qr.py --help >/dev/null
echo "二维码工具依赖已核对。"
