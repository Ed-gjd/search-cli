# 🔍 search-cli

**统一搜索入口** —— 在终端里、在 Agent 里，一句话获取全球信息。

所有数据保存在当前目录的 `.search-cli/` 下，随项目一起携带。

```bash
# 推荐：免安装直接运行
source setup.sh
search "今天 AI 圈有什么新闻"

# 或 pip 安装
pip install search-cli
search "Rust 2026 edition 新特性"
```

---

## ✨ 特性一览

| 特性 | 说明 |
|------|------|
| **🚀 零配置可用** | 装好就能用，无需任何 API Key |
| **💻 终端 CLI** | `search "关键词"` 秒出结果 |
| **🤖 Claude Code 集成** | MCP Server 一键注册 |
| **🇨🇳 DeepSeek / Qwen / Kimi** | 三种方式集成国内大模型 |
| **🔌 6 个搜索引擎** | 自由切换，自动降级 |
| **♻️ 混合搜索** | 多引擎并行，去重合并 |
| **📋 搜索历史** | SQLite 持久化，支持重复搜索 |
| **💰 费用追踪** | 按 Provider 统计，免费额度可见 |
| **📂 本地优先** | 配置/历史/费用都在项目目录 |

---

## 📦 安装

### 环境要求

- **Python ≥ 3.11**（必需）
- `git`（仅源码安装时需要）

### 方式一：免安装直接运行（推荐试用）

不污染全局环境，适合先跑起来看看：

```bash
cd search-cli
source setup.sh        # 自动创建 .venv 并安装依赖，添加 search 别名
search "关键词"
```

或单次运行，不留别名：

```bash
./run.sh "关键词"
```

> 💡 方式一的 `search` 别名只在当前终端有效，持久化方法在脚本执行完后会提示（写入 `~/.bashrc`）。

### 方式二：pip 安装

```bash
pip install search-cli
search "关键词"
```

> ⏳ PyPI 包尚在发布流程中（见文末「路线图」），发布前请使用方式一或方式三。

### 方式三：源码安装

```bash
git clone https://github.com/user/search-cli
cd search-cli
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
```

要参与开发（跑测试、lint），安装 dev 依赖：

```bash
pip install -e ".[dev]"
```

### Windows 说明

`setup.sh` / `run.sh` 是 bash 脚本，Windows 原生终端请用方式二或方式三：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
search "关键词"
```

也可以在 WSL / Git Bash 里使用方式一。

### 验证安装

```bash
search --version     # 输出 search-cli v0.1.0
search --help        # 查看全部命令
search "hello"       # 零配置即可搜索（内置 demo 数据）
```

### 卸载

```bash
pip uninstall search-cli
rm -rf .search-cli   # 如需一并清除本地数据（配置/历史/费用）
```

---

## 🚀 快速开始

> 安装方式（免安装 / pip / 源码）详见 [📦 安装](#-安装)。

### 第一次搜索

```bash
# 零配置直接搜（Demo 内置数据）
search "Python 异步编程"

# JSON 输出
search --json "Rust 2026"

# 智能推荐引擎
search "AI Agent 框架" --auto
```

### 额度感知路由（`--auto` 的真实规则）

| 题目类型 | 走哪家 | 理由 |
|---|---|---|
| 含中文 | Exa | 唯一有可用中文覆盖的一家 |
| 英文时效（latest/today/带时间范围） | Querit | `took` 400ms，最快 |
| 长题 / 对比 / 要答案 / 要正文 | Tavily | 自带 answer 与 extract |
| 其余英文 | Brave | 5,000 次/月最抗烧 |

每月免费合计约 **7,800 次**（Brave 5,000 + Exa 833 + Tavily 1,000 + Querit 1,000）。
额度用到 90% 自动换下一家；失败降级沿同一条路线走，中文题不会退到 Querit。

```bash
search cost    # 本月各家已用次数 / 剩余额度
search keys    # 四家免费额度对照
```

---

## 🔑 一键配置（推荐）

配一个 API Key 就能搜索真实网络：

```bash
# 交互式选择要配置的引擎
search setup

# 或直接指定
search setup serper

