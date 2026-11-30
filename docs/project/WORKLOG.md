# 项目开发工作日志

> 项目:tools-resource-collect —— 「集页 · 主题内容清单」(原名「神奇网站挖掘机 · 视频聚合站」)
> B站主题视频采集聚合站:三个固定展示页面(index/series/single),采集程序只写数据不生成页面。
> 本文档由内部工作日志整理而来,按时间演进顺序记录关键决策、代码改动与验证结论。
> 各阶段「处理时间」来自会话记录时间戳,精确到分钟,区间为「需求提出 → 本阶段完成(下一需求提出前)」。
>
> 待办事项已单独列出,见 **docs/project/TODO.md**(逐条处理,处理完勾选)。

---

## 一、前期调研(2026-11-25 01:12 – 01:25)

### 任务背景(01:12 提出)
用户想采集「每天挖掘一个神奇网站」主题视频(B站/抖音/视频号等),整理成聚合页。本阶段只分析,未生成文件。

### 源视频画像
- 账号:草根的异世界(深圳),2026-11-19 发布,本期内容:免费学汉语拼音的网站
- 话题标签:#汉语拼音 #拼音识字 #拼音拼读 #实用工具 #网站推荐
- 链接:`https://weixin.qq.com/sph/AOyHDed7yj` → 重定向到 channels.weixin.qq.com

### 实测结论(01:15–01:25,浏览器自动化 + curl)
- **视频号**:分享页 video 标签数=0,只有封面图+二维码,提示「扫码前往微信观看」。**不能浏览器播放,只能微信内看**。页面是纯前端 SPA,靠 mmfinderopenwebapisvr 接口动态取数。
- **B站**:可浏览器直接播放(video 标签=1,readyState=4,blob 源)。搜索页可直接访问、无需登录。→ 确定为主数据源(01:18 采集渠道分析后确认)。
- **抖音**:搜索页与首页均触发验证码中间页,浏览器自动化被风控拦截,采集难度高,未纳入。
- 搜索引擎对视频号内容几乎无收录。

### 关键发现
同源账号跨平台分发:草根的异世界在 B站 也同步发布该系列,抓到多条真实 BV 链接。

---

## 二、静态站第一版 → 纯规则程序生成(2026-11-25 01:25 – 01:58)

### 演进路径
1. 首版(01:25):手工生成 `index.html` + `topics/daily-website.html` + `assets/data.js` 集中数据。
2. 用户要求「给主题→B站搜索同类→生成聚合页,全程不用 AI」(01:37),改为纯规则程序;01:48 用「跟着动画学古文」验证通过。

### 关键技术决策
- **放弃浏览器自动化**,改用 B站公开搜索 API `api.bilibili.com/x/web-interface/search/type`。必需带 `buvid3` cookie,否则第二次请求被风控。
- **UP主投稿 API 不可用**:`x/space/wbi/arc/search` 需 WBI 签名,请求返回 -352 风控。故以搜索翻页为唯一数据源(上限约 1000 条,排序有波动,已知限制)。
- **数据按主题独立存放**:解决了单 data.js 被新主题覆盖的 bug——根因是 JS 对象键无引号导致 json.loads 失败返回空列表。
- 纯 Python 标准库实现,无第三方依赖。

---

## 三、采集交互页 + 展示优化(2026-11-25 01:58 – 02:35,06:16 – 06:27)

### 程序改造(generate.py,01:58–02:14)
- **精准匹配**(02:14):关键词必须完整出现在标题中(可前后多字,不拆分词)。
- **增量去重**:`merge_videos` 以 BV 号去重,新数据覆盖旧数据,旧有未搜到的保留;报告 新增/更新/未变/合计;无变化跳过写文件。
- **简介采集**:normalize 增加 desc/author/ts 字段;ts 用于正确时间排序(date 字符串排序会把 10 月排在 9 月前)。

### 新增文件(01:58)
- `collect.html` 采集交互页(后移入 collector/):表单 + 实时日志 + 统计报告。
- `server.py` 本地服务(端口 8765):静态托管 + API。

### 部署排障记录
- **采集报 JSON 解析错误**(02:28):根因是 `/api/collect` 请求落到静态托管/网关返回 HTML。修复:接口改相对路径、readJSON 校验 content-type、`/api/health` 健康探测。关键提醒:采集必须有真实 Python 进程,不能只当静态站托管。
- **局域网手机访问 404**(02:35):同属接口未转发到 Python 进程的问题。
- **手机首页不更新**(06:16–06:27):根因是数据 js 无 Cache-Control 被缓存。修复:server.py 统一加 `Cache-Control: no-store`。
- **服务重启 Address already in use**:TCPServer 加 `allow_reuse_address = True` 根治。

---

## 四、日期年份、单片采集与部署(2026-11-25 06:27 – 08:09)

### 日期显示加年份(06:27)
时间只显示月日,往年数据难区分。normalize date 改为带年份格式;批量回填全部数据文件的 date(用 ts 精确还原年份);实际存在跨年数据(古文主题 2026/2025/2024/2023 等)。

### 按链接采集单片(06:31)
- `extract_bvid()` 解析链接/BV号/b23.tv 短链(跟随重定向);`extract_share_title()` 从「【标题-哔哩哔哩】」提取标题(06:37 支持分享文案);`fetch_video_by_bvid()` 调 `x/web-interface/view` 详情 API。
- 单片单元默认 id 用 BV 号(稳定);标题优先级:用户指定 > 分享文案标题 > 视频原标题。
- CLI 加 --url 开关,collect.html 加 Tab 切换。

### 服务重启与部署文档(06:58–07:58)
`docs/ops/DEPLOY.md`(现结构)覆盖普通 Linux 服务器(systemd + Nginx)、群晖 DSM、飞牛 fnOS 三种部署;含自检清单、故障排查表。
Dockerfile(python:3.12-slim,**必须 TZ=Asia/Shanghai + tzdata** 解决 fromtimestamp 日期差 8 小时)与 docker-compose.yml。

### 采集端/展示端分离 + 备份(07:58–08:09)
- 数据目录支持环境变量覆盖:`VIDEO_DATA_DIR`、`VIDEO_TOPICS_DIR`、`VIDEO_BACKUP_DIR`、`VIDEO_PROJECT_ROOT`。
- server.py 新增 `--api-only` / `SERVER_ROLE=api` 采集端专用模式。
- `backup_data.py`(纯标准库):backup/list/restore 子命令;还原拒绝路径穿越。
- 结论:不做物理分离(数据仍是 .js 靠相对路径 script 加载),同机进程分离 + 逻辑集中数据 + 备份脚本。

---

## 五、采集单元数据模型重构(2026-11-25 08:09 – 08:29,重大架构改动)

用户要求:三个独立页面便于单独维护样式;采集只处理数据不动页面;数据按采集独立存放、可局部重采、可关闭显示。

### 数据架构
- 每次采集=独立单元,存 `assets/data/collections/<id>.js`;`assets/data/index.js` 存索引元信息 + enabled 开关。
- **关键坑:必须用 `window.X =` 赋值**(浏览器里 const 全局声明不挂 window,页面 `window.COLLECTION_INDEX` 读不到导致首页 0 主题)。
- 字段:id / type(series|single) / title / slogan / enabled / source{platform,name,url} / keyword / created / updated / page / count / videos。

