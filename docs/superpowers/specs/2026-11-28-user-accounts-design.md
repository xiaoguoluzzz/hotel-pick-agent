# 用户账号系统设计规格说明（酒店优选智能体）

- **日期**：2026-11-28
- **状态**：已确认设计（待审阅后进入实施计划）
- **范围**：后端用户鉴权与数据归属（FastAPI + SQLAlchemy 2.0 + MySQL/SQLite）、前端多页账号体系（Vite 5 MPA + React 18）、官网文案与合规口径同步、全栈部署至 `121.40.53.43`。

---

## 1. 产品目标与核心决策

1. **双轨使用门槛**：保留游客免登录试用体验，零转化阻力；注册并登录后解锁「历史会话持久化与恢复」与「跨设备长期住宿偏好同步」。
2. **注册凭证方式**：邮箱 + 密码（≥ 8 位）+ 可选昵称直接注册登录，不依赖外部短信或 SMTP 验证码服务。
3. **独立多页形态**：严格延续独立多页（MPA）原则与页面职责隔离：
   - 新增独立登录/注册页 `login.html`
   - 新增独立个人中心页 `account.html`
   - 对话工作台 `demo.html` 在登录态下展示「我的历史会话」列表并支持新建、切换恢复与删除
   - 顶栏右侧未登录展示「登录 + 立即体验」，已登录展示「用户头像首字与昵称入口 + 立即体验」
4. **安全与零新增依赖**：复用并强化后端现有零三方依赖架构——密码使用 Python 标准库 `hashlib.scrypt`，Token 使用带版本号校验的 HMAC-SHA256 Bearer Token，确保改密与注销后旧 Token 立即失效。

---

## 2. 后端架构与数据模型

### 2.1 数据表变更

#### 新增 `users` 表（`backend/app/models/user.py`）
| 字段 | 类型 | 约束与说明 |
| --- | --- | --- |
| `id` | `BigInteger`（SQLite 退化为 `Integer`） | 主键自增 |
| `email` | `String(120)` | 唯一索引，入库前统一 `strip().lower()` |
| `password_hash` | `String(255)` | 格式 `scrypt$n$r$p$<hex_salt>$<hex_hash>` |
| `nickname` | `String(40)` | 非空，默认取邮箱 `@` 前缀（截断至 24 字） |
| `prefs` | `JSON` | 默认 `{}`；结构沿用 `likes_facilities`、`prefer_near_metro`、`typical_budget`、`note` |
| `token_version` | `Integer` | 默认 `1`；修改密码时 `+1`，作废所有旧设备 Token |
| `created_at` | `DateTime` | `server_default=func.now()` |
| `updated_at` | `DateTime` | `server_default=func.now(), onupdate=func.now()` |

#### 增量扩展 `sessions` 表（`backend/app/models/chat.py`）
| 新增字段 | 类型 | 说明 |
| --- | --- | --- |
| `user_id` | `BigInteger`（可空），`ForeignKey("users.id", ondelete="CASCADE")`，`index=True` | 登录用户发起的会话记录所属账号；游客会话为 `NULL` |
| `title` | `String(80)`，默认 `""` | 会话列表标题，首次发送用户消息时自动取前 32 字生成 |

#### 幂等平滑迁移（`backend/app/db/migrate.py`）
- 在 `app/main.py` 的 `lifespan` 中，于 `Base.metadata.create_all(bind=engine)` 之后调用 `ensure_schema(engine)`。
- 使用 `sqlalchemy.inspect(engine).get_columns("sessions")` 检查列集合：
  - 若缺 `user_id`：执行 `ALTER TABLE sessions ADD COLUMN user_id BIGINT NULL`（SQLite 下为 `INTEGER NULL`），并尝试创建索引 `ix_sessions_user_id`。
  - 若缺 `title`：执行 `ALTER TABLE sessions ADD COLUMN title VARCHAR(80) NOT NULL DEFAULT ''`。
- 不删除、不覆盖线上已有 MySQL 数据，重复启动完全幂等。

