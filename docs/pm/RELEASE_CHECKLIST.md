# 上线运营与发布标准作业程序（Release SOP）

本手册规范「酒店优选智能体」日常运营中的 **3 类高频发布动作**：云端代码发版、酒店数据扩容与桌面端热同步、Windows 独立桌面版发版。每次操作请逐项勾选确认。

---

## 一、云端代码发版 SOP（前端 / 后端）

### 1. 发版前门禁（本地执行）
- [ ] 确认本地 `git status` 干净，所有变更已提交至 `main` 分支并同步至远端备份仓库。
- [ ] 运行全部后端自动化测试并确认全绿：
  ```powershell
  cd backend
  .\.venv\Scripts\pytest.exe -q
  ```
- [ ] 如改动前端，执行构建并确认无报错：
  ```powershell
  cd 官网
  npm run build
  ```
- [ ] 确认已更新 [CHANGELOG.md](../../CHANGELOG.md)（如涉及环境变量变动，已同步更新 `backend/.env.example`）。
- [ ] **安全复核**：打包后端压缩包至 `artifacts/hotelpick-backend.zip` 前，确认包内**不含** `.env`、`.venv/`、`__pycache__/`、`*.db` 与 `data/`。

### 2. 上传与上线（详见 [部署手册.md](../ops/部署手册.md)）
- [ ] 上传最新包至服务器 `/tmp/` 前，先对服务器现有 MySQL 做一次快照备份：
  ```bash
  mysqldump -u hotelpick -p hotelpick | gzip > /root/backup_hotelpick_$(date +%Y%m%d_%H%M).sql.gz
  ```
- [ ] 后端发布：解压至 `/opt/hotelpick-backend` → `chown -R hotelpick:hotelpick` → 依赖变更时更新 `.venv` → `sudo systemctl restart hotelpick-backend`。
- [ ] 前端发布：解压至 `/var/www/hotel-agent-site` → `sudo chmod -R a+rX /var/www/hotel-agent-site`。

### 3. 线上验收与回滚
- [ ] 健康检查：`curl -s http://127.0.0.1:8000/api/health` 返回 `{"status":"ok"}`。
- [ ] 浏览器强刷访问官网，走通 1 轮完整对话推荐（确认 SSE 流式推送、推荐卡片与六维分条正常）、1 次登录/查历史会话、1 次 `/api/quota` 配额计数正常。
- [ ] 观察后端日志无异常堆栈：`sudo journalctl -u hotelpick-backend -n 50 --no-pager`。
- [ ] **应急回滚**：若发版异常，立即用上一版本 `artifacts/` 包覆盖解压并 `sudo systemctl restart hotelpick-backend`；如因大模型欠费/限流导致报错，可临时将 `/opt/hotelpick-backend/.env` 中 `LLM_MODE` 改为 `mock` 重启保底。

---

## 二、酒店库扩容与桌面端热同步 SOP（零代码发版）

当扩充新城市或补充单城酒店密度时，无需重发桌面端安装包，按以下流程操作即可让云端与所有桌面客户端同时生效：

1. **合规采集与清洗（本地）**
   - [ ] 准备种子文件（格式参考 `backend/seeds.example.txt`），执行低频合规采集：
     ```bash
     python -m app.collector.cli collect -i seeds.txt -o snapshots/<city>.json
     ```
   - [ ] 人工抽检快照 JSON：确认 `price > 0`、`rating` 合理、`city` 命名规范（不带“市”字）、无空设施异常数据。
2. **线上导入与校验（服务器）**
   - [ ] 将快照 JSON 上传至服务器，执行导入（首次替换示例数据可加 `--replace-city`）：
     ```bash
     /opt/hotelpick-backend/.venv/bin/python -m app.collector.cli import snapshots/<city>.json
     ```
   - [ ] 验证公开元数据接口已即时刷新：
     ```bash
     curl -s http://127.0.0.1:8000/api/hotels/meta
     ```
     确认 `total` 与 `cities` 列表包含最新增量。
3. **同步内置种子与桌面端回归**
   - [ ] 将最新全量酒店数据导出回填 `backend/app/data/hotels.json` 并提交 Git，保证新用户下载未来桌面端时出厂即含最新数据。
   - [ ] 打开已有桌面独立版，确认顶栏「同步酒店库」出现 `可更新` 提示，点击同步后成功拉取新城市并能被智能体检索推荐。

---

## 三、Windows 独立桌面版发版 SOP

1. **版本与依赖准备**
   - [ ] 确认 `backend/app/main.py` 版本号与 `CHANGELOG.md` 一致。
   - [ ] 确认当前打包用 Python 环境已安装 `backend/requirements-dev.txt`（含 `pyinstaller`、`pywebview`、`pillow`）。
2. **一键构建与双阶段真机冒烟**
   - [ ] 在项目根目录执行：
     ```powershell
     python scripts/package_desktop.py
     ```
   - [ ] 确认脚本自动通过 **阶段 A（无黑框服务探测）** 与 **阶段 B（原生 WebView2 窗口拉起并自动退出，退出码 0）**，产物输出至 `官网/public/downloads/HotelPick-Desktop-Win64.zip`。
3. **分发上线与核验**
   - [ ] 将 `HotelPick-Desktop-Win64.zip` 随前端构建或单独上传至服务器 `/var/www/hotel-agent-site/downloads/` 并执行 `chmod a+r`。
   - [ ] 验证官网下载链接 `http://<域名或IP>/downloads/HotelPick-Desktop-Win64.zip` 可正常下载且压缩包解压后双击 `酒店优选智能体.exe` 正常运行。
   - [ ] 在 Git 仓库打上对应版本标签并推送远端：`git tag -a v0.2.x -m "发布说明" && git push origin v0.2.x`。
