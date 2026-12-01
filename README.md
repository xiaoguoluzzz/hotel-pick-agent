# 酒店优选智能体（HotelPick Agent）

> **一句话，选对酒店** —— 基于受控 ReAct 智能体编排、透明六维评分模型与同源云端/桌面双模架构的垂直领域酒店选店助手。

---

## 项目核心特性

* **工程化受控单智能体（Agent Harness v2.1）**：采用声明式 7 工具注册表（条件维护、漏斗检索与放宽代价测算、六维评分、酒店对比、长期记忆读写、反问/确认卡），内置**硬约束自检 + 回复正文事实核对**双重反幻觉护栏、防打转死循环熔断、`<user_memory>` 防提示词注入隔离与多模型网关容错（支持 DeepSeek / 通义千问 / Kimi / 智谱等 OpenAI 兼容接口）。
* **透明可解释的六维评分体系**：从**价格竞争力、综合评分、位置便利、设施匹配、点评情感、偏好匹配**六个维度量化排序，支持对话中自然语言动态调权（如“便宜一点”“离地铁更近”“换一批”）与独立评分实验台实时重排。
* **同源双模交付（云端体验站 + Windows 独立桌面端）**：
  * **云端 Web 版（`APP_MODE=server`）**：React 18 MPA 官网 + FastAPI + MySQL 8，支持邮箱账号注册登录、跨设备会话与偏好同步、每日 5 次防刷配额保护及管理后台。
  * **Windows 免安装桌面版（`APP_MODE=desktop`）**：基于 PyInstaller + 原生 WebView2 封装，本地 SQLite 零配置持久化，用户可填写自己的大模型 API Key（BYOK，仅存于本机，不限次数），并支持一键热同步云端扩充的酒店库。
* **真实客观快照数据**：内置 **6 城 75 家携程公开页 L1 实采快照**（北京、上海、杭州、成都、广州、天津），不涉及预订与支付，严格标注数据来源与采集时间。

---

## 系统总体架构

```mermaid
flowchart LR
    subgraph Frontend["前端交付层 (官网/)"]
        Site["产品官网 & 在线体验<br/>React 18 MPA / Vite 5"]
        DeskUI["桌面纯净工作台<br/>desktop.html"]
    end

    subgraph Backend["同源双模后端 (backend/)"]
        Server["云端模式 APP_MODE=server<br/>Nginx 反代 + 账号 + 每日配额"]
        DeskApp["桌面模式 APP_MODE=desktop<br/>WebView2 + BYOK + 本地 SQLite"]
        Agent["Agent Harness v2.1<br/>7 工具 + 双重反幻觉 + 多模型网关"]
    end

    subgraph Data["数据与构建 (scripts/)"]
        MySQL["MySQL 8 (云端生产库)"]
        SQLite["SQLite (桌面/测试库)"]
        Pkg["一键打包脚本<br/>package_desktop.py"]
    end

    Site -->|HTTPS/HTTP /api/*| Server --> Agent --> MySQL
    DeskUI -->|127.0.0.1 /api/*| DeskApp --> Agent --> SQLite
    DeskApp -.->|一键热同步 /api/hotels/catalog| Server
    Pkg -.->|构建校验| DeskApp
```

---

## 仓库目录导航

| 目录 / 文件 | 说明 |
| :--- | :--- |
| [backend/](backend/README.md) | FastAPI 后端源码、智能体核心、六维评分引擎、合规采集器与 29 项自动化测试 |
| [官网/](官网/README.md) | React 18 + Vite 5 多页面产品官网、在线对话体验、评分实验台、账号页与桌面工作台前端 |
| [scripts/package_desktop.py](scripts/package_desktop.py) | Windows 免安装独立桌面端一键打包脚本（含品牌图标生成、PyInstaller 打包与双阶段真机冒烟验证） |
| [docs/](docs/README.md) | 统一文档中心：产品路线图（[ROADMAP](docs/pm/ROADMAP.md)）、迭代看板（[SPRINT_BACKLOG](docs/pm/SPRINT_BACKLOG.md)）、发布规范（[RELEASE_CHECKLIST](docs/pm/RELEASE_CHECKLIST.md)）与技术设计规格（[superpowers/](docs/superpowers/)） |
| [docs/ops/部署手册.md](docs/ops/部署手册.md) | 云服务器（Ubuntu 22.04 + MySQL 8 + Nginx + systemd）全流程部署与排错手册 |
| [CHANGELOG.md](CHANGELOG.md) | 产品版本变更日志（记录各版本新增特性、架构演进与修复） |

---

## 快速开发与验证

### 1. 启动后端并运行全部测试（Python 3.10+）

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# 运行全部 29 项后端自动化测试（含 Agent Harness 回归、桌面双模与配额防绕过）
.\.venv\Scripts\pytest.exe -q

# 复制环境变量模板并启动后端服务（默认端口 8000）
copy .env.example .env
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. 启动前端官网（Node.js 18+）

```powershell
cd 官网
npm install
npm run dev       # 默认 http://localhost:5173，/api 自动代理至 127.0.0.1:8000
npm run build     # 构建生产静态产物至 官网/dist/
```

### 3. 一键构建 Windows 独立桌面版

```powershell
# 需确保当前 Python（或 PYINSTALLER_PYTHON）已安装 backend/requirements-dev.txt
python scripts/package_desktop.py
```

---

## 配置管理与安全边界

* **版本控制规范**：构建产物（`官网/dist/`、`*.zip`、`.build_desktop/`）、本地虚拟环境（`.venv/`、`node_modules/`）、敏感配置（`.env`、`llm_config.json`）与临时数据库文件均已通过根目录 `.gitignore` 严格隔离，不纳入 Git 源码树。
* **安全边界**：桌面版本地接口仅在 `APP_MODE=desktop` 挂载且绑定 `127.0.0.1`；用户在桌面版填写的大模型 API Key 仅存储在用户本机 `data/llm_config.json`，不会上传至云端服务器。
* **业务边界**：当前版本定位为选店决策辅助智能体，基于公开客观快照提供透明推荐与对比，**不涉及真实下单预订与资金支付**。