# 流程：选择服务 → 自动打开浏览器 → 注册 → 粘贴 Key → 测试
```

推荐配置顺序：

| # | 服务 | 免费额度 | 配置 |
|---|------|---------|------|
| 1️⃣ | **Serper.dev** | **2500 次免费** 🔥 | `search setup serper` |
| 2️⃣ | Brave Search | ≈1000次/月 | `search setup brave` |
| 3️⃣ | Querit AI | 1000 次免费 | `search setup querit` |

### 查看所有 Provider 的免费额度

```bash
search keys
```

---

## 📖 使用指南

### 搜索

```bash
# 基础
search "关键词"

# 指定搜索引擎
search -p brave "Rust"
search -p querit "AI Agent"
search -p tavily "对比分析"
search -p serper "Python"
search -p search1api "中文结果"

# 混合搜索（多引擎并行）
search -H "最新科技新闻"

# 时间过滤
search -t d1 "今日新闻"
search -t w1 "本周热点"
search -t m1 "本月发布"

# 语言/地区
search -l zh-CN "机器学习"
search -r us "tech news"

# 排除站点
search --exclude "zhihu.com,csdn.net" "Rust 教程"

# 输出格式
search --json "关键词"          # JSON
search --markdown "关键词"      # Markdown

# 跳过缓存
search --no-cache "实时数据"

# 交互式浏览
search -i "Python"   # j/k 导航, o 打开, c 复制
```

### 搜索历史

```bash
search history          # 查看最近 20 条
search history -r 3     # 重复第 3 条搜索
search history -s Rust  # 搜索历史中包含 Rust 的
search history --clear  # 清除历史
```

### 费用追踪

```bash
search cost             # 本月费用汇总
search cost -d          # 详细统计
search cost -y 2026 -m 6  # 指定月份
```

### 管理配置

```bash
search config --show    # 查看配置
search config --test    # 测试连通性
search config --init    # 交互式向导
```

### 查看 Provider

```bash
search providers --list          # 列出所有引擎
search providers --info serper   # 查看详情
search providers --test          # 测试所有
```

---

## 🤖 LLM 集成

### Claude Code（MCP）

```bash
# 一键注册
search mcp --install
```

### DeepSeek / Qwen / Kimi

三种集成方式：

```bash
# 1. 粘贴上下文（最简单）
python -m search_cli.llm_tool format "你的问题"
# → 输出优化过的 Markdown，直接粘贴到任意大模型

# 2. Function Calling 规范
python -m search_cli.llm_tool spec
# → 输出 OpenAI 兼容的 tool 定义

# 3. 集成指南
python -m search_cli.llm_tool guide
```

---

## 🧩 支持的搜索引擎

| 标识 | 名称 | 费用 (/1K) | 免费额度 | 特点 |
|------|------|-----------|---------|------|
| `demo` | Wikipedia Demo | $0 🆓 | 无限制 | **零配置，内置数据** |
| `serper` | Serper.dev | $1.0 | 2500 次 🔥 | Google 搜索，注册最快 |
| `brave` | Brave Search | $5.0 | ≈1000次/月 | 独立索引，速度最快 |
| `querit` | Querit AI | $4.0 | 1000 次 | 1000亿+ 网页 |
| `tavily` | Tavily | $8.0 | 1000次/月 | AI Agent 原生，含 Extract |
| `search1api` | Search1API | $1.2 | 无 | 百度/微信/B站等中文源 |

---

## 📂 数据文件

所有数据保存在当前目录的 `.search-cli/` 下：

```
.search-cli/
├── config.toml       # 配置（API Key 等）
├── history.db        # 搜索历史（SQLite）
└── cost.db           # 费用记录（SQLite）
```

这样做的好处：
- **项目级配置**：不同项目用不同搜索引擎
- **可提交 `.search-config.toml` 到 git**（不含 Key，Key 用环境变量）
- **删除项目时不留痕迹**

---

## 🛠️ 开发

```bash
git clone https://github.com/user/search-cli
cd search-cli
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest tests/
```

---

## 🗺️ 路线图

- [ ] **PyPI 发布** — `pip install search-cli`
- [ ] **GitHub CI** — 自动测试 + 发布
- [ ] **Docker 镜像** — 容器化 MCP Server
- [ ] **Homebrew** — macOS/Linux

## 📄 License

MIT
