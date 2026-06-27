# LiteQuery

> 轻量 **Text2SQL Agent** 桌面级 Web 应用 —— 用一个自带轻量 Agent 的引擎，把「通用数据库客户端 + SQL 工作台」和「ChatBI 问数 + 语义治理层」合二为一，驱动你的自有 text2sql 模型。

融合 [chat2db](https://github.com/chat2db/chat2db)（数据库客户端 / SQL 工作台）与 [db-chat](https://github.com/fhs-opensource/db-chat)（问数 / 语义治理）的长处，用 **Python 原生栈** 重写：FastAPI 后端 + React 前端，**单机一条命令起，无需 PostgreSQL / Redis / JVM**。

---

## ✨ 特性

- **🤖 轻量 Agent 引擎**：工具循环（检索知识 → 取 DDL → 生成 SQL → 校验 → 执行 → 出错回喂纠错 → 出图），SSE 流式，全程可观测。
- **💬 既是问数、又是工作台**：自然语言 → SQL → 表格/柱/饼/折线图；Monaco 编辑器执行 / 格式化 / 保存 / 导出。
- **🧠 语义治理层**（差异化关键）：术语表 / 表关系 / 知识范围 / 指标库 / 字段注释 + 向量 RAG，让轻量模型在企业库上变准。
- **🗄️ 多数据源**：MySQL / PostgreSQL / SQLite，连接测试 + 对象浏览树 + 表结构。
- **🔒 安全**：只读默认 + 写/DDL 拦截（sqlglot）+ 行数上限 + 凭据 Fernet 加密 + JWT。
- **📊 评测**：评测集录入 + 一键跑准确率（执行结果一致性 / SQL 归一化）。
- **🪶 零中间件**：元数据 SQLite、向量嵌入式（numpy+SQLite）、模型走独立 HTTP。
- **🧩 模型可插拔**：OpenAI 兼容接口；内置确定性 **Mock 模型**，无需任何外部服务即可完整体验。

---

## 🏗️ 架构

```
┌───────────────────────────────────────────────────────────────┐
│            浏览器 (React + Vite + TS + AntD)                    │
│  问数对话 · SQL 工作台 · 数据源/语义层管理 · 图表渲染            │
└──────────────────────────┬────────────────────────────────────┘
                           │ REST + SSE
┌──────────────────────────┴────────────────────────────────────┐
│                   应用后端 (Python · FastAPI)                   │
│   API 层  │  Agent 引擎 (ReAct)  │  业务服务 (DS/SQL/语义/图表)  │
│   ┌──────────────────────────────────────────────────────┐    │
│   │ Agent 工具: search_knowledge · get_schema ·            │    │
│   │ get_relations · generate_sql · validate_sql · run_sql ·│    │
│   │ pick_chart                                              │    │
│   └──────┬──────────────────┬───────────────────┬─────────┘    │
│   ┌──────┴──────┐  ┌────────┴────────┐  ┌───────┴────────┐     │
│   │ 模型客户端   │  │ 向量检索 (RAG)   │  │ DB 执行引擎     │     │
│   │ OpenAI 兼容  │  │ numpy + SQLite   │  │ SQLAlchemy      │     │
│   └──────┬──────┘  └────────┬────────┘  └───────┬────────┘     │
└──────────┼──────────────────┼───────────────────┼──────────────┘
      ┌─────┴──────┐    ┌──────┴──────┐    ┌──────┴────────┐
      │ 模型服务    │    │ 应用元数据   │    │ 用户业务数据库 │
      │ GLM/OpenAI │    │ SQLite+向量  │    │ MySQL/PG/SQLite│
      │ /vLLM/Mock │    │              │    │ (默认只读)     │
      └────────────┘    └─────────────┘    └───────────────┘
```

**技术栈**

| 层 | 选型 |
|---|---|
| 后端 | Python 3.11+ · FastAPI · SQLAlchemy 2.0 · sqlglot · uv (依赖管理) |
| 前端 | React 18 · Vite · TypeScript · Ant Design 5 · Monaco · ECharts |
| 元数据 | SQLite（零运维） |
| 向量 | 嵌入式（numpy 余弦 + SQLite 存储，无 chromadb/onnx） |
| 模型 | OpenAI 兼容 HTTP（`/v1/chat/completions`，可选 `/v1/embeddings`） |
| 流式 | SSE（Server-Sent Events） |
| 鉴权 | JWT |

---

## 📁 项目结构

```
litequery/
├── README.md                     # 本文档
├── Makefile                      # 常用命令封装（uv + yarn）
├── dev.sh                        # 一键启动后端(:8000)+前端(:5173)
├── .env.example                  # 环境变量示例（复制为 .env）
├── .gitignore
│
├── backend/                      # ── FastAPI 后端（uv 管理的 Python 项目）──
│   ├── pyproject.toml            # 依赖 / 构建 / 控制台脚本入口
│   ├── uv.lock                   # 锁定依赖版本（请提交进 git）
│   ├── requirements.txt          # 导出的 pip 兼容回退（Docker 等）
│   ├── pytest.ini
│   ├── .venv/                    # uv 自动创建（已 gitignore）
│   └── litequery/
│       ├── main.py               # FastAPI 应用 + main() 命令入口
│       ├── config.py             # 环境配置（pydantic-settings）
│       ├── core/
│       │   ├── security.py       # Fernet 凭据加密 + bcrypt 密码哈希
│       │   ├── sqlgate.py        # sqlglot 只读拦截 / 格式化 / 方言转换
│       │   └── auth.py           # JWT 签发 + get_current_user 依赖
│       ├── dialects/
│       │   ├── base.py           # Dialect 抽象基类 + 数据类型
│       │   ├── _common.py        # SQLAlchemy 引擎缓存 + 反射 + 执行
│       │   ├── connect.py        # ConnectParams 构建（解密凭据）
│       │   ├── sqlite.py / mysql.py / postgresql.py   # 三种方言
│       │   └── registry.py       # get_dialect(type)
│       ├── model_client/
│       │   ├── base.py           # ModelClient 抽象
│       │   ├── openai_compat.py  # OpenAI 兼容 HTTP（chat + embedding + 流式）
│       │   ├── mock.py           # 确定性离线 Mock 模型
│       │   └── factory.py        # 按 设置/DB 选择 mock 或真实模型
│       ├── rag/
│       │   ├── store.py          # 嵌入式向量库（numpy 余弦）
│       │   └── indexer.py        # 索引 表/列/术语/few-shot
│       ├── agent/
│       │   ├── loop.py           # Agent 主循环（工具流 + 纠错 + SSE）
│       │   ├── tools.py          # 7 个工具 + AgentContext
│       │   ├── prompts.py        # Prompt 构造 + extract_sql
│       │   └── chart.py          # 图表类型启发式选择
│       ├── services/             # 业务逻辑层
│       │   ├── datasource.py     # 数据源 CRUD + 测试 + 对象树 + 表结构
│       │   ├── sql.py            # 工作台：执行/dry-run/格式化/转换/AI/保存/历史/导出
│       │   ├── semantic.py       # 术语/关系/范围/指标/注释 CRUD + 检索 + 索引
│       │   ├── chat.py           # 会话 + Agent 问数（流式）+ 推荐
│       │   ├── eval.py           # 评测用例 CRUD + 跑准确率
│       │   └── settings.py       # AI 模型配置 + 系统设置
│       ├── api/                  # REST/SSE 路由（薄层，调 services）
│       │   ├── auth.py / datasources.py / sql.py / semantic.py
│       │   ├── chat.py / eval.py / settings.py
│       │   └── __init__.py       # SSE 事件格式化助手
│       ├── schemas/              # Pydantic 请求/响应模型
│       ├── db/
│       │   ├── base.py           # 引擎 + 会话工厂 + Base
│       │   ├── models.py         # 全部 SQLAlchemy 模型
│       │   └── init_db.py        # 建表 + 播种 admin
│       └── seed/
│           └── demo.py           # 演示业务库 + 语义层 + 评测集
│   └── tests/                    # pytest（69 用例，13 文件）
│
├── frontend/                     # ── React 前端 ──
│   ├── package.json / vite.config.ts / tsconfig.json
│   ├── index.html
│   ├── dist/                     # 构建产物（后端可托管）
│   └── src/
│       ├── main.tsx / App.tsx / types.ts
│       ├── api/                  # axios 封装 + 各模块 + SSE 流客户端
│       ├── store/auth.ts         # zustand 鉴权状态
│       ├── layout/AppLayout.tsx  # 侧边栏 + 头部
│       ├── components/           # ChartRenderer / ResultTable / SqlBlock / ObjectTree
│       └── pages/                # Login / Chat / Workbench / Datasources
│                                 #   / Semantic / Eval / Settings
│
└── data/                         # 运行时目录（gitignore）
    ├── litequery.db              # 应用元数据库（含加密凭据）
    ├── demo_business.db          # 演示业务 SQLite 库
    ├── vectors/                  # 向量存储
    └── .fernet_key               # 凭据加密主密钥（生产请显式设置）
```

---

## 🚀 快速开始

```bash
git clone <repo> litequery && cd litequery

# 1) 安装依赖（后端 uv + 前端 yarn）
make install

# 2) 开发模式：后端 :8000 + 前端 :5173
./dev.sh
```

打开 <http://127.0.0.1:5173>，用 **admin / admin123** 登录。首启自动播种演示数据源 `demo-sales`（SQLite：用户/商品/订单 + 语义层 + 评测集）。

---

## 📦 跨平台安装与运行

### 前置条件

| 工具 | 版本 | 用途 |
|---|---|---|
| **uv** | ≥0.5 | Python 依赖与环境管理（[安装](https://docs.astral.sh/uv/getting-started/installation/)） |
| **Node.js** | ≥18（推荐 20/22） | 前端构建 |
| **yarn** 或 **npm** | 任意 | 前端包管理 |

> 不需要本机预装 Python——`uv` 会自动下载所需 Python（默认 3.12）。

### macOS

```bash
# 装 uv（任选其一）
brew install uv
# 或：curl -LsSf https://astral.sh/uv/install.sh | sh

# 装 node / yarn（如已有可跳过）
brew install node yarn

git clone <repo> litequery && cd litequery
make install        # = cd backend && uv sync  &&  cd frontend && yarn install
./dev.sh            # 开发模式
```

### Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh    # 装 uv
# node：用 NodeSource 或 nvm
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash - && sudo apt install -y nodejs
# yarn
corepack enable && corepack prepare yarn@stable --activate

git clone <repo> litequery && cd litequery
make install && ./dev.sh
```

### Windows (PowerShell)

```powershell
# 装 uv
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# node/yarn：装 Node.js 安装包 +  corepack enable

git clone <repo> litequery ; cd litequery
# Makefile 在 Windows 上需 GNU make；直接用 uv/yarn 更简单：
cd backend ; uv sync ; cd ..\frontend ; yarn install
# 启动（开两个终端）：
cd backend ; uv run litequery          # 后端 :8000
cd frontend ; yarn dev                 # 前端 :5173
```

> Windows 上无 `make` 时，直接按上面对应命令操作即可；`dev.sh` 是 bash 脚本，用 Git Bash/WSL 运行，或手动开两个终端。

---

## ⚙️ 配置（`.env`）

把 `.env.example` 复制为 `.env`（放项目根目录），按需修改。**所有变量都有合理默认值，零配置即可跑。**

| 变量 | 默认 | 说明 |
|---|---|---|
| `LITEQUERY_SECRET_KEY` | `change-me...` | JWT 签名密钥（**生产务必改成长随机串**） |
| `LITEQUERY_ENCRYPTION_KEY` | 自动生成 | Fernet 凭据加密主密钥（留空则在 `data/.fernet_key` 持久化一份；生产建议显式设置） |
| `LITEQUERY_DATA_DIR` | `backend/data` | 运行时数据目录（元数据库/向量/演示库） |
| `LITEQUERY_META_DB_PATH` | `{DATA_DIR}/litequery.db` | 元数据库路径 |
| `LITEQUERY_JWT_ALG` | `HS256` | JWT 算法 |
| `LITEQUERY_JWT_EXPIRE_MINUTES` | `10080`（7 天） | Token 有效期 |
| `LITEQUERY_ROW_LIMIT` | `1000` | 查询返回行数上限（防全表扫描） |
| `LITEQUERY_MAX_RETRY` | `3` | Agent 执行出错后纠错重试次数 |
| `LITEQUERY_QUERY_TIMEOUT_SECONDS` | `30` | 单条 SQL 执行超时 |
| `LITEQUERY_CORS_ORIGINS` | `http://localhost:5173,...` | 允许的前端跨域来源 |
| `LITEQUERY_ADMIN_USERNAME` | `admin` | 初始单用户账号 |
| `LITEQUERY_ADMIN_PASSWORD` | `admin123` | 初始密码（**生产务必改**） |
| `LITEQUERY_SEED_DEMO` | `true` | 首启是否播种演示数据 |
| `LITEQUERY_MOCK_MODEL` | `true` | `true`=用确定性 Mock 模型（离线）；`false`=调用真实模型 |
| `LITEQUERY_MODEL_BASE_URL` | `http://127.0.0.1:8000/v1` | OpenAI 兼容基址 |
| `LITEQUERY_MODEL_API_KEY` | `sk-no-key` | 模型 API Key |
| `LITEQUERY_MODEL_NAME` | `text2sql` | text2sql 模型名 |
| `LITEQUERY_EMBEDDING_NAME` | `text2sql-embedding` | embedding 模型名 |
| `LITEQUERY_EMBEDDING_DIM` | `384` | 向量维度（与 embedding 模型一致） |

> **优先级**：在「设置 → 模型配置」页注册的「默认且非 mock」模型，会**覆盖**上面的 `LITEQUERY_MOCK_MODEL`/`MODEL_*` 环境变量。推荐用界面管理，凭据会被 Fernet 加密入库。

---

## 🧭 使用指南

登录后（默认 admin/admin123），左侧导航：

1. **问数对话** — 选数据源 → 新对话 → 自然语言提问。Agent 流式输出步骤、SQL、数据、图表；可切换 图表/表格；侧栏历史会话。
2. **SQL 工作台** — Monaco 编辑器写 SQL → 执行/格式化/保存(Pin)/导出(CSV/JSON/Excel)；AI 辅助（解释/优化/方言转换）；左侧对象浏览树；右抽屉执行历史。
3. **数据源** — 新增 MySQL/PG/SQLite 连接（密码加密入库）→ 测试 → 浏览对象树 → 查看表结构。默认只读。
4. **语义治理** — 术语表 / 表关系 / 知识范围 / 指标库 / 字段注释（CRUD）；「向量检索」标签可重建索引 + 试语义检索。
5. **评测** — 维护评测用例（问题 + Gold SQL）→ 一键跑准确率，逐条对比 Gold/预测 SQL。
6. **设置** — 配置 AI 模型（text2sql / embedding，设默认即生效）+ 系统设置。

---

## 🔌 接入自有 text2sql 模型

默认用确定性 **Mock 模型**（离线、可复现）。接真实模型有两种方式：

**方式 A（推荐，界面）**：「设置 → 模型配置 → 新增」：
- 类型 `text2sql`，填 Base URL / API Key / 模型名，**开启「设为默认」**。
- 可再加一条 `embedding` 模型用于向量检索（可选）。
- 保存即生效（凭据 Fernet 加密入库）。

**方式 B（环境变量）**：编辑 `.env` → `LITEQUERY_MOCK_MODEL=false` + 填 `MODEL_BASE_URL` / `MODEL_API_KEY` / `MODEL_NAME`。

支持的模型服务（任何 OpenAI 兼容 `/v1/chat/completions`）：

| 提供方 | Base URL | 模型名示例 |
|---|---|---|
| 智谱 GLM（编程） | `https://open.bigmodel.cn/api/coding/paas/v4` | `glm-5.2`（注意有连字符） |
| 智谱 GLM（标准） | `https://open.bigmodel.cn/api/paas/v4` | `glm-4.6` / `embedding-3` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` |
| 本地 vLLM/TGI | `http://127.0.0.1:8000/v1` | 你微调的模型名 |

> 把你的轻量 text2sql 模型用 **vLLM / TGI / FastAPI** 暴露成 `/v1/chat/completions` 即可接入。

---

## 🗄️ 连接业务数据库

「数据源」页支持 **MySQL / PostgreSQL / SQLite**。安全策略：

- **默认只读**：SQLGate 用 sqlglot 解析，拦截 `INSERT/UPDATE/DELETE/DROP/ALTER/TRUNCATE` 等写操作（返回 403）。需要写操作时，编辑数据源关闭「只读模式」。
- **行数上限**：`LITEQUERY_ROW_LIMIT`（默认 1000）兜底，超出自动截断并标注。
- **凭据加密**：数据库密码用 Fernet 对称加密存入元数据库，主密钥走环境变量或 `data/.fernet_key`。
- **PostgreSQL** 额外在事务级加 `BEGIN READ ONLY`。

---

## 🧪 测试

```bash
make test          # 全量 pytest（SQLite 真机 + 单元 + API + Agent 端到端 + 评测）
```

**跨库真机测试**（可选，需本地有 MySQL/PG）：设置 DSN 环境变量后运行，否则相关用例自动 skip。

```bash
export LITEQUERY_TEST_MYSQL_DSN='user:pass@127.0.0.1:3306/yourdb'
export LITEQUERY_TEST_PG_DSN='user:pass@127.0.0.1:5432/yourdb'
cd backend && uv run pytest
```

参考结果（本机 SQLite + MySQL + PostgreSQL 全开）：**69 passed, 0 skipped**。

测试覆盖：SQLGate 只读拦截 / 行数上限 / 格式化 / 方言转换、Fernet 加密、bcrypt、Mock 模型相似度、三种方言连接/反射/执行/拦截、数据源/工作台/语义层/评测全部 API、Agent 端到端（含纠错重试）、SSE 问数、向量检索。

---

## 🏭 生产 / 单端口部署

```bash
make build         # 构建前端到 frontend/dist
make backend       # 后端启动，自动在 / 托管 frontend/dist
```

访问 <http://127.0.0.1:8000>（单端口，前后端同源）。

**生产环境务必**：
- 改 `LITEQUERY_SECRET_KEY`、`LITEQUERY_ADMIN_PASSWORD` 为强随机值
- 显式设置 `LITEQUERY_ENCRYPTION_KEY`（否则凭据密钥落在文件系统）
- `LITEQUERY_SEED_DEMO=false`（关掉演示播种）

---

## 🛠️ 用 uv 开发（速查）

本项目后端由 [uv](https://docs.astral.sh/uv/) 管理：

```bash
cd backend
uv sync                 # 按 uv.lock 精确还原环境（含 dev 依赖）
uv add <pkg>            # 加生产依赖（自动更新 pyproject.toml + uv.lock）
uv add --dev <pkg>      # 加开发依赖
uv remove <pkg>         # 移除
uv run pytest           # 在项目环境里跑（无需 activate）
uv run python -m litequery.seed.demo   # 跑种子脚本
uv run litequery        # 启动后端（= uvicorn litequery.main:app）
uvx ruff check .        # 临时跑一次性工具（类似 npx）
uv export --no-dev -o requirements.txt # 导出 pip 兼容依赖（Docker 用）
```

前端：`cd frontend && yarn dev`（热更新）/ `yarn build`。

---

## 🧯 故障排查

| 现象 | 原因 / 解决 |
|---|---|
| 登录提示密码错误 | 默认 admin/admin123；若改过 `.env` 的 `ADMIN_PASSWORD`，删 `data/litequery.db` 重新初始化 |
| 问数一直用 Mock | 检查「设置→模型配置」是否有「默认且非 mock」的 text2sql 模型；或 `.env` 的 `MOCK_MODEL=false` |
| `Did not recognize type 'vector'` 告警 | 连的 PG 库有 pgvector 列，SQLAlchemy 原生不识别——**无害**，反射降级为通用类型，不影响执行 |
| 模型调用超时 | GLM-5.2 等推理模型单次 7–10s 属正常；调大 `MODEL_TIMEOUT` 或换非推理模型 |
| MySQL/PG 连不上 | 确认服务在跑：`brew services start mysql` / `postgresql@17`；端口/账号/库名对齐 |
| 前端 5173 打不开 | 确认 `yarn dev` 在跑；或改用单端口 `make backend`（访问 :8000） |
| `passlib` 报错 | 本项目用 bcrypt 直连，**不应**出现；若你自行引入 passlib 注意它与 bcrypt 5.x 不兼容 |
| 端口 8000 被占 | `lsof -i:8000` 找进程 kill；或改 `litequery/main.py` 的端口 |

---

## ✅ 验收对照（计划文档 §11）

| 验收项 | 状态 | 验证 |
|---|---|---|
| 添加 MySQL/PG/SQLite 数据源并浏览对象树 | ✅ | SQLite+MySQL+PG 三库真机测试通过 |
| SQL 工作台：执行/结果/格式化/保存/导出 | ✅ | `test_sql_api.py` + 浏览器实测 |
| 问数：NL→SQL→结果→图表，SQL 默认可见 | ✅ | Agent SSE 流式，柱/饼/折线启发式 |
| 危险/写操作被拦截（只读默认） | ✅ | sqlglot SQLGate 返回 403 |
| Agent 出错自动纠错 | ✅ | 执行错误回喂重试 ≤ `MAX_RETRY` |
| 评测集 + 一键跑准确率 | ✅ | 演示集 6/6；真实 GLM-5.2 同样 6/6 |
| 单机一条命令起，无外部中间件 | ✅ | `./dev.sh`（仅 SQLite + 内置 Mock） |

---

## 📄 License

MIT
