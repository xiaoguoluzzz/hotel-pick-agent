# 酒店优选智能体 · 产品官网

对话式酒店优选产品的官网。React 18 + Vite 5 构建的静态前端，已接入同仓库
`backend/`（FastAPI + MySQL）：

- **对话体验**：访客输入一句话 → 调 `/api/chat` → 后端解析条件、六维评分 → 返回真实推荐卡片；后端未部署/未启动时自动降级为本地模拟演示，页面不白屏
- **联系我们**：页脚留言表单 → 存入 MySQL → 官网 `/admin` 页登录查看、标记已读、删除

开发时 Vite 把 `/api` 代理到 `127.0.0.1:8000`；生产时 nginx 把 `/api`
反代给本机 FastAPI，前后端同源部署（见 `deploy/nginx.conf`）。

视觉方向：中国道路标志系统——路牌绿作大面积主色、指路白作内容底、警示黄是唯一
强调色（主操作与关键数字）、服务蓝用于酒店设施信息。全站由一条「路线」串起五站
（说需求 → 采集中 → 六维打分 → 商量 → 记住你）。标题字体为得意黑（Smiley Sans，
OFL 开源协议，已按站内用字做子集，仅约 110KB）；数字统一使用 Barlow Condensed。
产品界面统一为「屏幕」容器，酒店图片使用内嵌 SVG 插画缩略图，不依赖任何外部图片
或 CDN。

## 页面结构

| 路由 | 页面 | 内容 |
| --- | --- | --- |
| `/` | 首页 | Hero 路线动画、四个里程碑、痛点（绕路点）、五站总览、在线对话体验、市场对比表、终点 CTA |
| `/features` | 产品功能 | 五站细节与页内锚点目录，每站配可操作体验（条件确认卡 / 查询进度 / 评分预览 / 调整体验 / 偏好与历史），文末「稳稳的底座」四条承诺 |
| `/scoring` | 六维评分 | 六维定义、评分公式与筛选说明、权重滑块实验台（实时重排＋雷达图＋原始指标） |
| `/faq` | 常见问题 | 数据来源、推荐依据、隐私与边界、收费与联系方式 |
| `/about` | 关于我们 | 愿景、为什么做、我们在意的事、技术与数据、产品路线图 |
| `/safety` | 安全与隐私 | 数据存什么/存多久/怎么删、信息来源边界、内容安全与防滥用 |
| `/privacy` | 隐私政策 | 正式产品口径的隐私政策（版本 1.0） |
| `/terms` | 用户协议 | 服务性质、示例数据、使用规范、责任限制等（版本 1.0） |
| `/admin` | 留言管理 | 管理口令登录后查看/处理「联系我们」留言（不加入导航，需直接访问） |

> 体验区中的酒店、价格与点评均为**示例数据**；有后端时对话走实时解析与
> 六维评分（解析为规则模式或 DeepSeek），后端不可用时自动降级为前端确定性
> 模拟。联系邮箱：1831682@163.com。

分享与 SEO：已配置 `og:image`（`public/og-cover.png`，1200×630 视觉卡片）、
`apple-touch-icon.png`、`robots.txt` 与 `sitemap.xml`（按
`https://hotelpick.gt.tc` 生成，换域名时需同步修改）。

## 本地开发

需要 Node.js 18+。**要体验完整功能（真实对话 + 留言入库），先按
`backend/README.md` 启动后端（默认 127.0.0.1:8000）**；只开前端也能跑，
对话会自动降级为本地模拟，留言提交会提示失败。

```bash
npm install
npm run dev        # 开发模式，默认 http://localhost:5173（/api 自动代理到 8000）
```

构建生产产物：

```bash
npm run build      # 输出到 dist/
npm run preview    # 本地预览构建产物
```

## 部署到云服务器（IP 直连，无域名）

