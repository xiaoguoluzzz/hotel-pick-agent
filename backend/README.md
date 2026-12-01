# 酒店优选智能体 · 后端服务（v0.2.0）

同源双模 FastAPI 后端，同一套代码支撑两种运行形态：

- **云端多租户模式（`APP_MODE=server`）**：配合 Nginx + MySQL 8 部署在线体验站，提供 SSE 流式对话推荐、邮箱注册登录与跨设备会话/偏好同步、按北京时间自然日 +（IP / 账号）双维度每日免费额度保护、公开只读酒店目录同步接口，以及留言与管理后台。
- **独立桌面模式（`APP_MODE=desktop`）**：配合 `desktop_main.py` 与 PyInstaller / pywebview 打包为 Windows 原生桌面客户端，自动切换本地 SQLite 零配置落盘、挂载 `/api/desktop/*` 本地管理接口（仅监听 `127.0.0.1`），支持用户自带任意 OpenAI 兼容大模型 API Key（BYOK，不限次数）并一键从云端增量同步最新酒店库。

## 技术栈

- **Web 与协议**：FastAPI 0.115+ · Uvicorn · Pydantic v2 / pydantic-settings · Server-Sent Events (SSE)
- **数据层**：SQLAlchemy 2.x · MySQL 8（PyMySQL，云端） / SQLite（本地测试与桌面端）
- **智能体与网关**：自研声明式 ReAct 智能体编排（Agent Harness v2.1）· 统一 OpenAI 兼容客户端（httpx，支持 DeepSeek / 通义千问 / Kimi / 智谱等，无 Key 时自动降级规则引擎）
- **安全与测试**：标准库 `scrypt` 随机盐密码哈希 · HMAC-SHA256 作用域隔离 Token · pytest（29 项自动化测试）

---

## 系统架构

```mermaid
flowchart TB
    subgraph Clients["双形态客户端"]
        Web["官网前端 (React MPA + Nginx)"]
        Desktop["Windows 桌面端 (WebView2 + desktop.html)"]
    end

    subgraph App["FastAPI 应用工厂 create_app(app_mode)"]
        API["API 路由层<br/>chat / auth / hotels / messages / desktop*"]
        Quota["配额与安全层<br/>scrypt + HMAC Token + DailyQuota"]
        Agent["智能体引擎 Agent v2.1<br/>7 工具注册表 + 双重反幻觉自检 + 熔断"]
        Rules["规则降级管线<br/>llm.parse + recommend"]
        Scoring["六维评分引擎<br/>scoring.py"]
        Gateway["统一 LLM 网关<br/>重试 / 8k 裁剪 / 流式取消"]
    end

    subgraph Storage["持久化与外部服务"]
        DB["MySQL 8 (server) / SQLite (desktop)<br/>7 张核心数据表"]
        LLM["OpenAI 兼容大模型 API<br/>DeepSeek / Qwen / Kimi / 智谱"]
        Collector["合规采集器 CLI<br/>app/collector (携程公开页快照)"]
    end

    Web -->|/api/*| API
    Desktop -->|127.0.0.1 /api/*| API
    API --> Quota
    API --> Agent
    API -.->|无 Key 或首轮异常降级| Rules
    Agent --> Scoring
    Rules --> Scoring
    Agent --> Gateway --> LLM
    API --> DB
    Agent --> DB
    Collector -->|L1 快照导入| DB
```

---

## 目录结构

