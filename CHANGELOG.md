# 变更日志（Changelog）

本文件记录「酒店优选智能体（HotelPick Agent）」各版本的核心功能演进、架构重构与缺陷修复，遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与语义化版本规范。

---

## [Unreleased]

### 文档与工程管理
- 重组项目文档目录结构：新增统一文档中心 `docs/README.md`，将 `部署手册.md` 归档至 `docs/ops/`，将本地规格说明书、会议纪要、答辩速查卡与参考资料统一归档至仅本地保留的 `docs/local/` 目录。
- 建立产品持续迭代管理体系：新增 `docs/pm/ROADMAP.md`、`docs/pm/SPRINT_BACKLOG.md` 与 `docs/pm/RELEASE_CHECKLIST.md`。

---

## [0.2.0] - 2026-12-01

### 新增（Added）
- **智能体核心 Agent Harness v2.1**：声明式 7 工具注册表（条件维护、漏斗检索与放宽代价测算、六维评分、并排对比、长期记忆读写与提问/确认卡）、JSON Schema 严格参数校验、防重复调用熔断。
- **双重系统级反幻觉护栏**：输出前自动执行硬条件核验（`check_constraints`）与回复正文事实核对（`check_reply_grounding`），支持反思修正及零幻觉真实数据兜底。
- **统一多模型网关**：支持 DeepSeek / 通义千问 / Kimi / 智谱等 OpenAI 兼容接口，具备 429/5xx 指数退避重试、8k/16k/32k 上下文窗口保护裁剪、SSE 心跳与断连中止（`cancel_event`）。
- **同源双模独立桌面版（`APP_MODE=desktop`）**：支持本地 SQLite 零配置持久化、用户自带 API Key（BYOK，不限次数）、云端酒店库一键热同步（`/api/hotels/catalog`）与 Windows 原生 WebView2 一键打包脚本（`scripts/package_desktop.py`）。
- **用户账号与云端配额保护**：新增邮箱注册/登录（`scrypt` + `scope` 隔离 HMAC Token + `token_version`）、跨设备会话/偏好同步，以及官网每日 5 次（IP + 账号双维度）防刷限流。
- **工程与测试基建**：内置 6 城 75 家携程公开页 L1 实采快照；补齐 `backend/requirements-dev.txt`、`backend/pyproject.toml` 与 29 项后端自动化回归测试（全部通过）；完成 Git 独立仓库初始化与根目录总览文档对齐。

---

## [0.1.0] - 2026-11-24

### 新增（Added）
- React 18 + Vite 5 多页面产品官网（首页、产品功能、六维评分实验台、FAQ、隐私与条款、管理后台 `/admin`）。
- FastAPI + MySQL 8 后端基础链路：意图/条件解析（DeepSeek 与本地规则降级）、六维评分排序、对话历史落库、联系我们留言管理。
- 携程公开详情页低频合规采集器（`backend/app/collector/`）与云服务器（Ubuntu + Nginx + systemd）部署手册。
