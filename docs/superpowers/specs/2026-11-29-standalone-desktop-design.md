# 桌面独立版（自带 API）与官网体验限流设计规格说明

- **日期**：2026-11-29
- **状态**：已对齐设计（待审阅确认后进入实施计划）
- **范围**：
  1. 同源双模后端（`APP_MODE=server | desktop`，SQLite 零配置落盘、多模型 BYOK 配置与连通性校验、公开酒店库热同步、官网每日 5 次防刷限流）；
  2. 桌面纯净单页工作台（`desktop.html`，免登录本地历史会话、可视化 API 设置弹窗、一键同步云端扩充酒店库、本机长期偏好管理）；
  3. Windows 免安装绿色包构建（PyInstaller 打包 `酒店优选智能体.exe` + 预置线上实采酒店数据 + 自动拉起浏览器）；
  4. 官网下载分发与超额引导改造，并全量部署上线至 `121.40.53.43`。

---

## 1. 核心产品目标与约束

1. **职责清晰切分**：
   - **官网在线版（`APP_MODE=server`）**：使用站长服务器自配的大模型 API Key，定位为「零门槛在线体验 + 跨设备账号同步」；无论是否登录，统一执行 **每人每日 5 次** 对话上限，保护站长 API 余额。
   - **Windows 桌面独立版（`APP_MODE=desktop`）**：面向普通非技术用户，下载解压后双击 `酒店优选智能体.exe` 直接在系统浏览器打开纯净工作台；用户在界面弹窗中填入**自己的大模型 API Key**（仅保存在用户本机），**不限对话次数**，且完全不消耗站长 API 额度。
2. **酒店数据可持续扩充与热同步**：
   - 桌面版出厂内置当前线上全部实采酒店快照（开箱即用）；
   - 站长后续在云服务器 MySQL `hotels` 表扩充新城市或新酒店后，所有桌面版用户无需重下安装包，点击顶栏「同步酒店库」即可通过只读公开接口一键增量同步到本地 SQLite，智能体自动识别新城市。
3. **安全硬边界**：
   - 云端 `server` 模式**绝不暴露**任何读取或修改服务器 API Key 的接口（`/api/desktop/*` 路由仅在 `APP_MODE=desktop` 时挂载，且桌面进程仅监听 `127.0.0.1` 回环地址）。
   - 用户在桌面版填写的 API Key 仅存储于用户电脑本地 `data/llm_config.json`，不向站长服务器发送任何请求。

---

## 2. 同源双模后端设计

### 2.1 运行模式与路径解析（`backend/app/core/config.py` & `paths.py`）

- 新增配置项：
  - `app_mode: Literal["server", "desktop"] = "server"`
  - `daily_free_chat_limit: int = 5`（仅 `server` 模式生效）
  - `catalog_sync_base_url: str = "http://121.40.53.43"`（桌面端默认云端酒店库同步源）
  - 通用模型环境变量（向后兼容原 `DEEPSEEK_*`）：`llm_api_key`、`llm_base_url`、`llm_model`
- **PyInstaller 路径分离**（`backend/app/core/paths.py`）：
  - **只读内置资源目录**（`bundle_dir()`）：打包态读取 `Path(sys._MEIPASS)`，源码态读取 `backend/` 根目录；用于加载内置初始酒店快照 `app/data/hotels.json` 与编译好的桌面前端静态资源 `app/desktop_static/`。
  - **用户可写数据目录**（`user_data_dir()`）：打包态固定为 `Path(sys.executable).resolve().parent / "data"`，源码桌面态为 `backend/data/`；用于存放 `hotelpick.db`（SQLite）与 `llm_config.json`。保证关闭程序不丢数据，覆盖升级 `.exe` 时保留历史对话、偏好与 API 配置。

### 2.2 多厂商大模型配置管理（`backend/app/services/llm_config.py`）

- 统一提供 `get_active_llm_config() -> Optional[LLMConfig]`，供 `agent.py` 与 `llm.py` 调用：
  - `server` 模式：读取 `.env` 中的 `LLM_API_KEY || DEEPSEEK_API_KEY`、`LLM_BASE_URL || DEEPSEEK_BASE_URL`、`LLM_MODEL || DEEPSEEK_MODEL`。
  - `desktop` 模式：优先读取 `user_data_dir() / "llm_config.json"`，结构为：
    ```json
    {
      "provider": "deepseek",
      "api_key": "sk-...",
      "base_url": "https://api.deepseek.com",
      "model": "deepseek-chat"
    }
    ```
