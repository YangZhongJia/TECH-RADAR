# 部署到云服务器

面向 Ubuntu 22.04 / 24.04 或 Debian 12，单机 Docker Compose。全程在服务器上执行，
本机只需要把代码传上去。

## 0. 你需要准备什么

| 项 | 说明 |
|---|---|
| 云服务器 | 2 vCPU / 4 GB 内存 / 40 GB 磁盘起步。构建镜像时内存低于 2 GB 容易失败 |
| 系统 | Ubuntu 22.04+ 或 Debian 12，root 或 sudo |
| 网络 | 安全组放行 22、80、443；国内服务器还需放行出站到 github.com、huggingface.co、arxiv.org |
| 域名（可选） | 有域名才能开 HTTPS；只用 IP 也能跑，但后台登录要设 `SESSION_COOKIE_SECURE=false` |

## 1. 上传代码

在**本机**执行（`E:/JY/工作文档/yang/tech_radar` 目录下）：

```bash
# 排除本地产物，只传源码
rsync -avz --progress \
  --exclude node_modules --exclude .venv --exclude dist \
  --exclude .tmp --exclude .shots --exclude '*.log' \
  --exclude .env --exclude apps/api/.env \
  ./ root@<服务器IP>:/opt/techradar/
```

没有 rsync 就用 `scp -r`，或用 Git：推到远端仓库后在服务器 `git clone`。

> 不要传 `apps/api/.env`，那是本地开发配置（连的是 localhost:55432）。

## 2. 装 Docker

```bash
ssh root@<服务器IP>
cd /opt/techradar
sudo bash deploy/server-setup.sh
```

脚本会：装 Docker Engine + compose 插件、`ufw` 放行 22/80/443、限制容器日志大小（防止磁盘写满）。

## 3. 配置 `.env`

```bash
cd /opt/techradar
cp .env.example .env
```

必须改这几项：

```bash
APP_ENV=production

# 生成：python3 -c "import secrets;print(secrets.token_urlsafe(48))"
SECRET_KEY=<48 位随机串>

POSTGRES_PASSWORD=<强密码>
DATABASE_URL=postgresql+psycopg://techradar:<同一个强密码>@postgres:5432/techradar

ADMIN_USERNAME=admin
ADMIN_PASSWORD=<后台密码，至少 12 位>

# 有域名用 https://你的域名；只有 IP 用 http://<服务器IP>
PUBLIC_BASE_URL=https://techradar.example.com
CORS_ORIGINS=https://techradar.example.com
TRUSTED_HOSTS=techradar.example.com

# 只有 IP、没有 HTTPS 时必须设 false，否则后台登录 cookie 会被浏览器丢掉
SESSION_COOKIE_SECURE=false
# 有 HTTPS 时保持 auto 即可

WEB_PORT=80
```

可选：`GITHUB_TOKEN`（提高 GitHub 限流额度）、`HUGGINGFACE_TOKEN`、`OPENAI_API_KEY`。
不填也能跑，采集走规则引擎。

## 4. 启动

```bash
sudo bash deploy/release.sh --seed
```

脚本依次：构建镜像 → 起 Postgres/Redis → 跑 Alembic 迁移 → 建表种子 + 管理员 →
采集真实数据 → 算榜单 → 生成日报草稿 → 起 api/worker/beat/web → 健康检查。

首次约 5–15 分钟（取决于网速和采集）。`--seed` 可以省略，那样站点是空的，
等 Celery 定时任务自动采集。

## 5. 验证

```bash
docker compose ps                       # 6 个服务都 Up，postgres/redis/api 显示 healthy
curl -s localhost/health                # {"status":"ok",...}
curl -s localhost/api/v1/home/overview | head -c 200
```

浏览器打开 `http://<服务器IP>`：
- 首页有数据、顶部导航、日夜切换正常
- `/admin/login` 能用 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 登录
- 后台「日报」页把草稿发布后，前台 `/daily` 才有当天日报

## 6. 配 HTTPS（有域名时）

```bash
sudo apt-get install -y certbot
sudo certbot certonly --standalone -d techradar.example.com
```

把证书挂进 nginx 容器：在 `docker-compose.yml` 的 `web` 服务加

```yaml
    volumes:
      - /etc/letsencrypt:/etc/letsencrypt:ro
```