```text
backend/
├── app/
│   ├── main.py                  # FastAPI 应用工厂：双模挂载、GZip/CORS、自动建表/迁移/种子
│   ├── api/
│   │   ├── deps.py              # 用户鉴权依赖（可选/强制 Bearer Token + token_version 校验）
│   │   ├── routes_chat.py       # 健康检查、配额、对话(/chat & /chat/stream)、会话历史、匿名偏好
│   │   ├── routes_auth.py       # 邮箱注册、登录、资料/偏好、改密、注销
│   │   ├── routes_hotels.py     # 公开酒店库元数据与目录热同步接口（server 模式限流）
│   │   ├── routes_desktop.py    # 桌面端专属本地接口（仅 APP_MODE=desktop 挂载）
│   │   └── routes_messages.py   # 联系我们留言（蜜罐防刷）+ 管理员后台接口
│   ├── core/
│   │   ├── config.py            # 环境变量配置（pydantic-settings，支持双模与多厂商兼容）
│   │   ├── paths.py             # PyInstaller 打包态只读资源目录与用户可写数据目录隔离
│   │   └── security.py          # scrypt 密码哈希、HMAC-SHA256 Token（user/admin 作用域隔离）
│   ├── db/
│   │   ├── base.py              # SQLAlchemy ORM 声明基类
│   │   ├── session.py           # 动态引擎初始化与每请求 Session 依赖
│   │   ├── migrate.py           # 幂等增量列迁移（ensure_schema）
│   │   └── seed.py              # 酒店快照种子导入与幂等 upsert
│   ├── models/                  # 7 张核心数据表 ORM 模型
│   │   ├── user.py              #   users：注册用户、跨设备长期偏好、token_version
│   │   ├── chat.py              #   sessions（会话+槽位+权重）与 messages（消息+trace）
│   │   ├── hotel.py             #   hotels：酒店快照（含来源分级与实采链接）
│   │   ├── profile.py           #   client_profiles：匿名端/桌面端长期偏好
│   │   ├── quota.py             #   daily_quotas：云端按日防刷配额统计
│   │   └── contact.py           #   contact_messages：官网联系留言
│   ├── schemas/                 # Pydantic v2 请求与响应契约（auth / chat / contact）
│   ├── services/
│   │   ├── agent.py             # 智能体核心 v2.1（7 工具注册表、双重自检、防打转、长期记忆）
│   │   ├── llm_client.py        # 统一大模型客户端（指数退避重试、上下文窗口裁剪、指标统计）
│   │   ├── llm_config.py        # 双模多厂商 LLM 配置解析、URL 归一化与密钥脱敏
│   │   ├── llm.py               # 规则/大模型兜底意图解析器（动态识别库内城市）
│   │   ├── scoring.py           # 六维评分引擎与推荐理由生成
│   │   ├── recommend.py         # 规则模式候选筛选与快捷调整（便宜/近地铁/换一批）
│   │   └── quota.py             # 真实客户端 IP 提取与每日双维度配额校验/原子扣减
│   ├── collector/               # 携程公开详情页合规低频采集器与入库 CLI
│   └── data/
│       └── hotels.json          # 内置 6 城 75 家携程 L1 实采快照（京/沪/杭/蓉/穗/津）
├── tests/
│   ├── test_smoke.py            # 核心接口、会话、管理后台与采集导入冒烟测试
│   ├── test_agent_harness.py    # 智能体 Harness 13 项边界与反幻觉专项回归测试
│   └── test_desktop_and_quota.py# 桌面模式、BYOK 配置、云端热同步与每日 5 次防绕过测试
├── deploy/
│   └── hotelpick-backend.service# Linux systemd 服务模板
├── desktop_main.py              # Windows 桌面端启动入口（本地 Uvicorn + 原生 WebView2 窗口）
├── docker-compose.yml           # 本地开发用 MySQL 8 容器编排
├── pyproject.toml               # pytest 配置（pythonpath 与独立临时目录）
├── requirements.txt             # 生产运行依赖
├── requirements-dev.txt         # 开发、测试与桌面端打包依赖
├── .env.example                 # 完整环境变量模板
└── seeds.example.txt            # 酒店采集器种子文件示例
```

---

## 智能体核心架构（Agent Harness v2.1）

配置大模型 API Key 后，`/api/chat` 与 `/api/chat/stream`（SSE 流式推送）运行自研受控 ReAct 智能体（[app/services/agent.py](app/services/agent.py)）：

1. **7 项声明式注册工具 + 严格参数校验**：
   - `update_conditions`：维护城市/商圈/日期/人数/预算/必选设施与权重重置（切换城市自动清理旧商圈与定制权重防粘滞）
   - `search_hotels`：逐级漏斗筛选；候选不足 3 家时不擅自放宽，而是返回 `relax_options` 量化每种放宽方案的候选增量，由模型自主权衡
   - `rank_hotels`：执行六维评分（设施匹配按必选项覆盖率实算，偏好匹配按长期记忆实算）并返回 Top 3
   - `compare_hotels`：并排调取 2～3 家酒店客观字段用于对比问答
   - `remember_preference` / `forget_preference`：跨会话长期记忆读写闭环，带白名单字段清洗与 `<user_memory>` 防提示词注入隔离
   - `ask_user`：缺少关键条件或需澄清时输出带选项的提问卡/条件确认卡