- **URL 容错归一化**：自动去除末尾多余的 `/` 或用户误粘贴的 `/chat/completions` 后缀，拼接标准 `{base_url}/chat/completions`。
- **桌面端未配 Key 行为**：在 `desktop` 模式下若 `api_key` 为空，调用 `/api/chat` 或 `/api/chat/stream` 时直接返回 `HTTP 400`（`detail="请先点击右上角「API 设置」配置你的大模型 API Key"`），前端自动弹出 API 配置窗口，避免误入无模型的静态规则降级造成困惑。

### 2.3 桌面端专属本地接口（`backend/app/api/routes_desktop.py`，仅 `APP_MODE=desktop` 挂载）

| 方法与路径 | 说明 |
| --- | --- |
| `GET /api/desktop/status` | 返回桌面版运行状态：是否已配 API Key、当前 `provider` / `base_url` / `model` / 脱敏 `api_key_masked`、本地酒店总数 `hotel_count`、覆盖城市列表 `cities`、本机长期偏好 `prefs` |
| `PUT /api/desktop/llm-config` | 保存 `{provider, api_key, base_url, model}` 到本机 `data/llm_config.json`（若 `api_key` 留空且本地已有配置，则保留原 `api_key` 仅改模型/地址） |
| `POST /api/desktop/test-llm` | 使用传入的 `{api_key?, base_url, model}` 发送一条极简 `max_tokens=8` 连通性探测请求，返回 `{ok: true, latency_ms}` 或具体错误原因（如 `401 API Key 无效`、`402 余额不足`、`连接超时`） |
| `POST /api/desktop/sync-hotels` | 请求云端 `{sync_url}/api/hotels/catalog`，按 `HotelSnapshot.id` 执行幂等 `upsert`（存在则更新价格/评分/区域/设施，不存在则插入），返回 `{added, updated, total, cities}` |
| `PUT /api/desktop/prefs` | 更新或清空桌面本机长期偏好（存入 `ClientProfile(client_id="desktop-local")`） |
| `GET /api/desktop/sessions` | 获取本机全部历史会话列表（按更新时间倒序，最多 100 条） |
| `DELETE /api/desktop/sessions/{id}` | 删除本机指定历史会话 |

> 在 `desktop` 模式下，`/api/chat` 与 `/api/chat/stream` 默认绑定固定本机标识 `client_id="desktop-local"`，所有新会话均可直接通过 `/api/desktop/sessions` 与 `/api/sessions/{id}/messages` 查看与恢复，无需注册账号。

### 2.4 云端公开酒店库同步接口（`backend/app/api/routes_hotels.py`，双模式可读）

| 方法与路径 | 说明 |
| --- | --- |
| `GET /api/hotels/meta` | 返回 `{total, cities, latest_collected_at}`，供桌面版启动时轻量比对云端是否有新增酒店或新城市 |
| `GET /api/hotels/catalog` | 返回 `{total, cities, latest_collected_at, hotels: [...]}`（输出 `HotelSnapshot` 全部公开客观字段，开启 FastAPI `GZipMiddleware` 压缩；`server` 模式下内置内存滑动窗口限流：单 IP 每分钟最多 6 次，防恶意高频抓取） |

- **智能体动态城市感知**：`agent.py` 已通过 `select(HotelSnapshot.city).distinct()` 动态读取数据库城市；同步更新 `llm.py` 规则兜底模块动态合并数据库中的城市名，确保站长未来导入任意新城市（如深圳、南京、西安、三亚等）后，智能体与兜底模块均零代码改动即时支持。

### 2.5 官网每日 5 次配额保护（`backend/app/models/quota.py` & `services/quota.py`）

- **数据表 `daily_quotas`**（由 `Base.metadata.create_all` 自动建表）：
  | 字段 | 类型 | 说明 |
  | --- | --- | --- |
  | `quota_date` | `String(10)`，联合主键 | 北京时间（`UTC+8`）日期字符串 `YYYY-MM-DD` |
  | `scope_key` | `String(80)`，联合主键 | 统计键：`ip:<真实IP>` 或 `user:<user_id>` |
  | `used_count` | `Integer`，默认 `0` | 当日已成功完成的对话轮数 |
  | `updated_at` | `DateTime` | 更新时间 |
