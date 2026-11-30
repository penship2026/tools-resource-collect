# 群晖 / 飞牛 NAS 部署方案（本地采集 + 局域网访问）

本文回答一个问题：**把集页的采集服务放到家里的 NAS 上，用 NAS 采集、也在 NAS 上看站点，怎么布最稳。**
结论先行：**Docker + 单容器 + 整目录挂载 + 8765 单端口**，NAS 作为唯一采集端，Mac 只负责改代码和 `git pull`。

- 通用部署手册见 `docs/ops/DEPLOY.md`（systemd / Nginx / 分离部署）。
- 公网静态展示走 GitHub Pages 见 `docs/ops/GITHUB-PAGES.md`；本文只讲 NAS 本地形态。

## 一、为什么可行（现状盘点）

| 项 | 现状 | 对部署的含义 |
|---|---|---|
| 进程形态 | `collector/server.py` 同时托管静态页与 `/api/*`（full 模式） | 一个容器一个端口即可，不需要额外的 Nginx/静态服务 |
| 依赖 | 纯 Python 标准库，无 `pip install` | 镜像用 `python:3.12-slim` 足够，内存 512MB / 单核可跑 |
| 端口 | 默认 8765 | 群晖 5000/5001、飞牛管理端口不冲突 |
| 写入面 | `assets/data/`（索引、`sections.js`、`collections/*.js`）+ 根目录 `sections.yml` / `topics.yml` / `site.yml` + `assets/site.js` | 这几处必须落在宿主机持久目录，否则重建容器配置回滚 |
| 出站网络 | 采集要访问 `api.bilibili.com`、公众号、小红书、搜索引擎 | NAS 必须能出网；需要代理时给容器注入 `HTTP_PROXY` |
| 可选能力 | 设置页 Git 数据同步（`collector/git_sync.py`） | 需要镜像内有 `git`、`.git` 在挂载目录内、远端凭据可用 |
| 模板设计服务 | `tools/ai-template/cli.py serve`（8787） | 只用于主题调试，NAS 上不必常驻 |

## 二、旧配置的三个缺口（本次已修）

1. **配置不持久化**：只挂 `assets/data` 与 `backups` 时，`sections.yml` / `topics.yml` / `site.yml` 留在容器临时层。容器一重建，板块配置、定时清单、置顶全丢；而 `--verify` 会拿重建后的旧 yml 对比挂载的新 `sections.js`，直接报「板块注册表不一致」。
2. **Git 同步不可用**：`python:3.12-slim` 没有 `git`，`.git` 也没挂载，设置页「推送」必失败。
3. **镜像里烤代码**：`COPY . /app` 把 `.git`、`backups`、缓存一起打进镜像；改数据要重建镜像，且体积持续增长。

## 三、目标方案

### 3.1 架构

```
浏览器(NAS 局域网) ──► http://NAS-IP:8765/collect.html
                         │
                    ┌────▼──────────────────────┐
                    │ video-collect 容器         │
                    │ python collector/server.py │
                    │ /app ← 宿主项目目录(整挂)  │
                    └───────────────────────────┘
                         │
                 NAS 共享文件夹: 代码 + assets/data + *.yml + .git + backups
```

- 镜像只提供运行时（Python + git + 时区），**代码随目录挂载**，不在镜像里。
- 数据、配置、`.git` 都在共享文件夹，容器重建/升级不丢。
- 只暴露 8765 一个端口，页面与接口同源，前端不用改 baseURL。

### 3.2 目录规划

- 群晖：`/volume1/docker/tools-resource-collect`
- 飞牛：`/vol1/1000/docker/tools-resource-collect`（以实际卷号/用户目录为准）

把仓库完整克隆或上传到该目录（保留 `.git` 才能在 NAS 上 `git pull` 与设置页推送）。

### 3.3 关键配置（已落在仓库）

- `Dockerfile`：`python:3.12-slim` + `tzdata`、`git`、`openssh-client`、`ca-certificates`；不再 `COPY` 代码；默认 `--lan`（容器内必须监听 `0.0.0.0`，否则宿主端口映射打不进来）；内置 healthcheck。
- `docker-compose.yml`：`.:/app` 整目录挂载、`PUID/PGID`、`COLLECT_PORT` 变量、`restart: unless-stopped`、可选 `--public --token` 启动命令。
- `.dockerignore`：排除 `.git`、`backups`、`__pycache__`、草稿等，构建上下文更小。

### 3.4 权限（最容易踩）

容器默认以 root 运行会把数据文件写成 root，之后 Mac 通过 SMB / git 编辑会报权限错误。所以 compose 里默认 `user: "${PUID:-1000}:${PGID:-1000}"`：

```bash
# 群晖 / 飞牛 SSH 中查看共享文件夹属主
ls -ld /volume1/docker/tools-resource-collect
id -u <用户名>; id -g <用户名>
```

把 `PUID` / `PGID` 设成该属主（或写进同目录 `.env`）。若暂时不想处理权限，可删掉 `user:` 一行退回 root 运行，但要接受文件属主变 root。

## 四、群晖 DSM 部署步骤

1. File Station 新建共享文件夹，例如 `docker/tools-resource-collect`，上传/`git clone` 整个仓库。
2. **Container Manager → 项目 → 新增**：项目名 `video-collect`，路径选该文件夹，来源选「使用现有的 docker-compose.yml」，勾选启动。
   - DSM 6.x 无「项目」：Docker 套件 → 映像 → 从 Dockerfile 构建 → 运行容器，端口 8765、挂载整个项目目录，并设置 `PUID/PGID`。
