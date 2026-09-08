#!/usr/bin/env bash
# search-cli 环境配置
# 用法: source setup.sh
# 效果: 添加 search 别名，无需 pip install 即可使用

SEARCH_CLI_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 创建/更新 venv
if [ ! -d "$SEARCH_CLI_DIR/.venv" ]; then
    echo "📦 首次使用，创建虚拟环境..."
    python3 -m venv "$SEARCH_CLI_DIR/.venv"
    "$SEARCH_CLI_DIR/.venv/bin/pip" install -q -e "$SEARCH_CLI_DIR"
fi

# 添加 search 别名
alias search="$SEARCH_CLI_DIR/.venv/bin/python -m search_cli"

echo "✅ search-cli 已就绪！"
echo "   用法: search \"关键词\""
echo "   或:   search --help"
echo ""
echo "💡 别名仅在当前终端有效。如需持久化:"
echo "   echo 'source $SEARCH_CLI_DIR/setup.sh' >> ~/.bashrc"