- **真实客户端 IP 提取**：
  - 仅当直接连接方为本机回环（`127.0.0.1` / `::1`，即本机 Nginx 反代）时读取 `X-Real-IP` 或 `X-Forwarded-For` 首段，防止外部伪造请求头绕过限流；同时在生产 Nginx `/api/` 反代块确保配置 `proxy_set_header X-Real-IP $remote_addr;`。
- **双维度防绕过校验与扣减规则**（仅 `APP_MODE=server` 生效）：
  1. 请求进入 `/api/chat` 或 `/api/chat/stream` 时，先查询当日 `ip:<ip>` 与（若已登录）`user:<user_id>` 的 `used_count`，取较大值 `used`。
  2. 若 `used >= 5`：**不调用大模型**，立即返回 `HTTP 429`：
     ```json
     {
       "detail": "今日在线免费体验额度（5 次/天）已用完。欢迎免费下载 Windows 桌面独立版，填入自己的大模型 API Key 即可不限次数使用。",
       "code": "QUOTA_EXCEEDED",
       "limit": 5,
       "used": 5,
       "download_url": "/downloads/HotelPick-Desktop-Win64.zip"
     }
     ```
  3. 对话执行成功后，对 `ip:<ip>` 及（若已登录）`user:<user_id>` 的 `used_count` 原子 `+1`（执行异常失败不扣次数）。
- **配额查询接口 `GET /api/quota`**：
  - `server` 模式返回 `{enabled: true, limit: 5, used, remaining: max(0, 5 - used), download_url: "/downloads/HotelPick-Desktop-Win64.zip"}`
  - `desktop` 模式返回 `{enabled: false, limit: null, used: 0, remaining: null, download_url: null}`

---

## 3. 前端双端界面设计

### 3.1 独立桌面版前端（`官网/desktop.html` + `src/entries/desktop.jsx` + `src/pages/DesktopApp.jsx`）

- 复用现有企业级视觉体系（`tokens.css` + `components.css` + `pages.css`）与核心 `DemoChat.jsx` / `RecommendCard.jsx` 组件，但**不包含**官网 `Navbar`、`Footer`、宣传页与账号登录逻辑：
  1. **专属紧凑顶栏（`DesktopHeader`）**：
     - 左侧：Logo + `酒店优选智能体 · 桌面版` + 当前模型胶囊（如 `● DeepSeek · deepseek-chat` 或 `⚠ 未配置 API`）
     - 右侧操作组：
       - **「同步酒店库」按钮**：展示当前本地库规模（如 `6 城 · 180 家`）；启动时后台请求云端 `/api/hotels/meta`，若云端 `total` 大于本地或有新城市，显示醒目绿点 `可更新`，点击即完成增量同步并弹出结果提示。
       - **「长期偏好」按钮**：打开轻量偏好抽屉/弹窗（设施标签、近地铁、常用预算、备注，一键保存或清空）。
       - **「API 设置」主按钮**：打开可视化大模型配置弹窗。
  2. **可视化 API 设置弹窗（`ApiConfigModal`）**：
     - 厂商快捷切换卡：`DeepSeek（推荐）`、`通义千问`、`Kimi`、`智谱 GLM`、`OpenAI / 自定义`（切换自动填入对应 `Base URL` 与默认 `Model`，用户也可手改）。
     - 输入框：`API Key`（密码框，支持显示/隐藏切换，带各平台获取 Key 的简短指引）、`API Base URL`、`模型名称（Model）`。
     - 底部按钮：**「测试连接并保存」**（展示响应耗时 `✓ 连接成功（420ms），已保存至本机` 或明确报错原因）。
     - 首次启动若 `has_api_key == false`，自动弹出该窗口引导完成配置。
  3. **主体工作区**：
     - 左侧栏：本机「我的历史会话」（`+ 新建对话`、点击回放完整推荐卡、单条删除）。
     - 右侧主区：`DemoChat` 纯净模式（无任何示例消息、无「试试」词条、无次数限制）。

### 3.2 官网在线版改造（`Home.jsx`、`Navbar.jsx`、`Demo.jsx`、`DemoChat.jsx`）

