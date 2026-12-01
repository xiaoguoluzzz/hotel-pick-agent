# 文档中心索引（Docs Hub）

本目录统一管理「酒店优选智能体」的**产品项目管理、技术设计、运维部署**以及**本地非代码归档资料**。根目录保持清爽，所有新增文档请按下方规范归类。

---

## 一、版本库共享文档（纳入 Git 追踪）

| 目录 / 文档 | 定位 | 维护时机 |
| :--- | :--- | :--- |
| [pm/ROADMAP.md](pm/ROADMAP.md) | **产品演进路线图**：V1.0 基线复盘与 V1.1 / V1.2 / V2.0 阶段目标 | 每个大版本迭代评审时更新 |
| [pm/SPRINT_BACKLOG.md](pm/SPRINT_BACKLOG.md) | **迭代任务看板与风险清单**：当前 Sprint 排期、P0/P1/P2 任务池、验收标准（DoD）与运营风险预案 | 每周迭代启动与结项时更新 |
| [pm/RELEASE_CHECKLIST.md](pm/RELEASE_CHECKLIST.md) | **上线运营与发布 SOP**：云端发版、酒店库扩容热同步、桌面端打包发版与回滚步骤 | 每次线上发版或扩容时逐项核对 |
| [ops/部署手册.md](ops/部署手册.md) | **云服务器部署手册**：Ubuntu 22.04 + MySQL 8 + Nginx + systemd 全流程安装与排错 | 架构、端口或环境变更时更新 |
| [superpowers/specs/](superpowers/specs/) | **技术规格设计文档（SDD）**：账号体系、独立桌面版与限流等重大特性的详细架构设计 | 重大功能开发前编写 |
| [superpowers/plans/](superpowers/plans/) | **功能实施计划**：按任务拆解的编码与验证步骤 | 与 `specs/` 成对编写 |

---

## 二、仅本地留档资料（`docs/local/`，已在 `.gitignore` 整目录忽略）

> 以下目录仅保存在本机磁盘，**绝不会上传至 GitHub / Gitee**，用于存放大体积 Office/PDF 文档与个人过程材料。

| 本地路径 | 存放内容 |
| :--- | :--- |
| `docs/local/srs/` | 《酒店优选智能体-需求规格说明书》V1.0 / V2.0 / V3.0（`.docx` & `.pdf`） |
| `docs/local/meetings/` | 各阶段会议纪要（需求确认会、产品开发与上线会、会议纪要 1/2） |
| `docs/local/defense/` | `答辩速查卡.md` 等演示与答辩专用材料 |
| `docs/local/references/` | 参考模板（`1-参考模板-需求规格说明书.docx`）与书籍参考表（`【大话软件工程】.xlsx`） |

---

## 三、文档归档约定

1. **禁止在项目根目录堆积零散文件**：根目录仅保留 `README.md`、`CHANGELOG.md`、`.gitignore` 与一级工程目录。
2. **公私分离**：涉及公网服务器运维口令指引、Word/PDF 课程文档或个人草稿的资料统一放入 `docs/local/`；代码演进所需的架构设计、排期与发布规范统一使用 Markdown 写入 `docs/pm/`、`docs/ops/` 或 `docs/superpowers/` 并随代码提交。