### 2.2 安全与鉴权（`backend/app/core/security.py`）

- **配置项扩展**（`backend/app/core/config.py`）：
  - `user_token_secret: str = ""`（为空时自动回退至 `admin_token_secret`，保证线上 `.env` 零修改即可平滑启动）
  - `user_token_ttl_days: int = 14`
- **密码哈希**：
  - `hash_password(plain: str) -> str`：使用 `secrets.token_bytes(16)` 随机盐 + `hashlib.scrypt(plain.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)`。
  - `verify_password(plain: str, stored: str) -> bool`：解析参数并计算派生密钥，用 `hmac.compare_digest` 恒定时间比对。
- **Token 签名与隔离**：
  - 统一抽离 `sign_token(payload: dict, secret: str)` 与 `verify_token(token: str, secret: str)`。
  - 管理员 Token 维持 `routes_messages.py` 兼容（`scope="admin"` 或旧无 scope Token，使用 `admin_token_secret`）。
  - 用户 Token 载荷为 `{"scope": "user", "sub": user.id, "ver": user.token_version, "exp": int(time.time()) + ttl}`，签发与校验使用 `user_token_secret or admin_token_secret`，严格校验 `scope == "user"`。
- **FastAPI 鉴权依赖**（`backend/app/api/deps.py`）：
  - `get_optional_user(authorization, db) -> Optional[User]`：无 Header 返回 `None`；有 Bearer Token 时校验签名、过期时间、`scope == "user"`、数据库用户存在且 `token_version == ver`；若 Token 无效或过期返回 `401`（不静默吞掉已失效 Token，便于前端感知过期并清理）。
  - `require_user(user = Depends(get_optional_user)) -> User`：为 `None` 时抛出 `401 未登录`。

### 2.3 API 契约

#### 账号接口（`backend/app/api/routes_auth.py`，前缀 `/api/auth`）
| 方法与路径 | 鉴权 | 请求体 | 响应与错误码 |
| --- | --- | --- | --- |
| `POST /api/auth/register` | 公开 | `{email, password(8..128), nickname?, client_id?}` | `201 {token, user}`；邮箱格式非法 `422`；邮箱已注册 `409`；若提供 `client_id` 且存在匿名偏好则合并入 `user.prefs` |
| `POST /api/auth/login` | 公开 | `{email, password, client_id?}` | `200 {token, user}`；邮箱或密码错误统一 `401 邮箱或密码错误`；若账号 `prefs` 为空且 `client_id` 有匿名偏好则自动合并 |
| `GET /api/auth/me` | `require_user` | — | `200 {id, email, nickname, prefs, session_count, created_at}` |
| `PATCH /api/auth/me` | `require_user` | `{nickname?, prefs?}` | `200 UserOut`（允许更新昵称、编辑或清空 `prefs`） |
| `POST /api/auth/password` | `require_user` | `{old_password, new_password(8..128)}` | `200 {token, user}`；旧密码错误 `400`；成功后 `token_version += 1` 并签发新 Token |
| `DELETE /api/auth/account` | `require_user` | `{password}` | `204`；密码错误 `400`；删除当前用户及其所有会话与消息 |

#### 会话与对话接口改造（`backend/app/api/routes_chat.py`）
| 方法与路径 | 鉴权与数据归属规则 |
| --- | --- |
| `POST /api/chat`、`POST /api/chat/stream` | 使用 `get_optional_user` 解析 `user_id: int | None`（流式线程只传递 `user_id`，在工作线程独立 Session 内加载 `User`）。新建会话时写入 `user_id` 与自动截取的 `title`；续聊时若 `session.user_id` 非空则必须与当前 `user_id` 一致，否则 `403`。登录态读写 `user.prefs`，游客态沿用 `ClientProfile`。 |
| `GET /api/sessions` | `require_user`。按 `updated_at DESC` 返回当前用户最近 50 条会话：`[{id, title, slots, updated_at, message_count}]`。 |
| `GET /api/sessions/{session_id}/messages` | `get_optional_user`。若 `session.user_id` 非空且不等于当前 `user_id`，返回 `403`；否则按顺序返回全部消息（含 `parsed` 中的推荐与思考过程摘要，支持前端完整恢复）。 |
| `DELETE /api/sessions/{session_id}` | `require_user`。仅允许删除 `session.user_id == current_user.id` 的会话（不存在 `404`，非本人 `403`），返回 `204`。 |
| `GET /api/profile/{client_id}`、`DELETE /api/profile/{client_id}` | 保持游客态完全向后兼容。 |