### 程序与页面
- generate.py:write_collection_file / save_collection(只更新命中单元)、set_enabled(--toggle)、migrate_legacy(幂等迁移)、CLI 加 --id / --list / --toggle / --migrate。
- 三页面:index.html(筛选+搜索)、series.html(?id= 按作者分组)、single.html(?id= 大图详情),公共 `assets/data-loader.js`(动态注入 script,兼容 file://,safeId 防路径穿越)。
- server.py:新增 POST /api/toggle;/api/collect 支持 mode=url。

---

## 六、GitHub Pages 托管与目录整理(2026-11-25 08:29 – 10:25)

### 托管文档(docs/ops/GITHUB-PAGES.md,08:29)
- 三页面全相对路径 + script 标签加载数据,天然兼容 Pages 子路径。
- Pages 不能跑 Python,采集仍需本地/NAS/Actions;采集后只提交 index.js 与 collections/*.js。
- 防盗链:`<meta name="referrer" content="no-referrer">`。

### 配置落成真实文件(09:47–09:52)
- `.github/workflows/update-data.yml`(**必须设 TZ=Asia/Shanghai 且开启 Actions 写权限**)、`.gitignore`(assets/data/*.js 只匹配一层以免误伤 collections)。
- 注意标准目录是 `.github/workflows`,非 workers。

### 目录结构整理(09:52)
- 采集管理代码全部移入 `collector/`(generate.py、server.py、backup_data.py、collect.html);部署文档移入 `docs/`。
- 根目录只保留 README.md 一个文档,展示页三模板与 assets 保留根目录(否则 GitHub Pages 失效)。
- server.py 静态托管根=项目根,`/collect.html` 映射到 `collector/collect.html`(旧链接不失效)。

---

## 七、页面体验迭代(2026-11-25 10:25 – 11:09)

### 封面遮挡修复(10:25–10:33)
首页卡片封面左下角日期 badge 与底部日期重复且遮挡封面 → 封面不再放日期标签,日期统一由卡片底部显示。内联 badge 需显式覆盖公共 style.css 旧规则(top+bottom 同时生效会把徽标拉成竖条)。

### 多渠道结构优化(10:33)
- 主页:统计区加「来源渠道」数;封面左下角平台徽标(B站);平台筛选 chips 动态生成(单渠道隐藏、多渠道自动出现);标签筛选 chips(单元 tags 并集按次数取前 8)。
- 子页面:统计/详情加「最近采集」(updated 字段);「来源:平台·UP主」行;「标签」行;页脚文案改「各平台」。
- 多渠道预留全部数据驱动,接入抖音/视频号等新渠道零代码改动。

### 嵌播分析与命名(10:39)
- 嵌入播放分析:推荐 B站官方 iframe(`player.bilibili.com/player.html?bvid=xxx`),合规、改动小;需保留跳转兜底(部分创作者关闭外链权限)。→ 待办,见 TODO.md
- 命名推荐:「片单集」最贴定位(主题→一页清单),备选 拾集 / 主题片单志 / 合集小站 / 猎片。→ 待办,见 TODO.md

### 播放量隐藏 + 标签采集(10:48)
- 播放量是渠道平台数据,全站隐藏不显示(series 卡片角标、single 大图角标与播放量详情行删除;数据仍保留在 videos 里仅不展示)。
- 采集时获取标签:collect_by_url 调标签接口取视频标签(失败不阻断);collect_topic 暂用关键词兜底;标签用于首页筛选。

---

## 八、正式标签 + 日期格式统一(2026-11-25 11:09 – 11:26)

### 标签体系升级
- **接口修正**:`x/web-interface/archive/tags` 已失效(404),改用 `x/web-interface/view/detail/tag?bvid=`(主)+ `x/tag/archive/tags?bvid=`(备)双端点依次尝试。
- **series 取真实标签**:采集时对系列最新一期视频请求一次标签接口(仅 1 次避免限流),单元 tags=正式视频标签(空则关键词兜底)。
- **存量回填**:9 个单元全部按各自最新一期视频抓取正式标签(如 文言文/动画文言文;拼音拼读/实用工具/网站推荐;Spring AI/大模型开发 等)。
- **首页卡片**:标签独立成一行(`.tag-line`,胶囊样式,`-webkit-line-clamp:2` 最多两行截断),底部行只留期数+日期。

### 日期格式全站统一 yyyy.mm.dd
- generate.py normalize:date 改 `%Y.%m.%d`(零填充);merge_videos sort_key 正则兼容新旧两种格式。
- 存量迁移:全部 videos[].date 与单元/索引 latest 由「X年X月X日」转「YYYY.MM.DD」。
- 页面:首页「最近更新」`replace(/-/g,'.')`;series/single 的 fmtDate 输出 yyyy.mm.dd(补零)。

### 验证(11:26 完成)
Chrome 无头截图三页面全部正常:首页卡片标签独立行两行截断、日期正确;series 统计/标签行/时间跨度正确;single 发布/采集日期与正式标签正确。数据一致性检查无异常项。

---

## 九、文档化(2026-11-25 11:28 – 11:34)

- 11:28:工作日志落地为 `docs/project/WORKLOG.md`(即本文档)。
- 11:34:待办单列为 `docs/project/TODO.md`;全文补充精确到分钟的处理时间。

---

## 十、待办闭环:页内播放 + 网站更名(2026-11-26 00:05 – 00:12)

### 页内嵌入播放(00:08)
- `single.html` 播放区按平台分支:B站且有 BV 号 → 官方 iframe
  `player.bilibili.com/player.html?bvid=<BV>&autoplay=0&danmaku=0&high_quality=1&as_wide=1`;
  其他渠道或缺少编号 → 保留封面跳转(图文类内容无播放器)。
- 新增 `.player-frame`(16:9 自适应容器)与 `.player-fallback`;兜底链接「前往 B站 观看 →」,应对部分 UP 主关闭站外播放。
- 合规说明:只用官方嵌入播放器,不解析视频流。

### 网站更名 → 「集页」(00:11)
- 需求变化:后续要接公众号、小红书图文(文案页),原名偏视频定位。
- 候选:集页 / 拾集 / 集录 / 清单集,用户选定 **集页**(一集一页,「集」对应视频合集、「页」对应图文页面)。
- 替换范围:generate.py 的 `window.SITE`、`assets/data/index.js` 的 SITE 块、三页面 title/品牌、collect.html、style.css 注释、README 标题简介。
- 文案同步多渠道:首页副标题「视频与图文(公众号、小红书等)」;三页面页脚「内容来自各平台公开投稿或发布」;采集页「生成子页」→「写入采集单元」。
- 遗留:`topics/*.html` 旧架构页面未改(不被引用,计划随旧数据一起清理)。

### 新增待办
- 接入公众号 / 小红书渠道采集(数据模型与页面层已就绪,需补各渠道采集适配)。

---

## 十一、开发进度与完整性审计(2026-11-26 00:23)

### 检查范围与结果
- **代码**:generate.py / server.py / backup_data.py 语法检查通过;三页面与采集页标题、品牌名均为「集页」,旧名无残留(除旧架构 topics/ 目录)。
- **数据**:9 个单元全部通过一致性校验——索引与数据文件的 count / type / latest / tags 完全一致;日期均为 yyyy.mm.dd;播放地址均为干净 BV 链接;无缺封面、无空标签。
- **页面逻辑**:single 页 iframe 分支、页脚文案、动态 title 已更新;series 动态 title 补站名。
- **文档**:README、WORKLOG、TODO、DEPLOY、GITHUB-PAGES 齐全;TODO 两条历史待办已闭环。
- **路由与接口**:index / series / single / collect / 样式 / 索引 / 单元数据 / api/health / api/topics 全部 200。

### 发现并修复的问题
1. **采集页与接口全部 404(严重)**:`server.py` 重构时把 `translate_path / log_message / end_headers / do_GET / do_POST` 等请求处理方法误放进 `ReusableTCPServer`(服务器类),`Handler` 只剩 `__init__`,实际请求走的是 `SimpleHTTPRequestHandler` 默认行为 → `/collect.html`、`/api/health`、`/api/topics`、`/api/collect` 全部 404,采集页不可用。
   - 修复:把全部处理方法移回 `Handler`,`ReusableTCPServer` 只保留 `allow_reuse_address = True`。
   - 验证:8 条路由全部 200,`/api/health` 返回 `writable:true`、`role:full`,`/api/topics` 正常返回 9 个单元。
2. **`.gitignore` 缺失**,导致 `__pycache__/*.pyc`、`.DS_Store`、`backups/*.zip` 共 11 个文件被仓库跟踪 → 重建 `.gitignore` 并 `git rm --cached`(本地文件保留)。
3. **动态 title 不带站名**:series 为「· 视频合集」、single 为「· 单条精选」→ 统一为「系列合集 · 集页」「单条精选 · 集页」。
4. **远程多出 1 个提交**:`Create CNAME`(自定义域名 `resource-collect.ximyan.com`),已 `pull --ff-only` 快进合并;CNAME 文件保留在仓库根目录,勿删。

### 遗留(未处理,已记入 TODO)
- `topics/*.html`(9 个旧架构页面)与 `assets/data/*.js`(9 个旧根数据文件)已不被引用,建议后续清理。

---

## 十二、多渠道采集 + 页面结构改造(2026-11-26 07:20–08:35)

### 07:20–08:00 公众号 / 小红书渠道接入(承接上一轮)
- 新增 `collector/platforms.py` 适配层:`detect_platform` 识别 B站 / 公众号 / 小红书;`fetch_wechat` 解析文章页(`msg_title` / `nickname` / `og:` 系列 / 发布时间);小红书走分享链接解析,被风控时抛 `PlatformError` 并提示手工补录;`extract_urls` 从分享文案批量提链接。
- `generate.py`:条目标配 `platform` / `kind` / `key` 三字段,去重键统一为「平台:平台内 ID」;新增 `--batch` 批量链接采集与 `--manual-*` 手工补录参数;存量 9 单元回填三字段(幂等)。
- 页面层:首页平台徽标配色、系列页/详情页平台标识与「图文」标记、采集页新增批量与手工补录面板。

### 08:00–08:10 采集默认方式 + 列表截断 + 首页入口 + 详情页模板
1. **采集任务默认按链接采集**:Tab 顺序改为「按链接 / 批量 / 按主题」,默认选中链接模式,表单初始态与 `setMode('url')` 对齐。
2. **合集页只展示最近 20 条**:`series.html` 按时间倒序取前 20 条渲染,底部虚线提示条「已显示最近 20 条,共 N 条 → 查看全部内容」。
3. **新增 `list.html` 全部内容页**:关键词 / 作者 / 平台三方筛选 + 排序(最新、最早、标题)+ 分页(每页 12 条,首尾页 + 当前页邻页的省略式页码);卡片带平台角标,支持从合集页带 `?q=` 跳转。
4. **首页导航去掉采集入口**:右上角改为「一集一页 · 持续更新」,采集入口链接移到页脚提示文案里。
5. **详情页按渠道分模板**:`single.html` 拆成四套——B站视频(双栏 + 官方 iframe)、公众号文章(单栏阅读版式 + 绿色 CTA)、小红书笔记(图左文右 3:4 + 红色 CTA)、其他渠道兜底(封面 + 双栏);模板内覆盖 `--brand` 跟随渠道色。

### 08:11–08:20 卡片跳站内详情 + 多集导航
- 需求:集合页点卡片不再跳源平台,改为站内详情;多集内容在详情页提供上一集 / 下一集 / 全集列表。
- `series.html` / `list.html` 卡片链接改为 `single.html?id=<单元>&k=<条目键>`。
- `single.html` 支持 `?k=`(条目键)与 `?i=`(下标)定位条目;按发布时间升序作为「第 1 集 → 第 N 集」固定顺序,渲染 `.ep-nav`(上一集 / 第 N / M 集 / 下一集)与 `.ep-list`(全集列表,当前集高亮、容器自动滚到当前集)。
- 顺带修复:`save_collection` 未把 `updated` / `latest` 写进单元数据文件,导致新采集单元在页面显示「采集于 —」——改为写文件前统一回填。
- 顺带修复:小红书模板的渠道胶囊在纵向 flex 里被拉伸成整行,加 `align-self: flex-start`;网格卡片因标题行数不同高度不齐,`.video-card` 改 flex 列 + `.meta` 自动吸底。

### 08:22–08:28 采集页表单收拢
- 必填项(url / 批量 / 关键词)直显;显示标题、单元 ID、UP 主、搜索页数、手工补录、预览模式全部收进「可选设置」折叠区(默认收起)。
- 主按钮上移到必填项下方;采集失败时自动展开可选设置,便于立刻手工补录。

### 08:29–08:35 上下集显示短标题
- `shortTitle()` 去掉开头「【第 N 期】」标记与合集同名前缀(如「每天挖掘一个神奇网站:xxx」→「xxx」),超过 26 字截断。
- 上一集 / 下一集按钮改为两行:方向标签 + 目标集短标题(单行省略),中间保留「第 N / M 集」。

### 验证
- `py_compile` 通过;真实项目路由 index / series / list / single?k / collect / api-health 全部 200。
- DOM 校验:合集页 20 张卡片且 href 为 `single.html?id=…&k=…`;详情页 `第 19 / 24 集`、上下集短标题正确、全集列表 24 条;多平台合集列表页出现平台筛选与作者下拉。
- 截图校验:合集页截断提示、全部内容页分页、公众号文章版式、小红书笔记版式(B站播放器版)、采集页折叠表单、上下集按钮两行布局。

### 08:50–09:08 批量标题必填 + 采集记录回填 + 仅改标题
- **批量采集「显示标题」升为必填**:粘贴链接即按链接数与渠道自动生成默认值(如「公众号 / 小红书 · 3 条合集」),可手动改写;切采集方式时自动生成的旧值会被清掉,不会带到其他方式。
- **记录每次采集的填写信息**:每次采集把表单内容写进单元(`intake` + `runs`,保留最近 20 次)——采集方式、原始输入、显示标题、UP 主、页数、手工补录、时间、本次新增/更新统计;内容无变化时也留一条记录并同步索引里的最近采集时间。
- **采集页拆成「新建采集 / 重新采集」两种状态**:默认新建,只有从已有单元列表点「重新采集」才进入重新采集态——带出上次填写的全部信息,但**不自动提交**,由用户确认后再采;顶部提示条可「退出重新采集」。
- **仅更新标题**:重新采集态下,标题可改后直接重新采集,也可点「仅更新标题(不重新采集)」只改显示标题;列表里不再有改标题入口,也不会一点就重采。
- **表单收拢**:单元 ID 输入框从「可选设置」移除(新建时不手填 ID,避免误覆盖已有单元),新建态下拉起「仅更新标题」按钮。
- **接口**:新增 `GET /api/intake?id=`(上次填写信息 + 最近记录;老单元用现有条目链接回填批量输入)、`POST /api/title`(只改标题,索引与数据文件同步);`/api/collect` 写入 intake,批量缺标题直接 400;`/api/topics` 增加 `last_at` / `last_mode_label`。
- **索引保持精简**:`index.js` 只存最近采集时间与方式,`intake` / `runs` 只落在 `assets/data/collections/<id>.js`。
- **验证**:接口五项通过(读取回填、只改标题、空标题拒绝、缺标题 400、不存在单元 404);页面实测新建态无「仅更新标题」、列表只剩「显示中 / 重新采集」、重新采集态回填正确、默认标题与时间格式(`yyyy.mm.dd HH:MM`)正确。

### 09:20–09:32 重新采集默认展开可选设置 + 下线不显示
- **可选设置默认展开**:进入「重新采集」态时自动展开「可选设置」(UP 主 / 搜索页数 / 手工补录 / 预览模式),方便核对上次补录信息后再执行;「退出重新采集」或「清空」回到新建态时恢复折叠。
- **新增「下线不显示」**:重新采集态按钮行为「确认重新采集 / 清空 / 仅更新标题 / 下线不显示」;点它把该单元从首页与聚合列表撤下,数据完整保留,按钮随即变「重新上线显示」,可一键恢复。走既有 `POST /api/toggle`,不采集、不动内容。
- **回填接口补状态**:`GET /api/intake` 的 `unit` 增加 `enabled`,重新采集态据此决定按钮文案与动作方向。
- **单条单元回填修正**:老单元既无采集记录又无 `keyword` 时,按链接采集改用现有条目的原链接回填,不再留空。
- **验证**:接口实测 `enabled` 随开关变化;页面实测重新采集态 `details.open === true`、四个按钮同排不换行、下线后状态提示与列表项置灰、重新上线恢复、退出后恢复折叠;`py_compile` 与内联 JS `node --check` 通过。

### 09:45–10:42 按主题采集支持渠道多选
- **渠道多选 UI**:「按主题采集」新增 B站 / 公众号 / 小红书 三个可多选项,默认只选 B站;未选任何渠道时前端拦截;渠道选择写入 `intake.channels`,重新采集原样回填(老单元默认 B站),顶部提示条显示本次渠道。
- **公众号主题采集**:`platforms.py` 新增 `search_topic()`——先用搜索引擎 site: 检索拿候选链接,再逐条 `fetch_wechat` 抓真实标题/作者/日期/封面。实测单主题 8 条文章全部解析成功。
- **小红书主题采集**:小红书正文需登录,只收录搜索引擎给的笔记标题 + 原文链接,以笔记 ID 去重;360 搜索能拿到直链,结果相关性有限,日志会提示核对。
- **多引擎兜底**:搜索引擎会间歇性风控——百度移动 / 百度网页 / 搜狗(公众号)、360 / 百度移动 / 百度网页(小红书)顺序尝试,任一有结果即停;全部失败时把各引擎失败原因汇总给用户,引导改用按链接 / 批量采集。
- **合并入库**:`collect_topic` 新增 `topic_channels` 参数,三渠道结果按 key 去重合并进同一个单元;source.platform 单渠道显示平台名、多渠道显示「多平台」,新增 `platforms` 清单供首页按任一渠道筛选;slogan 与标签随图文内容调整;命令行新增 `--channels`。
- **顺带修复**:首页所有 `.chip` 共用一个处理器,导致点平台筛选时把 `currentFilter` 置空、结果永远为空;改成只处理 `[data-filter]`,平台筛选恢复可用。多平台徽标显示「多平台」。
- **验证**:公众号单渠道 / 三渠道混合(15 条:B站 6 + 公众号 8 + 小红书 1)实测写入正确;`py_compile` + 内联 JS `node --check`;浏览器实测多选提交载荷、回填全选、空选拦截、首页平台筛选命中多平台合集;截图检查三选一行排布与按钮行无溢出。

---

## 当前状态(2026-11-26 10:42)

- 站点名:**集页**;支持 B站 / 公众号 / 小红书三渠道采集;线上存量 9 个单元(7 series + 2 single),服务未常驻,采集时运行 `python3 collector/server.py 8765`。
- 四个展示页:首页 → 合集页(最近 20 条)→ 全部内容页(筛选 + 分页) / 站内详情页(按渠道分模板,多集带上下集与全集列表)。
- 采集页默认「按链接采集」,必填项直显、可选设置折叠;分「新建采集 / 重新采集」两态,重新采集只回填不自动执行,可只改标题,也可直接下线不显示(可选设置默认展开);按主题采集可多选 B站 / 公众号 / 小红书。
- 远程仓库:`github.com/penship2026/tools-resource-collect`(main),Pages 自定义域名 `resource-collect.ximyan.com`。
- 已知限制:B站搜索翻页为唯一数据源,排序波动可能漏采旧视频;公众号 / 小红书主题采集依赖搜索引擎,会间歇性风控、结果有噪声,小红书只有标题+链接;视频号仅能跳转微信观看;抖音风控未纳入。
- 待办事项:**见 docs/project/TODO.md**(旧架构文件清理)。

### 10:30–13:10 全项目评审与改造计划落档
- **评审**:按 README / docs / collector 全量代码 + 5 个页面走查,产出 `docs/project/REVIEW-20261126.md`(P0–P3 共 18 条,含实测证据)。基线 `HEAD = efff2a2`(多渠道采集已提交),`py_compile` 通过。
- **实测结论(可复现)**:`server.py` 默认静态托管把 `/.git/config`、`/backups/`、`/collector/generate.py` 都返回 200;3 个写接口无鉴权且监听 `0.0.0.0`;`index.html` / `series.html` / `collector/collect.html` 仍无 `esc()`;`.github/workflows` 不存在但 README 声称已内置。
- **评审期间并发事实**:10:01–10:26 另一侧连续修改 `generate.py` / `platforms.py` / `server.py` / `collect.html`,P0「`channels` 形参遮蔽」在评审过程中被修复,该条已标为【已修】并复测通过。
- **后续评估(三轮,均未改代码)**:服务能否取消(结论:可任务化,但浏览器直连平台 API 受 CORS 限制)、个人收藏层(localStorage + 导出导入,1.5–2 人日)、GitHub 同类项目(无完全对应,B站方向多为下载/留档,localStorage 收藏层有大量同构实现)。
- **计划**:产出 `docs/project/PLAN-20261126.md`,决策 D1–D33、里程碑 M0–M6;7 项待定逐条定稿(见计划第六章);补「页面与数据分离 / 多主题模版」分析(第七章);按「多端并发」要求新增第八章协作约定与 D34–D39。

## 当前状态(2026-11-26 13:10)

- 站点名:**集页**;支持 B站 / 公众号 / 小红书三渠道采集;存量 **11 个单元**(以 `generate.py --list` 与索引/文件一一对应校验为准;上文 10:42 记录的「9 个单元」已过时)。
- 页面共 **5 个**:首页 / 合集页 / 全部内容页 / 站内详情页 + 采集页 `collector/collect.html`;服务未常驻,采集时运行 `python3 collector/server.py 8765`。
- 远程仓库:`github.com/penship2026/tools-resource-collect`(main),Pages 自定义域名 `resource-collect.ximyan.com`。
- 当前文档:`docs/project/REVIEW-20261126.md`(问题依据)、`docs/project/PLAN-20261126.md`(决策与里程碑)、`docs/project/TODO.md`(执行)、本文件(演进记录)。
- 已知限制:B站搜索翻页为唯一数据源;公众号 / 小红书主题采集依赖搜索引擎,会间歇性风控、结果有噪声;小红书只有标题+链接;视频号仅能跳转微信观看;抖音风控未纳入。

### 13:10–13:30 M0 止血(转义 / 原子写入 / 损坏识别)
- **共享转义**:`assets/data-loader.js` 新增 `escHtml`(同时挂 `window.escHtml` 与 `CollectionLoader.esc`),`index.html`、`series.html` 全部字段改走转义;`list.html`、`single.html` 原局部 `esc` 改为调用共享实现(补上单引号);`collect.html` 新增 `esc` 与 `safePage`,单元列表的标题 / 平台 / id / page 全部转义;首页新增 `cardHref`,数据里的 `page` 仅接受站内页面路由。
- **原子写入**:`generate.py` 新增 `write_text_atomic`(同目录临时文件 + `fsync` + `os.replace`,异常清理残留 `.tmp`),`write_index`、`write_collection_file`、`set_enabled`、`--migrate` 全部改用它;覆盖前自动快照到 `backups/auto`,保留最近 10 份。
- **损坏识别**:新增 `IndexCorrupt`、`load_index(strict=)`、`index_status()`;`/api/health` 上报 `index_ok/index_count/index_error`;`/api/topics` 在索引损坏时返回 500 与具体原因,采集页据此显示原因,不再伪装成「暂无采集单元」。
- **忽略项**:`backups/` 整体忽略,并预置个人收藏导出与 `topics.local.yml`。
- **验证**:`py_compile` 通过;`--list` 11 个单元;临时数据目录实测索引正常/损坏两态、严格模式抛 `IndexCorrupt`、写入后无 `.tmp`、快照上限 10;`escHtml` 对 `<img onerror>` 与属性引号转义正确;5 个页面内联脚本 `node --check` 全通过;`/api/health` 返回 `index_ok:true,index_count:11`。

### 13:30–13:50 M1 安全(默认仅本机 / 公网口令 / 静态白名单)
- **启动方式**:`server.py` 改为 argparse,默认 `127.0.0.1:8765`;监听非本机地址但未设口令时打提示;`--api-only` 保留。
- **公网模式**:`--public` 绑定 `0.0.0.0` 且必须提供口令(`--token` / `COLLECT_TOKEN`),否则启动即退出;写接口统一校验 `X-Collect-Token`(兼容 `?token=`),无效返回 401;`/api/health` 增加 `auth` 字段,公网模式不回显本机目录。
- **静态白名单**:只放行 5 个展示页、采集页与 `assets/**`;`/.git`、`backups/`、`docs/`、`*.py`、`.github` 等返回 JSON 404。此前实测这些路径均为 200(源码、备份、git 配置可直接下载),本次已封堵。
- **采集页**:新增口令输入框(仅 `auth=token` 时显示),所有请求改走 `apiFetch` 自动附带头;遇到 401 自动露出输入框。
- **验证**:默认模式 4 个敏感路径 404、3 个正常页面 200;`--public` 无口令 exit 2;带口令时无头/错口令 401、正确口令正常;`py_compile` 与 `node --check` 通过。

### 13:50–14:20 M2 任务化(workflow + topics.yml + launchd 兜底)
- **清单驱动**:`generate.py` 新增 `--topics`(可多次指定合并)、`load_topics_yaml` 受限解析(零依赖,报错带行号)、`run_topics` 逐条执行并汇总失败;新增 `topics.yml`,收录 7 个按主题采集的已发布单元。
- **GitHub Actions**:新增 `.github/workflows/update-data.yml`——每天 UTC 23:00(北京 07:00)、可手动触发并传 pages、`concurrency: update-data` 串行、仅数据有变化时提交 `data:`。
- **本机兜底**:新增 `scripts/launchd/collect.sh` 与 `install.sh`(模板 `com.jiye.collect.plist.in`),默认每天 08:10、只采集不提交,`AUTO_PUSH=1` 才 pull/commit/push;日志进 `logs/`(已 gitignore)。plist 已生成并装载(`launchctl bootstrap`,state=not running),未立即触发采集。
- **文档**:`DEPLOY.md` 改为「形态 A 静态站+任务(推荐)/ 形态 B 本机采集台」两段式并新增 launchd 章节;`GITHUB-PAGES.md` 3.2 删除内嵌 YAML,改为指向真实文件,消除「文档说已内置、仓库缺失」的漂移。
- **验证**:清单解析 7 条;`--topics /tmp/topics-test.yml --dry-run --pages 1` 端到端通过(搜 20 条、合并 26 期、未写盘);`py_compile`、`bash -n`、`plutil -lint` 全通过。

### 14:20–15:10 M3 个人收藏层
- **新增 `assets/personal.js`**:localStorage 单键 `jiye.mine.v1`,条目级收藏 + 最小快照,单元下线仍可读;导出/导入 JSON(导入前自动导出、默认合并、替换覆盖、非法文件整体拒绝、800 条软上限、只收 http(s))。
- **页面接入**:`series.html` / `list.html` / `single.html` 卡片与详情加 ☆ 按钮(事件委托 + `preventDefault`);`index.html` 页头「公开 / 我的」开关仅在收藏 > 0 时出现,`?view=mine` 进入收藏网格并加 `noindex`,页脚常驻导入导出入口。
- **样式**:`assets/style.css` 追加收藏层样式(不新增第三方依赖,主题化时只需改 CSS 变量)。
- **验证**:13 项 node 单测通过;5 页 inline 脚本 `node --check` 通过;本地服务实测 5 页与 `assets/personal.js` 全 200。

### 15:10–16:00 M4 质量闸门
- **D13 自检**:新增 `verify_data()` / `--verify`,六类检查(索引可解析、索引↔数据文件双向对应、count、key 唯一、日期格式、开关一致)。接入 Actions 提交前与 launchd 推送前,自检失败不提交。
- **D14 回归**:新增 3 个页面结构 fixtures 与 18 个 unittest 用例(含解析器保留/去重、小红书状态树、索引损坏、原子写、自检各失败分支、CLI 冒烟);修复 `_xhs_state` 尾分号兼容。
- **D17 缓存**:页面与数据 `no-store`、CSS/JS 300 秒、图片 1 天,实测头部正确。
- **D38 文档自检**:`scripts/docs_check.py`(文件存在/口径/引用/workflow/部署章节),接入新增的 `ci.yml`。
- **D16 清理**:删 `topics/*.html`(9)与根 `assets/data/*.js`(9);`--migrate` 空转正常。`min_match`/`match_all`/`LEGACY_DIR` 因接口透传暂留,记入下轮。
- **验证**:`--verify` 11 单元 0 问题;18 测试通过;docs-check 通过;7 个本地路径 200。

### 16:00–16:50 M5 主题化(第一段)
- **token 拆分**:`:root` 的 12 个基础 token + 4 个 `--plat-*` 从 `style.css` 移到 `assets/themes/default.css` / `dark.css`;`style.css` 只保留布局。
- **切换机制**:新增 `assets/theme.js`——注册表 `THEMES`、解析顺序「`?theme=` 预览 > 本地存储 > 系统偏好」、`<head>` 阻塞注入 `<link id="theme-css">` 防闪烁、系统深色变化联动、页脚三态开关(跟随系统/浅色/深色)。
- **页面接入**:5 个页面 `<head>` 加脚本与 `<noscript>` 兜底;`PLAT_COLORS` 改用 `var(--plat-*)`。
- **校验**:`--verify` 增加单元级 `theme` 取值校验;`docs_check.py` 增加两套主题 token 对齐检查。
- **验证**:6 个主题解析用例(node)通过;本地 9 个路径 200;19 个 unittest 与 docs-check 通过。

### 17:00–18:00 D21 视图层收口
- **新增 `assets/render.js`**:`topicCard` / `videoCard` / `detail`(四渠道模板)/ `episodes` + 路由与格式化辅助函数,全部转义、配色走主题 token。
- **四页改写**:删掉各自的卡片与详情模板、`row`/`pills`/`shortTitle`/`buildEpisodeNav`、重复的 `PLAT_COLORS`/`fmtDate`,只留容器、路由、数据加载;`detailHref` 统一走 `Render.detailHref`。
- **回归**:新增 `tests/test_render.js`(10 个视图层用例)与 `tests/test_pages.py`(渲染层引用/无重复实现/内联脚本语法/node 用例);`docs_check.py` 增加页面契约检查。
- **验证**:26 个 Python 用例 + 10 个 node 用例通过;`--verify` 通过;8894 端口 9 个路径 200。

### 18:00 launchd 兜底暂停
- 按用户要求暂停本机定时任务:`launchctl bootout gui/501/com.jiye.collect` + `launchctl disable gui/501/com.jiye.collect`(持久禁用,登录不再自动加载);plist 保留,恢复方式写入 `docs/ops/DEPLOY.md`。

### 18:30–19:30 D24 数据侧解耦 + 样式优化一轮
- **D24 生产端**:`generate.py` 增 `platform_key()`(中文名/旧值 → `bilibili|wechat|xhs|multi`);四个采集分支写 key,不再写 `page`;`migrate_legacy` 清理旧 page 字段。
- **D24 归一**:新增 `--normalize`(幂等 + `--dry-run`),对现有 11 个单元/索引执行一次,剥离 page、platform 转 key;`--verify` 增「不得含 page」「platform 必须合法 key」两类检查。
- **D24 展示端**:`server.py` 用 `unit_page()` 按 type 推导路由、API 把 key 翻成中文;`render.js` 增 `platKey`/`platLabel`,`platColor` 同时兼容 key 与旧中文;首页 chips 值用 key、显示用中文;`series`/`list`/`single` 平台判断全部走 `Render.*`。
- **样式优化(M5 第二段)**:两套主题补字号/间距/圆角/悬停阴影/顶栏底色/hero 光晕 token;`style.css` 改毛玻璃顶栏、渐变品牌标、hero `clamp` 排版、卡片 hover(阴影+封面轻微放大)、聚焦外环、`prefers-reduced-motion` 与移动端断点、页脚紧凑化;四页内联样式同步 chips/徽标/角标/主按钮;修复收藏星标压住卡片右下日期的问题(`.video-info .meta` 预留 34px)。
- **验证**:29 个 Python 用例、10 个 node 用例、`--verify`(11 单元 0 问题)、`docs_check.py` 全通过;Chrome 无头截图检查首页/列表页/深色模式渲染正常;本地 6 个路径 200。

### 19:40–20:30 D15 收口 + D16 剩余清理
- **D15**:新增 `_finalize_unit()` 作为采集单元写盘唯一出口(组装字段 + 记录填写信息 + 原子写 + 重建索引);合集/图文单条/批量/B站单条四个分支改为调用,删掉各自重复的 dict 与 `attach_intake`/`save_collection` 调用。
- **D16 死参数**:`min_match`/`match_all` 全链路删除(CLI、`collect_topic`、`pick_series`、`title_match`、`server.py`);`title_match` 收敛为单一规则。
- **D16 legacy**:删 `LEGACY_DIR`、`migrate_legacy()`、`--migrate`;`load_collection_data()` 去掉旧根目录回退;README/DEPLOY 旧版迁移章节同步改为「已清理」。
- **验证**:31 个 Python 用例(新增 2 个)、10 个 node 用例、`--verify`、docs-check 全通过;`--help` 无遗留参数;服务端三个接口冒烟正常(collect 返回业务错误而非崩溃)。

### 20:40–21:30 主题扩展(科技 / 学院 / 古典)
- 新增 `assets/themes/tech.css` / `campus.css` / `classical.css`,与 default/dark 共用 29 个 token;新增 `--font-sans`/`--font-display`,正文与标题分别引用,学院/古典风启用衬线标题。
- `theme.js` 注册 5 套主题、页脚 6 项切换并允许换行;`generate.py` 的 `THEME_NAMES` 同步;`docs_check.py` 主题检查改为全量 token 对齐 + 注册表覆盖;新增页面测试防「加了 css 切不到」。
- 验证:32 个 Python 用例、10 个 node 用例、`--verify`、docs-check 通过;截图检查三套新主题与页脚切换器渲染正常。

### 21:40–22:20 科技风重做 + 二次元主题
- 反馈 `tech` 与 `dark` 太像 → 科技风改为靛蓝黑底 + 青/品红霓虹 + 网格底纹 + 近直角 + 霓虹描边,与深色明确区隔。
- 新增 `assets/themes/anime.css`:樱花粉/天蓝渐变、大圆角、柔和彩影、圆体标题;注册为第 6 套,页脚 7 项切换。
- 同步 `THEME_NAMES`、页面主题数量基线、README/GITHUB-PAGES 文案;PLAN 追加 10.5(D42)。
- 验证:32 个 Python + 10 个 node 用例、`--verify`、docs-check 通过;截图对比通过。

### 22:40–23:30 布局 token 化清单落档 + 我的页仅收藏/自定义标题
- PLAN 追加第十一章「布局 token 化清单」:重复声明冲突 10 处、五组 token 建议值、主题级与结构级边界、实施顺序与验收矩阵。
- `?view=mine` 只渲染本机收藏;修复组件 `display:grid/flex` 盖掉 `[hidden]` 导致公开网格仍显示的缺陷,新增 `[hidden] { display:none !important }`。
- 我的页标题可自定义(✎ 行内编辑,Enter/失焦保存、Esc 取消,上限 20 字,存 `jiye.mine.title.v1`,同步浏览器标题);新增页面契约测试。
- 验证:33 个 Python + 10 个 node 用例、`--verify`、docs-check 通过;截图确认我的视图无公开内容。

### 23:40–24:10 科技风改为拉勾风格
- 按反馈把 `tech` 从赛博霓虹改为拉勾式浅色科技风:浅灰底、白卡片、拉勾绿 `#00b389`、细分隔线、8px 圆角、轻阴影,间距收紧。
- 与 default 的差异集中到主色/圆角/间距/阴影,和 dark 不再同色系;token 数量与对齐检查不变。
- 验证:截图对比 tech/default 通过;32 个 Python + 10 个 node 用例、`--verify`、docs-check 全通过。

### 00:10–00:50 我的页设置(名称 + 专属主题)
- 我的页头部在导出/导入后新增「设置」面板:收藏页名称 + 我的主题。
- 我的主题独立存储 `jiye.mine.theme.v1`,只在 `?view=mine` 覆盖公开主题;公开页与页脚主题切换不受影响,`?theme=` 预览优先级最高。
- 面板下拉由主题注册表生成,保存同步标题与 document.title,支持取消/Esc;补充页面钩子用例(34 Python + 10 node 全通过)。本次仅本地提交,未推送。

### 01:00–01:35 我的页 hero(标题/副标题可自定义)
- 我的页顶部改为公开首页同构 hero:大标题 + 副标题 + 收藏数,右侧导出/导入/设置,≤720px 上下堆叠并加分隔线。
- 副标题落 `jiye.mine.subtitle.v1`(60 字上限,留空恢复默认);设置面板增加「页面副标题」与恢复默认;保存后 hero 即时刷新。
- 验证:自定义标题/副标题截图通过,面板回填正确;34 Python + 10 node 用例、docs-check 通过。仅本地提交,未推送。

### 01:45–02:15 我的页标题/副标题支持换行
- 设置与行内编辑由单行 input 改成 textarea;标题上限 40 字、副标题 120 字(含换行),可纵向拖拽。
- hero 加 `white-space: pre-line` 保留换行;✎ 绝对定位到标题右上,修复多行时图标落在末行右侧;Enter 换行、⌘/Ctrl+Enter 保存。
- 浏览器标签用 docTitle() 压成单行;截图验证两行标题/副标题布局正常;全套用例与 docs-check 通过。仅本地提交,未推送。

### 02:20–02:45 我的页 hero 对齐公开首页
- 定位间隙过大根因:`white-space: pre-line` 加在 h2 上,把 HTML 缩进换行渲染成空行。
- 改为只在 `#mine-title` 上保留换行;标题字号/行高/字距与 `.hero h1` 一致,副标题间距/字号/行高与 `.hero .sub` 一致。
- 与公开首页并排截图比对通过;用例与 docs-check 全通过。仅本地提交,未推送。

### 02:50–03:10 「我的」入口名称可自定义
- 顶部「公开 / 我的」开关去掉收藏数,只显示名称;名称落 `jiye.mine.switch.v1`(12 字上限,留空恢复「我的」)。
- 设置面板新增「「我的」入口名称」行与恢复默认;保存后同步刷新开关按钮文本。
- 收藏数仅在 hero 统计展示;显隐仍按收藏数为 0 时隐藏。用例与 docs-check 通过。仅本地提交,未推送。

### 03:15–03:35 「公开」入口名称也可配置
- 顶部开关两个按钮都支持改名:公开 `jiye.mine.public.v1`、我的 `jiye.mine.switch.v1`,各 12 字、留空恢复默认。
- 设置面板新增「「公开」入口名称」一行并带恢复默认;保存后两个按钮文本同步刷新;静态按钮文案去掉「0」。
- 截图验证「全部 | 待看」;用例与 docs-check 通过。仅本地提交,未推送。

### 03:40–04:10 我的页恢复筛选
- 我的页加回与公开首页同构的筛选条:类型(全部/系列/单条)+ 标签 chips + 搜索,复用 `.filter-bar/.chip` 样式。
- 类型与标签从 `COLLECTION_INDEX` 对应单元推导;筛选只作用于渲染,统计切换为「筛选出 N / M 条」,不写 localStorage。
- 3 条测试收藏验证 系列=2、标签计数、统计正确;用例与 docs-check 通过。仅本地提交,未推送。

### 04:20–05:00 合集整卡收藏
- 确认合集没有收藏入口;在线首页主题卡片右下角加 ☆,快照 key 用 `__series`、kind 用 `series`,与条目收藏互不覆盖。
- 「我的」对 kind=series 渲染为合集卡(链接 series.html?id=,meta 加「合集」胶囊);星标避开右上角「合集/单条」标记。
- 点击验证写库与切星正常;node 用例 11 个、Python 34 个、docs-check 通过。仅本地提交,未推送。

### 05:10–06:20 B站分P/合集目录
- 核实 view 接口字段:pages 提供分P,ugc_season 提供合集与分节集列表;浏览器直连受 CORS/风控限制,故走采集端落数据。
- 采集端加 bili_parts/bili_season 与 --enrich-bili;guwen-animation 10 条视频补全(最多 15 P)。
- 详情页全集列表下方新增分P目录/所属合集,内链已收录集、外链未收录集;无数据不渲染。node 12 例、Python 35 例、verify/docs-check 通过。仅本地提交,未推送。

### 06:30–07:10 存量数据补全合集
- 全量执行 --enrich-bili(9 个 B站单元 / 46 条视频),2 条命中 ugc_season:「鬼畜热点」53 集、「词汇学习系列」35 集。
- 截图验证详情页「所属合集」渲染正常(滚动容器与全集列表一致);测试/verify/docs-check 全通过;提交 `9b718cf` 并推送。
- 数据与文档一并提交并推送。

### 07:20–08:10 重新采集支持追加/覆盖
- 数据层新增 merge_for_mode(append 走原 merge_videos,replace 只留本次并带 removed),四处采集路径统一接入。
- /api/collect 支持 merge_mode,仅重新采集(带 unit_id)允许覆盖;CLI 增加 --replace。
- 采集页重新采集状态下出现「追加/覆盖」单选,覆盖非预览二次确认,退出重采复位为追加;单测覆盖两模式。仅本地提交,未推送。


### 08:20–09:05 详情页分集目录上移到播放区
- 重写 Render.parts 为横向 chip 条(序号/标题/时长 + data-play-*),B站模板播放器下方插入 parts-slot;有目录时不再渲染页底全集列表。
- single.html 增加 mountPartsPlayer:点分集改 iframe src 切播、当前集高亮、兜底链接与「正在播放」同步,history 记 pen;「展开全部」切两列网格。
- 12 P 与 53 集两条真实数据截图验证滑动/展开/切播;parts 的 node 用例改为 chip 断言;顺带把 3 处旧 slogan 文案改掉,并 normalize 掉一个未归一化的本地单元。仅本地改动,未推送。

### 09:10–10:05 索引排序与单条采集展开合集
- 索引写入前按 last_at 降序(缺省用 updated),新采集单元置顶;现有 12 个单元重排一次。
- 单链采集 B站 命中 ugc_season 时,用同一次 view 响应的 arc 字段生成全集合集记录,不额外请求;单元转 series、标题取合集名。
- 合集目录改存单元根 season(索引剔除),详情页用 opts.season 兜底,保证每集都能看到目录。
- 实测 53 集单链采集无重复;补全新单元 21 个分P;测试/verify/docs-check 通过。仅本地提交,未推送。

### 10:10–10:55 采集页单元列表分页
- 「已有采集单元」改为每页 10 条,底部页码与上一页/下一页;翻页滚回列表顶部,开关/重采后页码保持。
- 启动本机采集服务验证时发现 /api/topics 因 `unit_page` 未定义而 500,补齐该函数(按 type 推导 single/series 路由)。
- 12 个单元实测「第 1 / 2 页」,第一页 10 条;39 Python 用例通过。仅本地提交,不推送。

### 11:00–12:00 详情页移动端自适应与筛选区改版
- 复现 500px 下详情页播放器横向溢出:网格子项 min-width:auto 被横向分集目录撑宽;加 min-width:0、窄屏 minmax(0,1fr) 与宽度约束后播放器恢复 16:9。
- 首页/我的筛选条改为卡片式分组:类型/平台/标签各一行、虚线分隔;搜索独立一行,胶囊输入框加放大镜与聚焦光环。
- 修正类型 chip 会清掉全部筛选 active 的旧逻辑;平台/标签分组按数据自动显隐。node/Python/verify/docs-check 全通过,仅本地提交。

### 12:00–12:40 开发进度盘点
- 核对 git 历史、TODO、PLAN 与工作区:数据层/采集/展示/个人收藏/主题/工程化主线均已落地,当前 12 单元、39 Python + 12 node 用例、verify 0 问题。
- 识别遗留:采集服务单线程、单元身份靠标题匹配、索引双写、9 个存量 slogan 旧文案、intake id 未白名单、超长输入截断、移动端仅 500px 验证、5 个提交待推送。
- PLAN 新增第十五章(D60)记录完成度与收尾顺序;TODO 关闭已完成的 legacy 清理并登记遗留;README/REVIEW 同步当前状态。

### 13:00–14:10 遗留问题顺序清理(D61)
- 推送 D55–D60 的 6 个提交;直接推送仍遇 HTTP2 framing,改用 `http.version=HTTP/1.1` 成功。
- 9 个存量单元 slogan 按类型替换为「点击分集在当前页播放」/「点击进入详情页」。
- 采集服务 `ThreadingMixIn` 化;采集任务由 `COLLECT_LOCK` 串行,索引/单元/开关/改名共用 `WRITE_LOCK`。
- 单条/批量 id 改为链接派生稳定值,B站默认 BV;按主题标题匹配降为兼容回退并打印提示。
- 新增 `rebuild_index()`:索引以单元文件为唯一事实源,`created/enabled` 随单元文件保存,老数据沿用旧索引兜底。
- `/api/intake`、开关、改名入口补 `valid_unit_id()` 白名单;超长 `intake.input` 保留最近 8000 字并标注。
- Playwright 390×844 复验:详情页无横向溢出,播放器 358×201,目录在下方;首页筛选/搜索正常。44 Python + 12 node + verify/docs-check 全通过;提交 `9b718cf` 并推送。

### 14:20–15:10 对外创作过程记录（D62）
- 通读 PLAN（需求分析、D1–D61、M0–M6）、REVIEW（18 个问题）、TODO（39 项）与 WORKLOG（11-25 01:12 起时间线），抽取可公开发布的事实。
- 新增 `docs/project/CREATION-STORY-20261126.md`：600 字小红书文案、9 图分镜、完整创作过程、排期理由、做对/踩坑、资料依据。
- 新增同名单文件 HTML：阅读进度、吸顶目录、统计卡、一键复制文案、时间线、里程碑表；Playwright 1280/390 实测无横向溢出，复制按钮通过。
- README 文档索引补充；docs-check 通过。

### 15:20–17:00 设置页与板块体系开发启动（D63）
- 拍板 `pages=3`、`humanities` 默认关闭、Actions 保持 `0 23 * * *`；`run_topics` 增加 `ok/partial/failed` 契约。
- 新增 `sections.yml`（7 板块）与 `topics.yml` v2（section + must/any + enabled）；12 个存量单元补 `section` 并重建索引。
- 实现 `keyword_match` / `pick_series_multi`：must 全命中 + any 任一命中；B站与图文渠道共用。
- 新增设置页 `collector/settings.html` 及 API：保存配置、CSRF/Origin、cron 导出、立即执行、Git 预览/推送、任务查询；Actions schedule 生效时本机调度 409。
- 新增 `git_sync.py`：白名单只提交 `assets/data`，固定 `origin/main`，fetch 后 fast-forward，不 force/reset/clean。
- 新增 `pages.yml` artifact；Pages 不再直出 `collector/`，线上设置页/采集页 404。
- 验收：Python 54 例、node 12 例、verify 12 单元 0 问题、docs-check 通过；本机 HTTP 冒烟通过；Playwright 390/1280 无横向溢出、无 JS 报错。

### 17:10–17:40 真实 dry-run 联调（D63.1）
- `pages=1`：3 成功 / 4 失败；发现 `daily-website` 命中另一个 UP 主，存在作者漂移风险。
- 修复：已有单元重采时从 `source.name` 取原作者并锁定；原作者无命中时本次不更新，不切换到其他作者。
- `pages=3` 复跑：3 成功 / 4 失败，作者漂移已阻止；`daily-website`、`英语启蒙必备`、`SpringAI` 均锁定原作者。
- 仍失败：`大模型对比`、`跟着动画学古文`、`最好的AI数字人项目`（60 条候选中无 must 全命中）；`数学思维启蒙动画` 原作者无命中，按作者锁阻止更新。
- 全程 `--dry-run`，未写数据；Python 55 例通过。

### 18:05–18:20 放宽三个主题关键词（D63.2）
- `大模型对比` → must `大模型` + any `对比/评测/横评`；`跟着动画学古文` → must `古文` + any `动画/小古文/动画片`；`最好的AI数字人项目` → must `AI数字人` + any `项目/虚拟人/数字人`。
- 数学主题关键词不动，作者锁保持严格，不提供解锁入口。
- `pages=3` 复跑：仍是 3 成功 / 4 失败；4 个失败均变为“原作者本次无命中，作者锁阻止切换”，关键词不再是唯一原因。
- 结论：在作者锁严格模式下，这 4 个存量单元只能等原作者更新；未写盘。

### 18:35–18:50 设置页支持局域网访问（D64）
- 新增 `--lan`：绑定 `0.0.0.0`，启动时打印局域网 IP 与设置页地址。
- 修复设置页 Origin 白名单：原来只允许 127.0.0.1/localhost，手机用局域网 IP 打开后会保存/执行 403；现允许内网 IP 和 `.local` 主机名。
- 更新设置页提示、README 与部署文档；新增 `tests/test_server.py`，共 59 例通过。
- 冒烟：`GET /api/settings` 7 板块/7 主题；带 `Origin: http://192.168.1.23:8765` 的 `POST /api/git/preview` 正常返回。
- 安全边界：`--lan` 无口令，只适合可信 Wi-Fi 临时使用；公网仍用 `--public --token`。

### 19:20 设置页卡片收缩/展开（D65）
- 板块卡片与主题卡片支持点击标题栏收起/展开，折叠状态写入 localStorage，刷新后保留。
- 顶部新增“全部收起 / 全部展开”，同时控制所有板块与主题卡片。
- 手机端顶栏自动换行；折叠后隐藏板块说明等元信息，避免标题挤压。
- 内联脚本 `node --check` 通过，服务页面可正常读取新结构。

### 19:55 设置页默认收起与填写说明（D66）
- 折叠状态模型改为“默认全部收起，只记录展开项”；首次打开或清除本地状态后，板块与主题卡片全部收起。
- 顶部按钮默认显示「全部展开」，可一次展开所有板块与主题。
- 新增独立填写说明页 `collector/settings-guide.html`，覆盖板块、主题、关键词、作者锁、保存、定时、Git 与常见问题。
- 设置页顶部增加「填写说明」入口；服务静态白名单同步放行说明页及 `/settings-guide.html` 别名。
- 浏览器验证：说明页与设置页均 200，设置页默认输出 `is-collapsed` 卡片。

### 20:40 卡片级编辑与保存（D67）
- 设置页增加卡片“编辑 / 保存本卡 / 取消”：默认只读，点编辑后展开并启用字段。
- 新增 `PUT /api/settings/sections/{id}` 与 `PUT /api/settings/topics/{id}`：只合并一张卡片、只写对应 YAML，并做全量校验。
- 主题卡片补标题与归属板块编辑；单卡保存只更新当前卡片，其他未保存改动保留。
- 删除仍走整页保存；“保存设置”继续作为批量保存入口。
- 单卡保存失败在卡片内显示错误；成功后全局状态提示。
- Python 63 例通过；`node --check` 通过；真实 API 冒烟只改目标卡片。

### 21:10 渠道多选与板块排序（D68）
- 主题渠道从逗号分隔文本框改为 B站 / 公众号 / 小红书多选标签，取消全部渠道时阻止保存。
- 板块卡片按 `order` 升序渲染；排序值改完离开输入框后立即重排，保存本卡与整页保存后同步排序。
- 底部按钮改为「保存全部改动」，仍用于批量保存和删除板块/主题落盘。
- 说明页同步更新渠道多选、排序重排和批量保存说明。
- Python 64 例通过；内联 JS `node --check` 通过。

### 21:25 板块与主题独立搜索/展开（D69）
- 板块区与主题区各自增加搜索框和「全部展开 / 全部收起」按钮，互不影响。
- 板块支持按名称、id、说明、年龄段搜索；主题支持按标题、id、归属板块、关键词、渠道和启用状态搜索。
- 搜索只过滤当前页面卡片，不改变保存内容；结果数量显示为「命中/总数」，无结果时展示空态。
- 顶部按钮改为「整页展开 / 整页收起」，保留全页控制。
- 说明页补充搜索与独立展开规则。
- Python 65 例通过；内联 JS `node --check` 通过。

### 21:40 区域级收缩/展开（D70）
- 板块区与主题区标题栏可点击，点击后整区收起/展开；收起时只保留标题和数量，搜索、卡片、按钮全部隐藏。
- 区域收起状态独立记录到 localStorage，刷新后保留；与卡片内部收缩互不影响。
- 去掉顶部「整页展开」按钮，避免和区域控件混淆；区域内的「全部展开 / 全部收起」仍只控制本区卡片。
- 说明页同步说明区域标题点击与卡片标题点击的区别。

### 21:55 板块卡片分页（D71）
- 板块卡片超过 10 条时分页显示，每页 10 条；提供上一页 / 下一页、当前页与总条数。
- 搜索后按过滤结果重新分页并回到第 1 页；无结果时隐藏分页。
- 区域「全部展开 / 全部收起」按过滤后的全部板块生效，不只当前页。
- 新增板块后自动跳到该板块所在页。
- Python 65 例通过；内联 JS `node --check` 通过。

### 22:20 新增板块/主题改为页面表单（D72）
- 新增板块、新增主题不再使用 `window.prompt` 连续弹窗，改为页面内表单弹窗。
- 板块表单可填 id、名称、说明、排序、显示；主题表单可填归属板块、名称、must、any、渠道、主题 id。
- 提交前做前端校验：id 格式与重复、名称长度、关键词数量、渠道必选、说明长度。
- 提交后自动清空对应搜索、展开区域、跳到新增卡片所在页，并立即保存本卡。
- 保存失败时保留卡片并显示原因；表单支持 Enter 提交，移动端可滚动。
- 说明页同步新增流程。
- Python 67 例通过；内联 JS `node --check` 通过。

### 22:35 新增按钮右移与区域标题吸顶（D73）
- 板块、主题的「新增」按钮从工具条移到区域标题右侧，标题栏内即可直接新增。
- 新增按钮点击时阻止事件冒泡，不会误触区域收起/展开。
- 区域标题使用 sticky 吸顶；滚动浏览长列表时标题、数量与新增按钮保持可见。
- 说明页同步新增按钮位置与吸顶行为。
- Python 69 例通过；内联 JS `node --check` 通过。

## 十三、页面模板一期 M1：组件归一与样式分层(2026-11-27)

### 11:00–12:30 M1a 布局 token 与 10 处冲突合并
- `assets/style.css` 新增 17 个 `--layout-*` 默认值：容器宽/边距、头部高、hero、facts、栅格、卡片、封面比例、双栏、搜索框等。
- 合并首页与子页 10 处同名组件冲突：主题卡栅格 290、卡内 18px、封面 16:9、视频网格 272、视频信息 14/16/16、facts 32/24、筛选输入 10/14、角标左下 10、播放键 hover、页脚 30/0/44。
- 首页 `<style>` 整块删除，筛选、chip、主题卡、类型角标、标签行等组件上收到 `style.css`。
- 详情页接入 `--layout-detail-cols` / `--layout-article-max` / `--layout-xhs-cols`。
- 四页与公共样式重复选择器降为 0；1280 与 500 宽截图逐页比对，无结构位移；顺带修掉首页 500 宽横向溢出。
- Python 69 例、Node 12 例、`--verify`、`docs_check` 全部通过。

### 12:30–13:30 M1b 页面样式外置(D76)
- 新增 `assets/pages/series.css`、`list.css`、`single.css`，按页引用；4 个页面 `<style>` 块清零。
- 公众号/小红书渠道色改为 `--plat-wechat` / `--plat-xhs` + `color-mix` 软色，深色主题自动适配；观看按钮阴影改用 `--shadow` / `--shadow-hover`。
- 新增 `scripts/layout_lint.py`：无内联块、引用顺序、17 个 token、页级样式无渠道硬编码。
- 公众号模板截图复核：绿色渠道按钮、软底标签、阅读版式正常；首页/子页/列表/详情与 M1a 截图一致。

### 13:30–15:00 M2 版式层与页脚切换(D65/D68/D77)
- 新增 `assets/templates.js`：standard/news/magazine 三套注册，能力声明 nav/lead/bands/sidebar/toc；默认 standard。
- 新增 `assets/layout.js`：`?layout=` 预览 > `jiye.layout` > `SITE_CONFIG.default_layout` > 注册表默认；预览不落盘，手动切换写存储并清掉 URL 预览参数。
- 版式 CSS 追加在 head 末尾；文件 404/缺失时自动回退 standard，并写 `data-layout-fallback` 供排查。
- 新增 `assets/layouts/standard.css`（空基线，保证加载目标稳定）；页脚主题切换下方新增「版式」三项：简洁 / 门户 / 画册。
- 版式层只接 4 个公开页（D77），采集页与设置页不接。
- 新增 `tests/test_layout.js` 11 个逻辑用例（vm + 假 DOM）；Python 71 例通过；`?layout=news` 截图与默认页面一致，切换器高亮简洁。
- 顺带修正一期详设的「5 页接入」表述为 4 个公开页。

## 十四、页面模板一期 M3：门户版式与板块导航(2026-11-27)

- `generate.py` 新增 `sections.js` 生成与 `--verify` 比对：板块数、计数、主题归属与索引一致才通过。
- `Render.sectionNav / lead / sectionBand / breadcrumb`：门户结构由版式能力声明驱动，简洁版式不显示导航/头条/分节。
- 首页新增 `assets/pages/index.css`：板块导航吸顶横滑、头条 1 主 + 3 副、分节标题与紧凑空占位、860/600 两档断点。
- 新增 `assets/layouts/news.css`：1180 宽栏、40px hero、品牌色顶线分节；只调布局与密度，不动组件与主题色。
- `?section=<id>` 生效：hero、统计口径（收录主题/收录内容）、`document.title`、`meta description`、返回链接同步；非法/停用显示「该栏目暂未开放」。
- 板块 chips 在门户导航下隐藏；切换版式触发重渲染，结构能力即时生效。
- 修复首页漏引 `assets/data/sections.js` 导致导航与分节为空；非法板块不再重复渲染两处空态。
- `layout_lint.py` 将首页纳入页面层检查；新增 3 个视图用例（导航排序/头条 1+3/分节空态）。
- 验证：Python 71 例、Node 视图 15 例、版式逻辑 11 例、`--verify`、`docs_check`、`layout_lint` 全通过；1280 门户/板块页与 500 窄屏截图复核。

## 十五、页面模板一期 M4：画册版式与编辑推荐(2026-11-27)

- 新增 `assets/layouts/magazine.css`：960 宽栏、居中刊头、双线目录、章节编号、3:2 大图 + 两次条、空章压缩；画册首页不排空章正文，只在目录留入口（D79）。
- 新增 `site.yml` / `assets/site.js`：`load_site_config`、`normalize_site_config`、`save_site_patch`、`dump_site_yaml`；默认版式枚举、`pin/pin_at`、`hero_image` 校验；URL 只允许 https 与本机回环 http；写入共用写锁。
- 四页在 `templates.js` 前加载 `site.js`，`layout.js` 的 `SITE_CONFIG.default_layout` 生效；`?layout` 与本机 `jiye.layout` 仍优先。
- 设置页新增「站点外观」默认版式三选一；采集页单元卡片新增置顶、画册大图展开区（URL + 3:2 预览 + 用封面清除）。
- 服务端新增 `GET /api/site`、`PUT /api/site`、`POST /api/site`；`/api/topics` 带回 `pin/hero_image`；站点写接口沿用 CSRF/Origin 校验。
- 首页置顶排序按 `pin_at` 倒序，接口清单顺序不变；置顶角标、画册大图三级回退（hero_image → cover → 隐藏）。
- 修复 `site.js` 误写到 `assets/data/` 导致页面读不到；已改为 `assets/site.js` 并在 `--verify` 中比对。
- 验证：Python 74 例、Node 视图 17 例、版式逻辑 11 例、`--verify`、`docs_check`、`layout_lint` 通过；临时置顶 + 大图截图验证后已恢复为空配置。

## 十六、页面模板一期 M5：自检、CI 与验收(2026-11-27)

- `layout_lint.py` 新增注册表/CSS 对齐、`site.yml`/`site.js` 存在、页面脚本顺序、首页加载 `sections.js`、页级 CSS 硬编码颜色拦截。
- CI 增加 `node tests/test_render.js`、`node tests/test_layout.js`、`layout_lint.py`，`py_compile` 覆盖 `scripts/`。
- README 更新为四公开页 + 两工具页、外置页面样式、版式表、`?section`、`site.yml` 编辑配置与「新增版式三步」。
- 补 T9：`sections.js` 缺失时按索引 `section` 聚合导航；实截验证仍可用。
- T10：临时注入 `#123456`，自检退出码 1；恢复后通过。
- T6：Chrome CDP 实测 390/768/1280 × 6 组页面，`scrollWidth == innerWidth`，18 组全通过。
- T4/T5/T14：CDP 自动化验证查询预览不落存储、手动切换保留、主题/版式互不影响、默认版式只影响新会话。
- T1–T15 结果与证据归档 `docs/phase1/ACCEPTANCE-TEMPLATES-P1-20261127.md`。

## 十七、页面模板一期 M6：验收整改(2026-11-27)

- 子页面补板块面包屑：`Render.breadcrumb(section,title,tail)` + `Render.sectionMeta(topic)`；`series/list/single` 加载 `assets/data/sections.js`，实测三级（列表页四级）。
- 门户 `sidebar` 能力统一关闭：注册表 `news.sidebar=false`，窄侧栏明确由头条区 1 主 3 副的副卡承担；README/设计/决策 D80 同步，避免无消费方的能力声明。
- 无障碍：四页新增「跳到主要内容」与 `#main-content`；`.section-tab` 最小高 44px；首页新增视觉隐藏 `h1`「集页」，hero 改 `h2`（子页保留页面主题 `h1`）。
- 规格对齐：设计内容宽改为 news 1180 / magazine 960；头条断点按设计 ≤1080 下移；`--layout-band-cols` 接入门户分节，`--layout-lead-cols` 接入头条主栏。
- 补测试：breadcrumb/sectionMeta、站点默认版式优先级、skip link/main、首页标题层级、导航 44px。
- 验证：Python 78 例、Node 视图 19 例、版式 15 例、`layout_lint`、`docs_check` 通过；CDP 实测三子页包屑、Tab 聚焦、44px、18 组宽度无溢出；1280 首页/门户/子页截图复核。

## 十八、我的页板块导航修复(2026-11-27)

- 问题：`?view=mine` 下板块导航链接只有 `?section=`，点后丢视图参数回公开首页。
- 修复：`Render.sectionNav` 支持 `view` 选项，我的视图生成 `index.html?view=mine[&section=id]`；公开链接保持原样。
- 我的页按板块过滤收藏：新增 `mineSection` / `mineScoped` / `unitSection`，优先读快照 `section`，旧收藏回退索引；导航计数改为本地收藏数。
- 空态与统计：无收藏板块显示「该板块还没有收藏。」，有收藏时显示「该板块 N / 共 M 条收藏」。
- 验证：CDP 造 AI/K12 两条收藏，切换后均停留在我的页并各显示 1 条，工具与效率显示空态；Python 79、视图 20、版式 15、`layout_lint`、`docs_check` 通过。

## 十九、我的页入口收口与专属导入导出页(2026-11-27)

- 移除我的页顶部导出/导入/设置按钮和合并/替换单选项,我的面板只留标题、统计、筛选与收藏卡。
- 新增 `mine-io.html` + `assets/pages/mine-io.css`:导出 JSON、导入 JSON、合并/替换、导入前备份、状态反馈;数据只在 localStorage,不访问服务器。
- 新增 `#mine-footer` 独立页脚:仅「导入导出 / 设置 / 回到公开页」;公开页脚改名 `#public-footer`,采集入口只留在公开页脚。
- 我的视图收起公开首页的 lead/bands/toc/all-title,避免公开内容残留在个人面板背后。
- 主题/版式切换器注入改为 `.site-footer:not(.mine-footer)`,我的页脚不出现这两组切换。
- 验证:CDP 实测我的页无顶部入口、独立页脚无采集入口、设置可打开;`mine-io.html` 当前收藏数正确,模拟导入后 2→3;Python 81、视图 20、版式 15、`layout_lint`、`docs_check` 通过。

## 二十、我的卡片同构与详情视图延续(2026-11-27)

- 我的收藏卡改为复用 `Render.topicCard`，网格切到 `.topic-grid`；封面、平台徽标、右上角「合集/单条」、标语、标签、条数与日期与公开首页同构，右下角星标在我的页即取消收藏。
- 下线旧的 `.fav-card` 系列样式与 `.fav-del` 删除逻辑，只保留 `.fav-btn`、`.fav-detail`；避免两套卡片实现漂移。
- `Render.detailHref` / `Render.episodes` 增加 `view` 选项；`Render.breadcrumb` 在我的视图输出「我的收藏」，板块链接为 `index.html?view=mine&section=<id>`。
- `series.html` / `list.html` / `single.html` 读取 `view=mine`：品牌入口与返回链接回我的收藏；合集单条卡、全量列表入口、上下集链接均透传 `&view=mine`；我的收藏卡进入详情固定带该参数，公开保持原样。
- 验证：CDP 从我的页进入 SpringAI 合集，面包屑为「我的收藏 / AI 与智能工具 / SpringAI」，点单条后上下集仍带 `view=mine`，点板块层回到 `index.html?view=mine&section=ai` 且我的面板不丢；公开详情仍为「全部主题」。Python 83、视图 21、版式 15、`layout_lint`、`docs_check`、`--verify` 通过。

## 二十一、筛选条吸顶与默认收缩(2026-11-27)

- 主站与「我的」首页 `.filter-bar` 改为吸顶，层级低于站点头与板块导航；偏移按站点头 + 导航实际高度动态写入 `--layout-filter-top`，简洁版式与窄屏导航不吸顶时自动只算站点头。
- 吸顶后默认收成一行「筛选条件 / 展开」，点开才显示完整分组；展开后文案变「收起」，吸顶期间保持展开，离开吸顶自动复位。
- 画册版式筛选条补不透明底色，避免滚动内容穿透；400/600 窄屏沿用同一结构。
- 验证：CDP 简洁主站 61px、门户/我的 122px 吸顶；筛选条由 270/217/164px 收至 50px；展开/收起与回顶复位正常；1280 截图复核。Python 84、视图 21、版式 15、`layout_lint`、`docs_check`、`--verify` 通过。

## 二十二、导入导出页发布白名单修复(2026-11-27)

- 现象:本地访问 `mine-io.html` 返回「未对外开放的路径」;Pages 发布产物也未包含该页。
- 修复:`collector/server.py` 的 `STATIC_EXACT` 加入 `/mine-io.html`,404 提示同步;`.github/workflows/pages.yml` 的 artifact 清单加入 `mine-io.html`;GITHUB-PAGES/DEPLOY/README 页面清单同步。
- 验证:本地 18087 端口实测 `/mine-io.html` 200、`/collector/settings.html` 仍 200;Python 85、视图 21、版式 15、`layout_lint`、`docs_check`、`--verify` 通过。线上需等 Pages 重新部署。

## 二十三、重新采集支持移除当前链接(2026-11-27)

- 采集方式增加「移除当前链接」(`merge_mode=remove`),只在按链接/批量链接显示;切到按主题采集自动回到追加。
- 前端提交前二次确认,成功后显示「已移除 N 条,剩余 M 条」;预览模式只计算不写文件。
- 后端新增 `generate.remove_links()`:按 B站 BV / 公众号短链末段 / 小红书笔记 ID / 原文地址本地匹配,只删除对应条目,不重新抓取,不改原 intake,另记一条 `runs`。
- 验证:单链接、批量、主题拒绝用例通过;临时数据目录 `POST /api/collect` 实测 `removed=1,total=1`,数据文件 `count/latest` 同步。

## 二十四、主站页脚与采集单元体验收口(2026-11-27)

- 主站 `#public-footer` 收为一行版权说明,删除「采集入口」链接与「导出备份 / 导入恢复」提示;个人页脚入口不变。
- 采集单元默认每页 10 → 5;新增本地搜索栏(标题 / ID / 作者 / 平台 / 关键词 / 页面),多词 AND 匹配,过滤后回第 1 页并重算分页;清除按钮与「匹配 N / 共 M」计数同步。
- 已采集单元操作按钮从右侧竖排改为信息底部横排换行;说明文字改为三段粗体导语,统一 `--fs-xs` / 1.85 行距与顶部虚线分隔。
- 验证:Python 91 例;Node 版式 27、视图 21;CDP 1280 截图复核 5 条分页、搜索「前端」1/6、页脚仅版权。

## 二十五、我的页专属版式设置(2026-11-27)

- 我的页设置面板新增「我的版式」:跟随公开 / 简洁 / 门户 / 画册,选项由版式注册表动态生成。
- 新增本机键 `jiye.mine.layout.v1`,只在 `?view=mine` 生效;优先级 `?layout` 预览 > 我的版式 > `jiye.layout` > 站点默认;「跟随公开版式」删除本键,公开页不读取。
- 保存时清掉 `?layout` 预览参数;版式切换后复用 `jiye:layout` 事件重渲染我的内容。
- 验证:Node 版式 27 例全过;CDP 写入 magazine 后刷新 `data-layout=magazine`、CSS 为 `magazine.css`,设置下拉显示「画册」;Python 91 例。

## 二十六、顶部统计条统一与版式适配(2026-11-27)

- 首页与合集/列表子页统一使用 `facts-hero`:顶部细线、竖向分隔,数字与日期分字号;日期字段加 `fact-date`,时间跨度不再挤成正文小字。
- 共用样式放 `assets/style.css`,新增 `--layout-facts-pad` 控制列间距;宽度按内容收缩,保底 540px,避免四项统计在窄容器里掉行。
- 版式适配:简洁 1px 线左对齐;门户 2px 品牌色线、620px 基线;画册居中、540px 基线;≤600px 取消分隔并换行,数字/日期降为 20/16px。
- 验证:Python 92 例、Node 版式 27、视图 21;CDP 无缓存复核首页三版式、合集三版式与列表页统计条。

## 二十七、二期设计评审与范围收敛(2026-11-27)

- 新增 `docs/phase2/REVIEW-TEMPLATES-P2-20261127.md`：对照 `templates.js` / `render.js` / `layout.js` / `layout_lint.py` / `pages.yml` 评审二期 v1.0，列出能力漂移、主题回耦合、截图基线缺失、draft 无落点、6 套切换器溢出五个阻断项。
- `DESIGN-TEMPLATES-P2` 升至 v1.1：Spec 只保留 `nav / lead / bands / toc`，删除 `rails / timeline / theme`；补 draft 目录、原子发布、`status` 与下线回退；G3/G4/G6 改用本机 Chrome/CDP + 固定 fixture；工期改 12–15 人日 + 2–3 人日评审。
- `PLAN-TEMPLATES` 追加 D92–D95；新增 `docs/phase2/SCHEDULE-TEMPLATES-P2-20261127.md`（A0–A5 与进度台账）。
- 用户确认二期定位为「AI 增强」：补充 D96 与设计 1.3「无 AI 基线」，明确无 Key / 无 `tools/` / 断网时一期全部功能仍可用；`DESIGN-TEMPLATES-P2` 升至 v1.2。
- 追加 D97–D98：AI 可设计版式与主题；前端每类最多展示 5 套、内置占名额；新增「AI 设计管理处」控制展示清单，设计库可多于 5 套；设计升至 v1.3、排期升至 v1.2。
- 本轮只改文档，未动业务代码；基线 Python 92 例、版式 27、视图 21、`layout_lint`、`docs_check` 通过。

## 二十八、二期 A0 契约与基线落地(2026-11-27)

- 新增 `spec/layout.schema.json` / `spec/theme.schema.json`:版式只允许 `nav / lead / bands / toc`,拒绝 `sidebar / rail / timeline`;主题锁定 29 个既有 token,拒绝 `--layout-*`、选择器、外链与 `url()`。
- `assets/templates.js` 增加 `TEMPLATE_CAPABILITIES` 能力矩阵;`tests/test_spec_schema.py` 校验 schema、29 token 与 `default.css` 一一对应。
- 新增 `tests/fixtures/preview.html`(7 个板块、6 启用 + 1 空、虚构数据)与 `switch-5.html`(5+5 切换器容量样本),均不读取个人收藏。
- 新增 `scripts/shot_matrix.py`:本机 Chrome/CDP,45 张(3 版式 × 5 主题 × 1280/768/390),记录溢出、dHash、结构指纹到 `tests/baselines/p2-preview.json`;`--check` 用 4bit 容差防字体抖动。
- `site.yml` 增 `display.visible_layouts` / `visible_themes`;`generate.py` 解析、校验 1–5 套与锁定项,写入 `assets/site.js`;`layout.js` / `theme.js` 只读快照过滤,隐藏/下线 key 回退默认。
- 5 套版式或主题时页脚改下拉,≤4 套保持按钮;个人设置继续用下拉;`scripts/check_switch_fit.py` 在 390px 验证 5+5 为 0 溢出。
- 修复画册版 390px 统计条 540px 固定宽度导致的 166px 横向溢出;`magazine.css` 在 ≤600px 改为 100% / max 540px。
- 调整 5 个公开页脚本顺序为 `site.js` → `theme.js`,避免首屏按全量 6 套主题渲染。
- 新增 `tools/ai-template/drafts/`(草稿仅本机、`.gitignore`),无 AI 时 `tools/`、Key、网络都不参与运行。
- 验收:Python 101 例、版式 34、主题 12、视图 21、`layout_lint`、基线 45 张、5+5 容量、`unset AI_*` 与移除 `tools/` 回归全过。

## 二十九、二期 A1 双编译器(2026-11-27)

- `tools/ai-template/compiler.py`：手写 JSON Schema 子集校验，覆盖版式/主题全部字段；拒绝 `sidebar / rails / timeline / theme`、未知字段、越界值、缺/多 token。
- 版式编译：选定 archetype 基座改写为新 key，叠加密度、列数、封面比、首屏比例、副卡数、导航吸顶、描述/标签/更多链接开关与 3 段响应式；输出不带直接颜色，`!important` / `@import` / `url()` 一律拒绝。
- 主题编译：固定 29 token 白名单顺序，只输出 `:root` + `color-scheme`；同一 Spec 默认不写时间戳，两次编译字节一致。
- `tools/ai-template/theme_lint.py`：只允许一个 `:root` 块、29 token 齐全、无 `--layout-*`、无外链；检查 `text/bg ≥4.5`、`text-sub/surface ≥4.5`、`brand/bg ≥3`。
- `tools/ai-template/cli.py`：`validate` / `compile` / `lint`；`compile` 输出 `<key>.css` + `<key>.registry.json`，默认写 `drafts/<key>/`；`--timestamp` 才写生成时间。
- 示例 Spec：`tests/fixtures/specs/layout-news-dense.json`、`theme-mist.json`；手动编译分别产出约 3.3KB / 1KB。
- 验收：Python 110 例（新增 9 例编译器）、版式 34、主题 12、视图 21、`layout_lint`、基线 45 张、5+5 容量全过；`validate` / `compile` / `lint` CLI 冒烟通过。

## 三十、二期 A2 生成管线(2026-11-27)

- 新增 `tools/ai-template/adapters/openai_compat.py`：OpenAI 兼容 `/chat/completions`，只读 `AI_BASE_URL / AI_API_KEY / AI_MODEL / AI_TIMEOUT`，Key 不入库、不进浏览器；缺任一配置返回 `None`。
- 新增 `tools/ai-template/adapters/mock.py`：固定版式/主题候选各 3 个，全部复用 A1 示例 Spec；`source=mock`，只用于离线链路与 CI，不能当可上线模板。
- 新增 `tools/ai-template/generate.py`：合成样例 `synthetic-preview-v1` 只含虚构标题、标签、板块与数量；请求体不含 `jiye.mine.v1`、采集正文、作者、链接；一条命令产 3 候选。
- 缓存键为 `sha256(kind + system + user + model)`；命中不调用模型；只缓存通过解析与校验的文本。模型输出只做 JSON 解析和 schema 校验，不 eval、不执行代码；非法 JSON / schema 失败重试 1 次，连续 2 次失败报错。
- 多样性闸门：版式至少差 2 项（列数/封面比/首屏类型/密度），主题至少差 2 项（主色/背景/字体/圆角）；不合格即报 `GenerationError`。
- `cli.py` 新增 `generate --kind layout|theme --request ... --mock --out ... --no-cache --attempts 2`；默认写 `drafts/<key>/candidate-N/` 的 `spec.json`、`<key>.css`、`<key>.registry.json`，并在根目录写 `run.json`。
- 新增 `tests/test_generate_ai.py` 9 例：mock 双类型各 3 候选、主题 lint、缓存命中、非法 JSON 重试、schema 失败重试、候选同质拒绝、合成样例边界、环境变量门槛、CLI 冒烟。
- 验收：A2 新增 9 例全过；mock 版式 3 候选 CSS 约 3.2–3.3KB、主题 3 候选约 0.97KB 且 lint 全过；全量 Python 119 例中 A2 全绿，唯一失败为本机未提交采集数据 `topic-35bc9a90` 缺 `section` 的既有数据自检，与 A2 代码无关；Node 版式 34、主题 12、视图 21、`layout_lint` 全过。

## 三十一、采集页板块与追加主题(2026-11-27)

- 采集页新增「归属板块(可选)」下拉,数据来自 `/api/topics` 新增的 `sections` 字段;留空时单元不出现在任何板块导航,只在「全部」里保留,`--verify` 按「未分类」放行。
- 新增「加入已有主题(可选)」下拉:选中后本次采集的 `unit_id` 指向该主题,强制 `merge_mode=append`,标题与板块沿用该主题;结果按 `item_key()` 的链接唯一键去重,不新建单元。
- `section` 已贯通 `/api/collect` 与 `collect_by_url / collect_batch / collect_topic`;批量或单链接追加到既有 series 时保留 series 类型,不会因为只采到一条而被降成 single。
- 重新采集态隐藏「加入已有主题」,回填原单元板块;退出重新采集/重置时恢复新建态。
- 实测:8765 旧进程已重启;`/api/topics` 返回 7 板块、13 单元及 `section/section_title`;预览追加 `topic-35bc9a90` 返回 `type=series`、`unit_id` 正确、`added`/`updated` 正常。全量 Python 132 例、`--verify`、`docs_check`、`layout_lint` 通过。

## 三十二、二期 A3 预览与闸门(2026-11-27)

- 新增 `tools/ai-template/metrics.py`：G1 手写 schema、G2 CSS 白名单/预算、G5 性能预算、G6 结构/token 辨识度；每个失败带 `G1_SCHEMA`、`G2_FORBIDDEN`、`G4_CONTRAST`、`G6_STRUCTURE` 等错误码。
- 新增 `tools/ai-template/preview.py`：把 `tests/fixtures/preview.html` 改造成候选预览；版式候选移除 `layout.js`、注入候选能力断言，主题候选在基础主题 CSS 之后追加候选 token。
- 截图矩阵：版式 5 套展示主题 × 1280/768/390，主题同一 fixture 套 5 套展示主题 × 三档；每个候选 15 张，单张失败自动重试 1 次。
- G3 断言横向溢出、可见卡片 ≥6、导航可点、控制台/样式加载 0 错误；G4 断言卡片点击区 ≥44px、标题层级、键盘 `Tab` 焦点可见与 token 对比度；G5 断言无外链/固定遮挡；G6 版式要求结构与基座差 ≥2 项且 dHash ≥10，主题要求与 5 套展示主题各差 ≥2 项。
- `cli.py` 新增 `preview --spec ... --out ... --no-shot --quick`，写 `metrics.json`；失败返回非 0，报告逐项列错误码。
- 调整 mock 版式候选（方图改 4 列、文字首屏、舒适密度）与 mock 雾青圆角 18px，使 3 个版式 + 3 个主题候选均能过 G1–G6，同时保留 A2 的 2 项差异约束。
- 新增 `tests/test_preview_ai.py` 11 例：静态双类型、G1/G6 错误码、预览 HTML、DOM 失败码、no-shot、CLI 冒烟、Chrome quick 冒烟。
- 验收：Python 132 例全过；6 个 mock 候选各 15 张截图全过；Node 版式 34、主题 12、视图 21、`layout_lint`、45 张基线、5+5 容量全过。


## 三十三、采集单元信息编辑与板块联动(2026-11-27)

- 已采集单元列表新增「编辑信息」:展开行内表单,可改标题、板块、标签、置顶、画册大图、显示状态;保存只写元数据,不重新抓取,不改变 `videos`。
- 新增 `POST /api/unit/meta`(需 CSRF):标题/板块/标签/显示走 `generate.update_unit_meta`,置顶/大图复用 `save_site_patch`;保存后重建索引与板块计数。
- 采集页「归属板块」选择后,「加入已有主题」下拉只保留同板块单元;选择主题仍会自动带入板块和标题,切换板块导致目标不匹配时清空目标并回收自动标题。
- `/api/topics` 增补 `tags`,供编辑区回填。
- 验收:全量 Python 140 例、`--verify`、`docs_check`、`layout_lint` 通过;临时数据目录起 8766 实测 `/api/unit/meta` 保存后标题/标签/板块/显示状态回读一致,`videos` 未变。

## 三十四、二期 A4 工作台与设计管理处(2026-11-27)

- 新增 `tools/ai-template/registry.py`：内置 3 套版式/6 套主题与 `published.json` sidecar 合并；按 `/* AI_LAYOUTS */` / `/* AI_THEMES */` 标记插入 JS 注册表条目；`standard` / `default` 锁定。
- 新增 `site_store.py`：只读写 `site.yml` 的 `display` 块与 `assets/site.js`，保留 `default_layout`、`editorial`、`window.EDITORIAL`；1–5 套、去重、锁定项与 key 格式校验，双文件失败回滚。
- 新增 `publish.py`：批准必须有 reviewer、`metrics.json` `ok=true` 且 `visual=checked`；按 CSS → docs → review → 注册表 → `published.json` 事务写，失败回滚、草稿保留。驳回写 `reviews/<date>-<key>-reject.json`，迭代最多 2 轮。
- 新增 `display.py`：管理页 payload、上下架、排序；上架第 6 套返回 `DISPLAY_FULL`，下架 `standard/default` 返回 `DISPLAY_LOCKED`。
- 新增 `workbench/review.html`、`workbench/manage.html`、`server.py` 与 `published.json`、`docs/templates/`、`reviews/`；`cli.py` 增 `serve / approve / reject / revise / display`，工作台只监听 `127.0.0.1`，不发布 Pages。
- 新增 `tests/test_workbench_ai.py` 8 例：批准前资产零变化、闸门/审批人校验、版式+主题发布、事务回滚、驳回/迭代上限、5 套与锁定、HTTP 冒烟。全量 Python 141 例通过。
- 本次按阶段提交 A4 代码；批准与展示管理运行时仍不自动 git commit，`site.yml`、`assets/site.js` 与采集数据不并入 A4 提交。

## 三十五、采集页编辑信息改为弹层(2026-11-27)

- 已采集单元列表移除行内编辑区,也移除「画册大图」按钮和行内大图编辑器;统一从「编辑信息」打开独立弹层。
- 弹层字段:标题、板块、标签、画册大图、显示状态、置顶;保存仍走 `POST /api/unit/meta`,只改元数据,不触发抓取。
- 画册大图只在弹层维护,列表行不再出现大图入口;置顶/显示开关的快捷按钮保留。
- 弹层支持遮罩点击、取消、ESC 关闭,打开时锁定背景滚动。
- 验收:全量 Python 141 例、`--verify`、`docs_check`、`layout_lint` 通过;无头 Chrome 实测列表中 `data-hero-id` 为 0,弹层正确回填标题/板块/标签/显示/置顶,取消后关闭并恢复页面滚动。

## 三十六、界面术语统一(2026-11-27)

- 内容实体统一为「主题单元」:首页标题、统计、搜索、空态、面包屑、我的页筛选项、采集页列表与详情返回。
- `topics.yml` 的定时采集规则统一为「单元主题」:设置页区域标题、新增/删除/搜索、字段名、提示与 `topics.yml` 注释。
- 采集页:显示标题字段改为「单元主题」;「按主题采集」改为「按单元主题采集」;「加入已有主题」改为「追加到已有单元」;关键词字段改为「单元主题关键词」。
- 视觉主题统一为「页面主题」:页脚切换器标签、我的页设置、README 的换肤章节。
- 版式统一为「页面版式」:页脚切换器、设置页默认项、我的页设置、自检输出与 README。
- 同步界面提示与后端错误文案:`MODE_LABELS`、`/api/*` 校验、定时采集日志、移除链接提示;`README` 与 `settings-guide.html` 一并改名。
- 验收:Python 142 例、Node 版式 34 / 视图 21 / 主题 12、`--verify`、`docs_check`、`layout_lint`、5+5 切换器容量通过;无头 Chrome 复核首页「全部主题单元 / 页面主题 / 页面版式」、采集页「按单元主题采集 / 追加到已有单元 / 单元主题」、设置页「单元主题 / 默认页面版式」。

## 三十七、重新采集不再维护标题与显示状态(2026-11-27)

- 重新采集态移除「仅更新单元主题(不重新采集)」与「下线不显示」两个按钮,对应前端事件与 `POST /api/title` 接口一并删除。
- 重新采集时隐藏单元主题字段并保持只读,提交时使用当前主题单元标题,避免回填旧采集记录里的历史标题把名称改回去。
- 标题、显示状态、置顶、画册大图统一由「编辑信息」弹层维护;列表仍保留「显示中/已关闭」快捷开关。
- 更新 README 的两种表单状态说明,并补充回归断言:旧按钮与旧接口常量不再出现、标题以当前主题单元为准。

## 三十八、二期模板工坊改为编辑维护闭环(2026-11-27)

- 二期不再是一次性批量出 3 个候选：评审页顶部可直接生成 1–5 个候选，人工选 1 个；模型不可用时降级 mock，mock 产物不上线。
- 候选 Spec 可在卡片内展开手改，保存为 `candidate-N-eN`，不覆盖旧候选；按意见重新生成写 `candidate-N-rN`，旧版保留，服务器上限 3 轮。
- 批准可勾选「批准后立即上架」，批准成功后写 `display.visible_*` 与 `assets/site.js`；展示位满、锁定或已归档时只返回提示，不回滚已完成的发布。
- 管理处新增「克隆新版本」与「下线归档」：已发布 AI 模板可从 `docs/templates/<key>.json` 的 `spec` 克隆新 key 草稿；旧模板归档只写 `published.json.archived` 并移出展示清单，CSS/注册表不动；锁定项不可归档；内置模板没有 Spec，不可克隆。
- 运行时仍只读 `site.js`，AI 与工坊只在 127.0.0.1 本机使用；无 Key 时一期功能不受影响。
- 验收：Python 全量 151 例通过；新增生成/手改/迭代/归档/克隆/推送冒烟。真实模型 Key 仍未配置，A5 真实生成与截图闸门未跑。

## 三十九、抽取内置页面模板 Spec(2026-11-27)

- 从现有内置版式 `standard / news / magazine` 抽取三份 Design Spec，放 `tools/ai-template/builtin-specs/layout/`；只作克隆起点，不替换现有 CSS。
- `registry.items` 增加 `clonable`：存在 `docs/templates/<key>.json` 或 `builtin-specs/<kind>/<key>.json` 的项标记为可克隆；管理页据此显示“克隆新版本”。
- `generate.clone_published` 先读已发布 docs，找不到回退内置 Spec；克隆强制换新 key，旧版 CSS/注册表/展示不动。
- 当前只抽版式，未抽主题；内置主题仍只能下线归档。抽取值按现有结构、密度、封面比与响应式断点填写，编译后视觉以现有页面为基准，不保证逐像素一致。
- 验收：三份 Spec `validate` 通过；`standard/news/magazine` 均可克隆出 `candidate-1` 草稿；工作台测试新增 2 例。

## 四十、内置主题抽取与 A5 放开版式上限(2026-11-27)

- 从现有 6 套内置主题解析 29 个 token，生成 `tools/ai-template/builtin-specs/theme/default|dark|tech|campus|classical|anime.json`；`registry.items` 会把这些主题标为可克隆，管理页可克隆成新 key 草稿。
- 抽取值与现有 CSS 对齐；`anime` 的 `--hero-wash` 因 schema 单值 160 字符上限，压缩成等价的 8 位十六进制 alpha 写法。
- `tech` 与 `anime` 的 `--brand / --bg` 对比度为 2.50 / 2.86，低于 AI 模板 G4 的 3.0；克隆后预览会标红，需先调深品牌色再批准，这是内置主题历史状态。
- A5 试点期放开版式套数：`site.yml` 与 `assets/site.js` 的 `display.max_layouts` 从 5 调到 20；主题仍为 8，3 套内置 + 3 个 AI 版式不再受 5 套限制。
- 验收：9 份内置 Spec 校验通过；版式/主题克隆测试通过；`collector/generate.py --verify` 通过。

## 四十一、按单元主题采集的账号限定拆到渠道(2026-11-28)

- 问题:表单「指定 UP 主」在只勾公众号 / 小红书时被静默忽略——`collect_topic` 只在 B站 分支消费 `up`，图文渠道循环从未读过它，用户以为限定了账号，实际收的是全网关键词结果，来源名还会被首条内容带偏。
- 公众号改为真限定:新增 `platforms.search_topic(account=...)`，账号名拼进检索式（`site:mp.weixin.qq.com 账号 关键词`）并把候选上限从 12 提到 30；正文抓回后用新增的 `generate.account_match()` 逐条核对公众号昵称（归一化后相等/前后缀/包含，短名不做包含），非该账号或正文抓取失败无法确认的一律丢弃，日志输出跳过条数；全部被过滤时提示改走「按链接采集」。
- 小红书明确不支持:后端收到账号只打一条「小红书不支持按账号限定，已忽略」的日志，仍按关键词采集；表单字段改为「指定账号 / UP 主」，提示文案按当前勾选渠道动态说明生效范围（只勾小红书且填了账号时标红），避免再出现静默忽略。
- 文档:README 采集规则补「指定账号」与「小红书不支持」两条，CLI 帮助与 `--up` 说明同步；新增 `--channels wechat --up 公众号名` 示例。
- 验收:新增 5 例回归（`SearchTopicAccountTest` 2 例、`CollectTopicAccountTest` 3 例）全部通过；`tests/test_platforms.py` + `tests/test_generate.py` 53 例通过；全量 179 例中仅 1 例失败 1 例报错，均为本机已配置模型 Key / 工作台冒烟依赖真实模型，与本次改动无关。

## 四十二、采集页主题资源与本地首页缓存(2026-11-28)

- 采集页丢样式:采集端 `--api-only` 只放行 `style.css`，`theme.js` 与 `assets/themes/*.css` 被 404；布局在 `style.css`，颜色/边框/圆角/阴影 token 在主题 CSS，所以表现为“部分样式丢失”、主题切换失效。改为放行 `theme.js` 与主题 CSS，其他静态数据继续不开放；采集页资源统一走根路径 `/assets/`，`/collect.html` 与 `/collector/collect.html` 两个入口都能加载。
- 首页不更新:网站服务原来用 `python3 -m http.server`，不发送 `Cache-Control`；浏览器启发式缓存住 `assets/data/index.js`，采集完成后首页仍读旧索引。新增 `scripts/site_server.py`，页面与数据统一 `no-store`，`docs/start-all.command` 改用该服务。
- 数据校验:无发布日期曾被写成 `—`，`--verify` 会判日期格式异常，导致 CI / Pages 发布失败。无日期改为空字符串，展示层继续显示占位；`--normalize` 同时清理存量 `—`。
- 采集反馈:采集成功后状态栏提示“首页数据已更新，刷新首页即可查看”。
- 验收:新开首页可见「小学阅读书单」；`generate.py --verify` 0 问题；采集/页面/工作台/生成器/平台共 111 例通过；`docs/start-all.command --check` 三服务就绪；提交 `8e8e279`。

## 四十二、设置页保存同步板块注册表并新增 --rebuild(2026-11-30)

- 问题:设置页保存报「保存后校验失败: 板块注册表: sections.js 与 sections.yml/索引不一致(请重新生成)」。原因是 `settings_store.save_section / save_topic / save_settings` 只原子写 yml 就立刻跑 `verify_data()`,而 `sections.js` 只在 `write_index()`(采集/开关/重建)时才刷新;校验又是拿新 yml 与旧 js 逐字段比对,所以任何改到板块标题/描述/排序/启用/新增的保存都必失败,且 yml 已落盘形成半写。
- 修复:新增 `generate.sync_sections_registry()`(带写锁,按 sections.yml + 索引计数重写 sections.js);三个保存函数写完 yml 后先同步注册表再校验。`save_topic` 也调用,顺带自愈历史漂移。
- 新增 CLI `--rebuild`:以采集单元文件为事实源重建索引与 sections.js,重建后自动 `verify`,替代原报错里无从执行的「请重新生成」。
- 数据修复:执行一次注册表同步,补齐缺失的 `ai-video`、把 `humanities` 的 enabled 与 yml 对齐;`--rebuild` 复跑后 23 个单元、9 个板块自检通过。
- 测试:新增 `SettingsSaveSyncTest` 4 例(临时数据目录,先写对齐的 sections.js,再新增板块/切启用/制造漂移后用 save_topic 自愈),锁住「保存后 verify 必须通过且 js 已更新」。同时把 3 处写死「7 个板块」的旧断言改为按当前配置计数,`test_sections_reserved_ranges` 不再断言自定义板块的启停状态。
- 验收:183 例中仅 1 失败 1 报错(本机模型 Key / 工作台冒烟依赖真实模型,与本次无关);`--verify` 与 `--rebuild` 均输出「自检通过」。

## 四十三、B站番剧(PGC)按链接采集(2026-11-30)

- 问题:粘贴 `https://www.bilibili.com/bangumi/play/ss33622` 采集直接失败,报「未能从链接中解析出 BV 号」。原因是 `detect_platform` 只按域名判成 `bilibili` 就进 `_collect_bilibili_single`,而该分支只认 BV 号 / b23 短链;番剧的 `is_season_display=False`、`season_id=None`、无 `ugc_season`,现有 view + 合集逻辑完全不适用。
- 接口实测:`pgc/view/web/season` 同时接受 `season_id` 与 `ep_id`,一次返回整季目录(标题/评分/正片每集的 `ep_id/bvid/cid/show_title/cover/pub_time/duration(毫秒)/badge` 与扩展分区);`pgc/view/web/ep`、`pgc/season/episode/info` 均 404。
- 新增解析:`extract_bangumi(text)` 识别 `/bangumi/play/ss<id>` 与 `ep<id>`,b23 短链会跟随跳转,文案含 BV 时直接返回 None(BV 走原视频分支,不多发请求);`collect_by_url` 在渠道分派前先做番剧判断。
- 采集语义:`ss` 链接采整季(`type=series`,每集一条记录,单元 id `ss<season_id>`);`ep` 链接默认只采该集(`single`,单元 id `ep<ep_id>`),同时把整季目录写进单元 `season` 字段。剧集地址用接口的 `/bangumi/play/ep<ep_id>`,标题用 `show_title`(如「第1集 猴王初问世」),日期用 `pub_time`,`duration` 从毫秒换算成秒;扩展分区默认不收录。
- 播放降级:番剧是版权内容(`copyright=2`,`player.bilibili.com` 匿名访问必然要求登录 / 大会员),详情页不再生成 iframe,改为「版权番剧 · 需 B站 大会员」说明块 + 「前往 B站 观看」;`Render.parts` 的整季目录对 PGC 输出外链 chip(`pgc-chip`,新窗口打开 B站),不再切当前播放区。样式补 `.pgc-notice` 与 `.pgc-chip`。
- 文档:README 采集规则补「B站番剧(PGC)」一条、按链接入口与 CLI 示例补 ss / ep 用法;CLI 文件头说明同步。
- 验收:新增 `BangumiTest` 6 例(链接识别、条目字段/https 封面、整季目录结构与毫秒换秒、ss 整季、ep 单集、ep 不存在报错)全部通过;`tests/test_generate.py` 51 例通过;`node --check assets/render.js` 通过;真实番剧 ss33622 在临时数据目录跑通写入(25 集、`series`、season 目录 25 条、索引正常);node 渲染校验 PGC 详情页无 iframe、有说明块、目录为 2 个外链 chip。

## 四十四、NAS 部署方案与 Docker 配置改造(2026-11-30)

- 背景:要在群晖 / 飞牛上「本地采集 + 局域网看站点」。`collector/server.py` 已具备 full 模式(静态托管 + `/api/*` 同端口)、`--lan` / `--public --token`、`--api-only`,单容器 8765 即可满足;但原有 Docker 配置有三个缺口。
- 缺口一:compose 只挂 `assets/data` 与 `backups`,`sections.yml` / `topics.yml` / `site.yml` 留在容器临时层,重建容器后板块配置、定时清单、置顶回滚,并会让 `--verify` 报「注册表不一致」。改为整目录 `- .:/app` 挂载。
- 缺口二:镜像无 `git`,`.git` 未挂载,设置页「Git 数据同步」必失败。镜像补 `git` / `openssh-client` / `ca-certificates`。
- 缺口三:`COPY . /app` 把代码、`.git`、备份一起烤进镜像,改数据要重建。改为镜像只装运行时,代码随目录挂载,升级走 `git pull + docker compose restart`;新增 `.dockerignore` 缩小构建上下文。
- 权限:compose 增加 `user: "${PUID:-1000}:${PGID:-1000}"`,避免容器 root 把数据写成 root 导致 Mac/SMB 无法编辑;端口改 `${COLLECT_PORT:-8765}`,并给 Dockerfile 加 healthcheck。
- 文档:新增 `docs/ops/NAS-DEPLOY.md`(现状盘点、旧配置缺口、架构、群晖/飞牛步骤、权限、三档访问方式、风险、验收、运维命令、旧配置迁移);`docs/ops/DEPLOY.md` 第一/三/四/五/九章同步整目录挂载、PUID、镜像不内置代码与升级方式;README 部署段补 NAS 文档入口;WORKLOG 记本节。
- 关键坑:容器内 `server.py` 默认只绑 `127.0.0.1`,宿主端口映射打不进来(容器 Up 但浏览器连不上)。Dockerfile 的 CMD 改为 `--lan`,让容器内监听 `0.0.0.0`;外网改用 compose 的 `command` 覆盖为 `--public --token`。
- 验收:`docker compose config` 解析通过(整目录挂载、`user: 501:20`、端口映射正确);按容器同参数 `server.py 18999 --lan` 本地起服务,`/api/health` 返回 `writable/index_ok` 均为 true,`/index.html` 与 `/collect.html` 均 200。本机 Docker 守护进程未启动,镜像构建与容器实跑未执行,待 NAS 首次部署时按 `NAS-DEPLOY.md` 第八节清单核对。