1. **下载入口布局**：
   - `Navbar.jsx`：主导航或右侧按钮旁提供简洁的 `桌面版下载` 链接/按钮。
   - `Home.jsx`：首屏按钮组新增 `下载 Windows 桌面版`（标注 `免安装 · 自带 API 不限次`）。
   - `Demo.jsx`：左侧栏底部增加紧凑的「桌面独立版」下载卡（说明：在线体验每日 5 次，下载桌面版填自己的 API Key 可无限畅用）。
2. **剩余额度显示与 `429` 超额引导卡**：
   - `DemoChat.jsx` 顶栏实时展示 `今日体验：剩余 X / 5 次` 标签，每次对话完成后自动刷新剩余次数。
   - 当收到 `HTTP 429`（`QUOTA_EXCEEDED`）时，在对话流中插入专属引导卡片：清晰告知今日 5 次在线额度已用完，并提供醒目的绿色主按钮 **「免费下载 Windows 桌面版（.zip）」**。

---

## 4. Windows 免安装绿色包构建与启动器

### 4.1 桌面启动器（`backend/desktop_main.py`）

1. 设置环境变量 `APP_MODE=desktop`，初始化 `user_data_dir()`（`<exe同级目录>/data`），自动设置 `DATABASE_URL=sqlite:///<exe同级目录>/data/hotelpick.db`。
2. 选择空闲本地端口（从 `18765` 起探测至 `18795`），避免与用户电脑其他软件端口冲突。
3. 在后台线程监听服务就绪（轮询 `http://127.0.0.1:{port}/api/health` 成功后），自动调用 `webbrowser.open(f"http://127.0.0.1:{port}/")` 拉起系统默认浏览器。
4. 控制台打印清爽的中文状态提示面板（本机运行地址、数据存放目录、「请勿关闭此窗口，关闭即退出智能体服务」），异常崩溃时保留错误信息方便排查。

### 4.2 打包流水线（`scripts/build_desktop.ps1` / Python 构建脚本）

1. 从线上服务器 `121.40.53.43` 导出当前最新 MySQL `hotels` 全量实采快照，更新至 `backend/app/data/hotels.json` 作为桌面版出厂种子数据。
2. 构建前端产物，将 `desktop.html` 及所需静态资源提取到 `backend/app/desktop_static/`。
3. 使用本机 `PyInstaller`（`--onedir --contents-directory _internal --name 酒店优选智能体`）打包 `desktop_main.py`，将内置依赖收纳进 `_internal/` 子目录，保持外层目录整洁且实现 `< 1 秒` 秒开启动。
4. 自动生成中文 `使用说明.txt`，打包为标准 POSIX 路径压缩包 `HotelPick-Desktop-Win64.zip`。

---

## 5. 测试与上线验收标准

1. **后端自动化测试（`pytest`）**：
   - `test_daily_quota_enforced_for_guest_and_user`：验证 `server` 模式下第 1~5 次正常返回、第 6 次返回 `429` 且即使登录/登出切换同 IP 仍无法绕过；验证 `desktop` 模式下超过 5 次依然正常放行。
   - `test_hotel_catalog_and_incremental_sync`：模拟云端库起初有 6 城，随后云端新增第 7 座城市（如「深圳」）及价格变更，验证桌面端调用 `/api/desktop/sync-hotels` 后本地 SQLite 完整同步新城市与更新数据，且智能体上下文包含新城市。
   - `test_desktop_llm_config_and_sessions`：验证本地 `llm_config.json` 保存、密钥脱敏回显、URL 归一化与桌面本地会话列表增删查。
2. **本机 `.exe` 实测验收**：
   - 在本机真实运行打包产出的 `酒店优选智能体.exe`，验证自动建库灌入实采酒店、静态首页 `200`、API 配置弹窗交互与酒店同步接口全部畅通。
3. **线上全栈部署与验收（`121.40.53.43`）**：
   - 部署更新后的后端、前端与 `/downloads/HotelPick-Desktop-Win64.zip`；
   - 验证 `/api/quota`、`/api/hotels/meta`、`/api/hotels/catalog` 及 `/downloads/HotelPick-Desktop-Win64.zip`（`HTTP 200` 且文件大小完整）全部正常可用。
