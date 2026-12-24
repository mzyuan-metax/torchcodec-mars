#!/usr/bin/env bash
# install_deps.sh — torchcodec-mars 离线依赖安装（mars/requirements.txt 为单一事实源）
#
# 用法（真机）：
#   bash mars/scripts/install_deps.sh [wheelhouse_dir]
#
# 离线感知：wheelhouse 存在时走 --no-index --find-links（air-gapped 口径）；
# 未提供 wheelhouse 目录时回退默认 pip（仅在有网环境可用——真机请勿依赖此回退）。
set -eu

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
REQ="$REPO/mars/requirements.txt"
WHEELHOUSE="${1:-}"

PY="${PYTHON:-python3}"

if [ ! -f "$REQ" ]; then
    echo "FATAL: requirements file not found: $REQ" >&2
    exit 1
fi

if [ -n "$WHEELHOUSE" ] && [ -d "$WHEELHOUSE" ]; then
    echo "[install_deps] offline mode: wheelhouse=$WHEELHOUSE"
    "$PY" -m pip install --no-index --find-links "$WHEELHOUSE" -r "$REQ"
else
    echo "[install_deps] WARNING: no wheelhouse given; falling back to online pip" >&2
    echo "[install_deps] (air-gapped machines must pass a wheelhouse directory)" >&2
    "$PY" -m pip install -r "$REQ"
fi

echo "[install_deps] done"