> **历史恢复数据完整性**：`handle_chat` 落库助手消息的 `parsed` 字段时，增加保存 `recommendations`（Top 3 推荐摘要数组）与 `relaxed`，使已登录用户点击历史会话时，不仅能恢复文字与确认卡，还能原样渲染当时的六维评分推荐卡片。

---

## 3. 前端多页架构与交互设计

### 3.1 登录态模块与 API 封装
- **新增 `官网/src/lib/auth.js`**：
  - 管理 `hp_auth_token` 与 `hp_auth_user`（`localStorage`），提供 `getToken()`、`getCachedUser()`、`setSession(token, user)`、`clearSession()`、`syncCurrentUser()` 与全局 `auth-changed` 事件通知。
  - 页面启动在 `PageShell` 中静默调用 `syncCurrentUser()`（调 `/api/auth/me`），确保多页间昵称/偏好同步，且遇到 `401` 时自动清理失效 Token。
- **扩展 `官网/src/lib/api.js`**：
  - 普通请求与 `chatStream` 若存在用户 Token 且未手动覆盖 `Authorization` Header，自动附加 `Authorization: Bearer <token>`。
  - `admin*` 系列接口显式传递管理员 `sessionStorage` Token，与用户登录态彻底隔离。
  - 新增 `authRegister`、`authLogin`、`authMe`、`authUpdateMe`、`authChangePassword`、`authDeleteAccount`、`listSessions`、`getSessionMessages`、`deleteSession` 方法。

### 3.2 新增独立页面与现有页面改造
- **`官网/vite.config.js` & `public/sitemap.xml`**：新增 `login`、`account` 两个 MPA 入口（共 11 个独立 HTML）。
- **`官网/src/components/Navbar.jsx`**：
  - 顶栏 4 链接保持不变（`首页 / 产品功能 / 常见问题 / 关于我们`）。
  - 右侧：未登录显示 `登录`（次按钮 → `/login.html`）+ `立即体验`（主按钮 → `/demo.html`）；已登录显示用户胶囊（头像首字 + 昵称 → `/account.html`）+ `立即体验`。
- **独立登录 / 注册页（`login.html` + `src/entries/login.jsx` + `src/pages/Login.jsx`）**：
  - 单屏聚焦卡片，支持 `登录` / `注册` Tab 切换（解析 `?mode=register` 与站内安全 `?next=...` 跳转参数）。
  - 表单校验：邮箱格式、密码 ≥ 8 位、注册确认密码一致；提交时附带 `getClientId()` 自动合并匿名偏好；展示清晰错误提示（不泛泛道歉）。
- **独立个人中心页（`account.html` + `src/entries/account.jsx` + `src/pages/Account.jsx`）**：
  - 未登录检测后自动跳转 `/login.html?next=/account.html`。
  - 3 个清晰区块：
    1. **基本资料**：邮箱（只读）、修改昵称、退出登录按钮。
    2. **长期住宿偏好**：可视化管理偏好设施（含早餐/泳池/健身房/免费停车/近地铁）、是否偏爱近地铁、常用预算上限与自定义备注；支持「保存偏好」与「一键清空偏好」。
    3. **账号安全与注销**：修改密码表单（提交后自动更新本地 Token）；危险操作区「永久注销账号」（输入当前密码确认，注销后清空本地登录态并回到首页）。