2. **双重系统级反幻觉自检**：
   - `check_constraints`：逐家核验推荐结果是否满足预算、区域、必选设施，结果挂载到推荐卡片
   - `check_reply_grounding`：核对回复正文中的酒店名、价格与 5 分制评分是否与工具真实返回一致；若偏差先打回自我修正，二次修正仍失真则触发 `_build_grounded_fallback_reply` 零幻觉兜底
3. **韧性护栏与可观测性**：
   - 基于 `(tool_name, canonical_args, state.revision)` 拦截原地重复调用死循环；步数达上限（`AGENT_MAX_STEPS`，默认 8）强制 `allow_tools=False` 收尾
   - 统一客户端（[llm_client.py](app/services/llm_client.py)）支持 429/5xx 指数退避重试、8k/16k/32k 上下文窗口保护性裁剪（不拆散当前轮 `tool_calls` 链）、SSE 空闲心跳（`: ping`）与客户端断连即时中止（`cancel_event`，断连不扣配额）
   - 首轮调用失败自动回退规则模式；中途故障保留已检索成果优雅收尾；每步耗时与 Token 用量记录至 `messages.parsed`

---

## 数据模型（7 张表）

| 表名 | ORM 模型 | 核心职责 |
| :--- | :--- | :--- |
| `users` | `User` | 注册用户账号（邮箱、`scrypt` 密码哈希、昵称、跨设备长期偏好 `prefs`、`token_version`） |
| `sessions` | `ChatSession` | 对话主线（关联可选 `user_id`、会话标题、累计槽位 `slots`、六维 `weights`、换一批偏移） |
| `messages` | `ChatMessage` | 对话消息明细（`user`/`assistant`、正文、`parsed` JSON 含推荐结果与 `agent_trace`） |
| `hotels` | `HotelSnapshot` | 酒店快照（当前预置 **6 城 75 家携程 L1 实采快照**：北京 13 / 上海 13 / 杭州 13 / 成都 13 / 广州 12 / 天津 11） |
| `client_profiles` | `ClientProfile` | 匿名浏览器端与桌面端（`desktop-local`）的跨会话长期偏好记忆 |
| `daily_quotas` | `DailyQuota` | 云端按北京时间自然日 + `ip:`/`user:` 双维度对话额度计数 |
| `contact_messages` | `ContactMessage` | 官网「联系我们」访客留言与已读状态 |

> 启动时 `lifespan` 自动执行 `Base.metadata.create_all`、幂等增量列迁移 `ensure_schema` 以及空表种子导入 `seed_hotels`（零损升级已有数据库）。

---

## 接口一览

### 对话、会话与配额（`routes_chat.py`）

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/health` | 健康检查（含数据库连通性校验） |
| `GET` | `/api/quota` | 查询当日免费体验额度与桌面版下载地址（`desktop` 模式返回未启用） |
| `POST` | `/api/chat` | 同步对话接口（智能体 / 规则降级双模式） |
| `POST` | `/api/chat/stream` | SSE 流式对话接口（推送思考步骤、工具调用、自检、文本增量与心跳） |
| `GET` | `/api/sessions` | 获取当前登录用户的历史会话列表 |
| `GET` | `/api/sessions/{session_id}/messages` | 查询指定会话的完整消息记录 |
| `DELETE` | `/api/sessions/{session_id}` | 删除当前登录用户的指定历史会话 |
| `GET` / `DELETE` | `/api/profile/{client_id}` | 查看或一键清空匿名端长期偏好 |

### 用户账号（`routes_auth.py`）

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `POST` | `/api/auth/register` | 邮箱注册（自动温和合并匿名浏览器偏好） |
| `POST` | `/api/auth/login` | 邮箱密码登录，签发 `scope=user` HMAC Token |
| `GET` / `PATCH` | `/api/auth/me` | 获取或更新当前用户昵称与长期偏好 |
| `POST` | `/api/auth/password` | 修改密码（自增 `token_version` 使旧 Token 立即失效） |
| `DELETE` | `/api/auth/account` | 校验密码后永久注销账号并级联清理会话 |

### 酒店库公开同步与管理（`routes_hotels.py` & `routes_messages.py`）

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/hotels/meta` | 返回酒店库总量、覆盖城市与最新采集日期 |
| `GET` | `/api/hotels/catalog` | 返回全量酒店客观快照供桌面端一键同步（`server` 模式单 IP 限流） |
| `POST` | `/api/messages` | 提交官网留言（内置蜜罐字段防机器人） |
| `POST` | `/api/admin/login` | 管理后台登录（签发 `scope=admin` Token） |
| `GET` / `PATCH` / `DELETE` | `/api/admin/messages[/{id}]` | 留言列表查询、标记已读/未读、删除 |