在 `apps/web/nginx.conf` 加 443 server 块（80 段保留做跳转），然后
`docker compose up -d web`。证书续期：`certbot renew` + `docker compose exec web nginx -s reload`。

## 7. 日常运维

```bash
cd /opt/techradar

# 更新代码后
git pull && sudo bash deploy/release.sh

# 备份（建议加进 crontab，每天 3:00）
sudo bash deploy/backup.sh /opt/backups

# 恢复
sudo bash deploy/restore.sh /opt/backups/techradar-YYYYmmddTHHMMSSZ.dump

# 看日志
docker compose logs -f --tail=100 api worker
docker compose logs -f --tail=100 web
```

定时任务（Celery beat，UTC）：HN 每 30 分钟、GitHub 每 3 小时、HF 每 6 小时、
arXiv 每天 02:30、SWE-bench 每天 04:45、榜单每 6 小时、日报草稿每天 22:30（北京时间 06:30）。

## 测试 AI 频道（/testing）

新增依赖与开关都在 `.env` 里，首次上线必须补三项：

```bash
EMAIL_PROVIDER=smtp          # console 只打日志，生产必须 smtp
PII_HASH_SECRET=<32+ chars>  # 必须独立于 SECRET_KEY，且保持不变
PUBLIC_BASE_URL=https://www.chidan365.cn
```

部署顺序：

```bash
docker compose run --rm api python -m alembic upgrade head
docker compose up -d api worker beat web
# 预渲染（生成真实 title/canonical/OG 的静态 HTML）
docker compose --profile prerender run --rm prerender
curl -s https://www.chidan365.cn/sitemap.xml | grep -c '/testing/'
```

注意：

- `sitemap.xml` 由 API 运行时生成，`apps/web/public/sitemap.xml` 已删除，不要
  再 `cli sitemap --output` 生成静态文件（旧文件曾指向 localhost）。
- nginx 用 exact location 把 `/sitemap.xml` 反代到 api；`location /` 关闭了 HTML
  缓存，带 hash 的静态资源仍是 7 天。
- 预渲染只覆盖 `/`、`/testing*`、`/subscribe*`；其余页面继续走 SPA 回退，属正常。
- 邮件发送前先 `POST /admin/campaigns/{id}/test` 发到管理员邮箱，确认 SPF/DKIM/
  DMARC 通过再正式发送。

## 磁盘维护

一台 50G 的机器跑满过两次，两次都把 Postgres 拖到无法启动（`No space left on
device` 会让它反复重启并重建恢复流程）。真正的原因不是数据，是每次部署留下一个
旧镜像：一天之内堆到 238 个、15.5G。

部署后执行一次即可，或交给下面的每日任务：

```bash
docker image prune -af            # 悬空与旧 tag 镜像
docker builder prune -af          # 构建缓存
journalctl --vacuum-size=200M     # systemd 日志
```

`/usr/local/bin/techradar-housekeeping.sh`（每天 04:30，root crontab）做这三件事。
另外 `docker-compose.yml` 给每个服务设了 `max-size: 10m / max-file: 3`，容器日志
不会再无限增长。

排查顺序：`df -h /` → `docker system df` → `du -sh /var/log/*`。

## 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| `POSTGRES_PASSWORD is required` | `.env` 没填或没在仓库根目录执行 |
| 后台登录成功但立刻退出 | 没有 HTTPS 却 `SESSION_COOKIE_SECURE=auto`，改成 `false` 或配 HTTPS |
| 首页空数据 | 没跑 `--seed`，等 beat 首轮采集，或 `docker compose run --rm api python -m app.cli collect --source all` |
| 构建时 pip/npm 被杀 | 内存不足，加 swap：`fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile` |
| GitHub 采集 403 | 未配 `GITHUB_TOKEN`，限流 60 次/小时 |
| 80 端口被占用 | `.env` 里改 `WEB_PORT=8080` |
| 全站 500、Postgres 反复重启 | 磁盘满。`df -h /`，然后按「磁盘维护」清理；数据库会自行恢复 |
| 图片全变字母 | `/api/v1/avatar` 上游不可达；`docker compose exec api python -c "from app.services.jobs import warm_avatar_cache; print(warm_avatar_cache(300))"` 预热并看失败数 |