- **对话工作台升级（`demo.html` + `Demo.jsx` + `DemoChat.jsx`）**：
  - **游客态**：完全免登录直接使用；左侧栏增加轻巧卡片提示「登录后自动保存历史会话并跨设备同步偏好」并提供去登录/注册入口。
  - **登录态**：左侧栏顶部展示 **「我的历史会话」** 卡片：
    - 顶部「+ 新建对话」按钮（重置为新会话）
    - 历史会话列表（显示标题与更新时间，高亮当前选中会话，支持点击加载完整对话与推荐卡、悬停/点击删除单条会话）
    - 每次对话产生新会话或新消息后自动刷新列表
    - 对话窗顶部「已记住偏好 · 清除」在登录态调用 `api.authUpdateMe({ prefs: {} })`，游客态调用 `api.clearProfile(clientId)`。

### 3.3 文案与合规口径同步
同步更新以下页面中“不建账号体系 / 仅匿名使用”的表述，改为准确描述「支持免注册匿名试用，也支持邮箱注册登录以保存历史会话与跨设备同步偏好；账号与数据可随时清除或注销」：
- `官网/src/pages/Home.jsx`
- `官网/src/pages/Demo.jsx`
- `官网/src/pages/About.jsx`
- `官网/src/pages/Faq.jsx` + `官网/src/data/content.js`
- `官网/src/pages/Safety.jsx`
- `官网/src/pages/Privacy.jsx`
- `官网/src/pages/Terms.jsx`
- `官网/src/components/Footer.jsx`

---

## 4. 错误处理、测试与部署验收

### 4.1 关键错误处理
- 重复邮箱注册返回 `409`，前端精准提示「该邮箱已注册，请直接登录」。
- 登录失败统一返回 `401 邮箱或密码错误`，不泄露账号枚举信息。
- Token 过期或改密后旧设备请求返回 `401`，前端自动清理 `localStorage` 并引导重新登录。
- 访问他人会话返回 `403`，后端严格按 `session.user_id` 校验隔离。
- 后端离线时，`/demo.html` 仍保留原本地演示兜底；`/login.html` 明确提示「暂未连接到账号服务，请稍后重试」。

### 4.2 自动化测试与验证
- 后端 `pytest -q` 覆盖：
  1. 注册、重复邮箱 409、密码过短 422、登录与错误密码 401
  2. 注册/登录合并匿名 `client_id` 偏好
  3. `/api/auth/me` 读取与 `PATCH` 修改昵称/偏好
  4. 登录态发消息（普通 + SSE 流式）绑定 `user_id` 与自动 `title`，`/api/sessions` 列表与恢复消息（含 `recommendations`），跨账号访问/续聊/删除返回 403
  5. 改密后旧 Token 立即 401、新 Token 正常 200
  6. 注销账号后用户、会话、消息全部级联删除且旧 Token 失效
  7. 现有全部 `test_smoke.py` 游客对话、管理后台、采集器用例保持全绿
- 前端验证：
  - `npm run build` 零报错生成 11 个独立 HTML（含 `login.html`、`account.html`）
  - 浏览器可视化走查桌面/移动端 `login.html`、`account.html`、`demo.html` 与顶栏登录态切换

### 4.3 生产全栈部署（`121.40.53.43`）
1. 重新打包后端 `hotelpick-backend.zip`（**严格排除 `.env`、`.venv`、`__pycache__`、`.pytest_cache`**）与前端 POSIX 压缩包 `hotel-agent-site-dist.zip`。
2. 上传并解压后端至 `/opt/hotelpick-backend`，保持 `chown -R hotelpick:hotelpick`，执行 `systemctl restart hotelpick-backend`（启动时自动幂等建 `users` 表并为 `sessions` 表增量添加 `user_id`、`title` 列）。
3. 上传并解压前端至 `/var/www/hotel-agent-site`，`chmod -R a+rX`，校验 Nginx 并验证 `/login`、`/account`、`/demo`、`/api/health` 与真实注册/登录/会话链路。
