#!/bin/sh
set -eu

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
    echo "[错误] 未检测到 python3。" >&2
    echo "        请安装 Python 3.10 或更高版本，并确保 python3 在 PATH 中。" >&2
    exit 1
fi

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
    echo "[错误] 当前 Python 版本低于 3.10，本工具需要 Python 3.10+。" >&2
    python3 --version >&2 || true
    exit 1
fi

if ! python3 -c 'import PyQt6.QtWidgets' >/dev/null 2>&1; then
    echo "[提示] 未检测到 PyQt6，当前将继续使用旧版界面；安装 PyQt6 即可体验全新界面。"
    echo "        如要安装，请复制并运行以下命令："
    echo "        python3 -m pip install PyQt6"
fi

exec python3 main.py