3. 浏览器打开 `http://群晖IP:8765/collect.html`；首页是 `http://群晖IP:8765/`。
4. （可选）反向代理：控制面板 → 登录门户 → 高级 → 反向代理，`https://域名:443` → `http://127.0.0.1:8765`，证书用 DSM 的 Let's Encrypt。
5. （可选）定时采集：控制面板 → 任务计划 → 新增计划任务，用户脚本：
   ```bash
   docker exec video-collect python3 collector/generate.py --topics topics.yml
   ```
6. （可选）备份：`docker exec video-collect python3 collector/backup_data.py backup`，`backups/` 交给 Hyper Backup 或快照。

## 五、飞牛 fnOS 部署步骤

1. 文件管理器新建 `Docker/tools-resource-collect`，上传/克隆仓库，记下实际路径。
2. Docker 应用 → Compose / 项目 → 新建，路径选该文件夹，使用仓库里的 `docker-compose.yml`，启动。
   或 SSH：
   ```bash
   cd /vol1/1000/Docker/tools-resource-collect
   sudo docker compose up -d
   ```
3. 访问 `http://飞牛IP:8765/collect.html`；端口冲突就改 compose 的 `COLLECT_PORT` 或 `"其他端口:8765"`。
4. 反向代理 / HTTPS 视 fnOS 版本而定；没有就用局域网 IP 直连，不要在路由器上直接转发 8765 到公网。
5. 定时采集与备份同群晖，把 `docker exec` 命令放进 fnOS 计划任务。

## 六、访问方式三档

| 场景 | 启动方式 | 说明 |
|---|---|---|
| 只有自己用（推荐起步） | 容器默认 `--lan`（容器内部必须绑 `0.0.0.0`） | 端口映射后同网段可访问；写接口对同网段开放 |
| 局域网多人 / 手机 | 同上（默认即局域网模式） | 只适合可信网络 |
| 外网访问 | `--public --token <口令>` + 反代 HTTPS | 写接口必须带 `X-Collect-Token`；只读页面仍公开，建议反代再加一层 Basic Auth / 群晖账户 |

外网模式在 compose 里改：

```yaml
    command: ["python3", "collector/server.py", "8765", "--public", "--token", "换成你的口令"]
```

## 七、风险与取舍

1. **双写冲突（最重要）**：Mac 工作副本与 NAS 采集端都会改 `assets/data`，而这是生成物，冲突难合。建议 NAS 为唯一采集端，Mac 只 `git pull`；或 Mac 采集、NAS 只读展示。
2. **Git 凭据**：设置页推送需要容器内 `git` 能访问远端。HTTPS 远端用 PAT 或 `git config credential.helper store`（凭据文件随 `.git` 或单独挂载）；SSH 远端把私钥挂进容器并配置 `known_hosts`。不用该功能可忽略。
3. **采集出网与风控**：家宽 IP 采集比云主机稳，但公众号/小红书仍有风控；长任务（如 192 集）建议错峰，NAS 上不要同时跑多个采集。
4. **长任务与重启**：`ThreadingMixIn` 保证采集不阻塞页面；但容器重启会中断采集。`restart: unless-stopped` 只保证服务拉起，不保证任务续跑。
5. **存储增长**：`backups/` 会累积，建议保留最近 N 份 + 异地备份。
6. **安全**：8765 不要直接暴露公网；静态托管已对 `/.git`、`/backups`、`*.py` 返回 404，但接口本身仍需口令与 HTTPS。

## 八、验收清单

- [ ] `http://NAS-IP:8765/api/health` 返回 JSON，且 `writable: true`、`index_ok: true`
- [ ] 采集一条 B站 单链 → 首页出现新单元，刷新不是旧数据
- [ ] `docker compose restart` 后：板块配置、置顶、单元数据都还在
- [ ] 设置页改板块标题 → 保存成功（说明 `sections.yml` 已持久化）
- [ ] 贴 `ss33622` 能出整季合集页，详情页为外链说明块（无内嵌播放器）
- [ ] 需要时：设置页「Git 数据同步」返回 success
- [ ] `/.git/config`、`/backups/` 访问返回 404

## 九、运维命令

```bash
docker compose ps                     # 状态
docker compose logs -f                # 日志
docker compose restart                # 改代码后重启（git pull 之后）
docker compose up -d --build          # 仅当 Dockerfile / 依赖变化时重建
docker compose down                   # 停止（整目录挂载，数据不受影响）
docker exec -it video-collect python3 collector/generate.py --verify
```

> 常见故障：`docker compose ps` 显示 Up，但浏览器连不上——先确认启动命令带了 `--lan`（或 `--public`）。`server.py` 默认只绑容器内 `127.0.0.1`，宿主端口映射转发不到。

## 十、与旧版文档的差异

`docs/ops/DEPLOY.md` 第三、四、五、九章的示例已同步为本方案：整目录挂载、`PUID/PGID`、镜像只装运行时、升级用 `git pull + restart`。若你在旧版 compose（只挂 `assets/data` 和 `backups`）上已部署过，迁移步骤：

1. `docker compose down`（数据卷不影响）。
2. 把 compose 的 `volumes` 改成 `- .:/app`，补 `user`、健康检查。
3. `docker compose up -d`（无需 `--build`，除非 Dockerfile 也换了）。
4. 打开设置页保存一次板块，确认不再报「注册表不一致」。