### 桌面独立版专属本地接口（`routes_desktop.py`，仅 `APP_MODE=desktop` 挂载）

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/desktop/status` | 获取本机 API 配置状态（密钥脱敏）、本地酒店规模与偏好 |
| `PUT` | `/api/desktop/llm-config` | 保存本机多厂商 API Key / Base URL / Model 至 `data/llm_config.json` |
| `POST` | `/api/desktop/test-llm` | 极简连通性探测，返回延迟与精确错误原因 |
| `POST` | `/api/desktop/sync-hotels` | 从云端拉取 `/api/hotels/catalog` 并幂等 `upsert` 至本地 SQLite |
| `PUT` | `/api/desktop/prefs` | 更新或清空本机长期偏好 |
| `GET` / `DELETE` | `/api/desktop/sessions[/{id}]` | 本机免登录历史会话管理 |
| `POST` | `/api/desktop/open-external` | 在系统默认浏览器安全打开外部 `http/https` 酒店来源页 |

---

## 快速开始

### 1. 环境准备与依赖安装（Python 3.10+）

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 仅运行服务：
pip install -r requirements.txt

# 开发、跑自动化测试或打包桌面版（推荐）：
pip install -r requirements-dev.txt
```

### 2. 运行全部自动化测试（不依赖 MySQL）

已在 `pyproject.toml` 中配置好 `pythonpath` 与独立临时目录，在 `backend/` 下直接执行即可跑通全部 **29 项测试**：

```powershell
.\.venv\Scripts\pytest.exe -q
# 或
.\.venv\Scripts\python.exe -m pytest -q
```

### 3. 启动云端开发模式（`APP_MODE=server`）

```powershell
# 启动本地 MySQL 8（可选，也可改 .env 使用 SQLite）
docker compose up -d

# 复制环境变量模板并按需填写 LLM Key 与管理口令
copy .env.example .env

# 启动服务（默认 http://127.0.0.1:8000，接口文档 /docs）
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 4. 启动本地桌面调试模式（`APP_MODE=desktop`）

无需安装 MySQL，自动在 `backend/data/hotelpick.db` 初始化 SQLite 并挂载 `/api/desktop/*`：

```powershell
$env:APP_MODE="desktop"
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

---

## 真实数据采集（携程公开页快照 CLI）

`app/collector/` 提供低频合规采集器，用于把携程公开详情页客观字段解析为快照并增量导入 `hotels` 表（只采名称、区域、评分、点评数、设施、地铁距离与 Trip.com 起价，**不采点评正文与版权图片**，遵循最长匹配 `robots.txt` 与 4～7 秒间隔限速）：

```bash
# 1) 采集快照（种子格式参考 seeds.example.txt）
python -m app.collector.cli collect -i seeds.txt -o snapshots/hangzhou.json

# 2) 导入数据库（--replace-city 会替换该城市旧快照）
python -m app.collector.cli import snapshots/hangzhou.json --replace-city
```

---

## 生产部署与演进规划

* 完整 Ubuntu + MySQL 8 + Nginx + systemd 云端部署流程见 [docs/ops/部署手册.md](../docs/ops/部署手册.md)。
* Windows 免安装独立桌面端构建见根目录 [scripts/package_desktop.py](../scripts/package_desktop.py)。
* **后续工程演进项**：引入 Alembic 管理正式数据库迁移、配置 HTTPS 域名证书与登录接口防暴破限流、补充真实大模型端到端评测基准（Agent Eval）及地图 POI 坐标测距工具。