前提：Linux 云服务器（如 Ubuntu 22.04），安全组已放行 80 端口，服务器可执行 sudo。
**若要让对话与留言走真实后端**，还需按 `backend/README.md` 在该服务器部署
FastAPI + MySQL（uvicorn 监听 127.0.0.1:8000），`deploy/nginx.conf` 已包含
`location /api/` 反向代理；只部署静态站则对话自动降级、留言不可用。
一步步的完整流程（含后端）见 `docs/ops/部署手册.md`。

**第 1 步 · 构建**（在本地 `官网` 目录）：

```bash
npm run build
```

**第 2 步 · 上传产物**（两种方式任选）：

```bash
# 方式 A：直接传 dist 目录内容（把 <服务器IP> 换成你的 IP）
scp -r dist/* root@<服务器IP>:/var/www/hotel-agent-site/

# 方式 B：传压缩包（deploy/hotel-agent-site-dist.zip），在服务器上解压
scp deploy/hotel-agent-site-dist.zip root@<服务器IP>:/tmp/
```

**第 3 步 · 服务器安装 Nginx 并配置**：

```bash
# 安装（若已安装可跳过）
sudo apt update && sudo apt install -y nginx

# 创建站点目录（方式 A 上传前也要先建好）
sudo mkdir -p /var/www/hotel-agent-site

# 方式 B 解压到站点目录
sudo apt install -y unzip && sudo unzip -o /tmp/hotel-agent-site-dist.zip -d /var/www/hotel-agent-site

# 上传并使用本仓库的 Nginx 配置
sudo cp deploy/nginx.conf /etc/nginx/conf.d/hotel-agent-site.conf

# 若默认站点占用了 80 端口，停用它
sudo rm -f /etc/nginx/sites-enabled/default

# 校验并生效
sudo nginx -t && sudo systemctl reload nginx
```

**第 4 步 · 让任何人都能打开**：浏览器打开 `http://<服务器IP>/` 即可。
这一步的目标就是「别人在浏览器输入这个 IP 就能直接打开」，需要同时满足：

1. 云服务器安全组（入方向）放行 TCP 80，来源 `0.0.0.0/0`；
2. 服务器本机防火墙放行 80（如 `sudo ufw allow 80/tcp`）；
3. Nginx 正在运行且开机自启（`sudo systemctl enable --now nginx`）；
4. 已按上面的步骤停用默认站点，本配置以 `listen 80 default_server` 接管全部 IP 访问。

**境内服务器注意**：阿里云 / 腾讯云等大陆服务器在未完成 ICP 备案时，
公网访问 80 端口可能被云厂商拦截（这与有没有域名无关）。若遇到「服务器本机
能访问、外面打不开」，把 `nginx.conf` 中的 `listen 80 default_server;` 改为
`listen 8080 default_server;`，安全组与防火墙放行 TCP 8080，访问
`http://<服务器IP>:8080/` 即可；换用香港/海外服务器则无此限制。正式长期对外
服务仍建议按说明书写明的要求完成 ICP 备案后再用 80/443。

后续更新：本地重新 `npm run build`，把 `dist/` 内容覆盖到
`/var/www/hotel-agent-site/`，无需重启 Nginx（`nginx.conf` 中已对带哈希的
`/assets/` 做长缓存、对 `index.html` 不缓存）。若以后绑定域名并启用 HTTPS，
只需补证书与 443 监听，前端代码无需改动。

### 常见问题

- **刷新子页面出现 404**：说明 Nginx 未使用 `try_files ... /index.html`
  回退配置，请按上面的 `deploy/nginx.conf` 配置。
- **直接双击打开 `dist/index.html` 是空白**：请勿用 `file://` 打开，
  前端使用浏览器路由且为 ES Module，必须通过 HTTP 服务访问。
- **服务器 80 端口访问不通**：检查云厂商安全组与服务器防火墙
  （如 `ufw allow 80/tcp`）。

## 部署到免费虚拟主机（InfinityFree / Apache 主机）

