#!/usr/bin/env bash
# search-cli 免安装直接运行
# 用法: ./run.sh "关键词" [选项]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 自动创建 venv（如果不存在）
if [ ! -d "$SCRIPT_DIR/.venv" ]; then
    echo "📦 首次使用，创建虚拟环境..."
    python3 -m venv "$SCRIPT_DIR/.venv"
    "$SCRIPT_DIR/.venv/bin/pip" install -q -e "$SCRIPT_DIR"
    echo ""
fi

# 执行
exec "$SCRIPT_DIR/.venv/bin/python" -m search_cli "$@"