官网是纯静态站点，不需要 Node.js、PHP 或数据库，可直接部署到 InfinityFree
这类免费虚拟主机（Apache 环境）。免费子域名（如 `xxx.ct.ws`）自带独立站点目录。

> 注意：免费主机跑不了 Python/MySQL 后端。部署在这里时，对话体验会自动降级
> 为本地模拟演示，页脚「联系我们」表单无法提交（可点「或直接发邮件」）。
> 需要真实对话与留言功能，请部署到云服务器（见上一节）。
> 想保留 `hotelpick.gt.tc` 又用真实后端？见 `docs/ops/部署手册.md` 附录的
> 「InfinityFree + 云服务器 API 混合部署」（用 `VITE_API_BASE` 指向服务器 IP）。

1. 使用仓库中已构建好的 `deploy/hotel-agent-site-dist.zip`（**已包含 `.htaccess`**，
   用于前端路由回退）。如自行构建：`npm run build`，把 `dist` 内全部文件
   （含 `.htaccess`）打包。
2. 登录 InfinityFree → Control Panel → 打开 File Manager；或使用 FTP
   （FileZilla：主机 `ftpupload.net`，用户名与密码在控制面板首页可见）。
3. 进入该域名的站点目录（新注册的免费子域名对应 `htdocs/`；绑定的自定义域名
   会单独分配一个目录，别传错）。
4. 清空目录里的默认占位文件（如 `index2.html`）。
5. 上传 `hotel-agent-site-dist.zip` 并用文件管理器的「Extract/解压」解压到当前
   目录；若文件管理器不支持解压，用 FileZilla 把 dist 内全部文件上传到该目录。
6. 确认站点目录下直接就是：`index.html`、`.htaccess`、`assets/`、`favicon.svg`
   （不要再套一层文件夹）。
7. 访问 `http://你的域名`。首次访问若出现免费主机的人机验证页，刷新一下即可。
8. 可选：控制面板 → SSL Certificates → 为域名申请免费 SSL；签发后可解除
   `.htaccess` 里强制 HTTPS 两行的注释。
9. 更新网站：本地重新构建后重新上传覆盖，注意保留 `.htaccess`。

免费虚拟主机的限制：有每日访问量与 CPU 限额，SSL 证书需按主机要求定期续签，
超资源可能被暂停，适合课程演示与轻量访问；正式长期服务仍建议云服务器 + Nginx。

## 目录结构

```
官网/
├── src/
│   ├── pages/            # 首页 / 功能 / 评分 / 常见问题 / 关于 / 安全与隐私 / 隐私政策 / 用户协议 / 留言管理
│   ├── components/       # 导航、页脚（含留言表单）、对话体验、雷达图、六维条等
│   ├── data/             # 示例酒店数据与站内文案
│   ├── lib/              # 六维评分工具、API 客户端、页面标题、动效偏好
│   └── styles/global.css # 设计系统（道路标志）全部样式
├── deploy/
│   ├── nginx.conf        # 云服务器 Nginx 配置（静态站 + /api 反代）
│   └── hotel-agent-site-dist.zip  # 已构建的产物压缩包（可直接上传）
├── 预览图/                # 桌面/手机预览截图
└── dist/                 # 生产构建产物（上传这个目录的内容）
```

## 说明与边界

- 体验区中的酒店、价格与点评为示例数据，不指向任何真实酒店；对话由后端实时
  解析（规则模式或 DeepSeek），条件足够时返回六维评分推荐；后端不可用时自动
  降级为前端确定性模拟。
- 官网不设置账号体系与统计脚本；「联系我们」表单仅收集访客主动填写的称呼、
  邮箱与留言内容，仅用于回复与产品改进，存储在产品自建数据库中，可来信要求
  删除（详见隐私政策页）。
- 产品只做酒店优选推荐，不涉及预订与支付；只使用平台公开可见的信息，条款不
  允许时降级为跳转比价模式。后续上线对外服务时，请按实际使用的大模型服务与
  数据实践更新隐私政策。
