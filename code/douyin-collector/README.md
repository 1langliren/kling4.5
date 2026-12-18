# douyin-case-collector

面向 **AI 视频生产项目** 的小规模抖音公开内容采集工具：按关键词搜索、按作者主页、按单条作品采集公开元数据与评论，输出 JSONL + CSV，可选下载视频文件。

本工具是 [JoeanAmier/TikTokDownloader（现名 DouK-Downloader）](https://github.com/JoeanAmier/TikTokDownloader) 的**薄封装**：由封装层无头拉起上游的 **Web API 模式**，所有抖音请求、签名、Cookie 处理都交给上游完成；封装层负责限速、重试、并发控制、字段归一化、去重与双格式输出。

> 仅用于公开内容的小规模案例素材收集，默认一次只采 1 页、最多 20 条作品，不下载文件。

---

## 1. 选型说明

### 为什么选 DouK-Downloader（TikTokDownloader）

调研时确认的实际情况（2026-12 实测）：

| 项目 | 事实 |
| --- | --- |
| 仓库 | `JoeanAmier/TikTokDownloader`，现项目名 DouK-Downloader |
| 版本 | `5.8`（commit `4782d7f`，2026-12-02），`requires-python >= 3.12` |
| 许可 | GPL-3.0 |
| 能力 | 搜索（综合/视频/用户/直播）、热榜、账号作品、合集、单作品、评论、CSV/XLSX/SQLite 落库 |
| 集成方式 | 自带 **Web API 模式**（FastAPI，`http://127.0.0.1:5555`，`/docs` 可查），接口见 `src/application/main_server.py` |

选择理由：

1. **有稳定的 HTTP API**：`/douyin/search/general`、`/douyin/account`、`/douyin/detail`、`/douyin/comment`、`/douyin/share`，封装层不需要解析上游内部数据结构，也不复刻签名算法。
2. **采集面覆盖需求**：搜索 + 主页 + 单作品 + 评论 + 下载能力齐全。
3. **上游自带节流与重试**：每个上游请求之间有对数正态随机延时（均值约 6s，范围 1.5–33.3s），封装层再叠加自己的令牌节奏，双重限速更保守。
4. **数据字段可直接映射**：上游处理后的字段（`id`/`share_url`/`desc`/`nickname`/`create_time`/`digg_count`/`comment_count`/`downloads`）与交付字段几乎一一对应。

### 为什么没有选 jiji262/douyin-downloader

`jiji262/douyin-downloader`（MIT，`douyin-dl-cli`，PyPI 2.1.1）也支持关键词搜索、热榜和主页下载，但它更偏“批量下载 + Agent Skill”：

- 评论输出为 JSON 文件，搜索结果是 JSONL，没有统一的 CSV 视图；
- 虽然 README 提到 REST server，但接口面比 DouK 窄，评论与搜索的稳定契约不如 DouK 的 FastAPI 文档化接口明确；
- 其 PyPI 包在当前环境的默认 pip 镜像上不可见（`pypi.org` 可见），安装路径更依赖官方源。

**替代路径**：如果上游 6.0 重构导致 Web API 变更，可回退到 DouK 5.x tag 继续使用本工具；若必须换上游，可把 `client.py` 换成调用 `douyin-dl` 的 CLI/REST（搜索/热榜为 JSONL，评论为 JSON），归一化与输出层无需改动。

> 许可证提示：本项目在进程中导入上游 GPL-3.0 代码（`upstream_boot.py`），因此本项目整体按 **GPL-3.0** 发布，见 [LICENSE](LICENSE)。

---

## 2. 工作原理

```
douyin-collect (argparse CLI)
  └─ Collector
       ├─ UpstreamClient (httpx)  ──HTTP──▶  DouK-Downloader Web API（子进程，127.0.0.1:5555）
       │    ├─ 随机间隔限速（min/max interval）
       │    ├─ 并发信号量（concurrency）
       │    └─ 失败重试（网络错误 / 429 / 5xx，指数退避）
       ├─ normalize.py  →  统一字段（缺失留空）
       ├─ DatasetWriter →  works.csv / works.jsonl / comments.csv / comments.jsonl
       └─ MediaDownloader（可选）→ media/<作品ID>.mp4
```

- 上游以 `python -m douyin_collector.upstream_boot` 子进程启动：在该进程内构造上游的 `Parameter` / `Database` / `APIServer`，**跳过 TUI 菜单与免责声明交互**（实测管道输入无法通过其免责声明确认，所以必须走进程内启动）。
- Cookie 由封装层通过**子进程环境变量**注入上游内存配置，不写 `settings.json`，不进入请求体，不写日志。
- 上游日志器被替换为 `BaseLogger`（不落盘），避免其把含 Cookie 的请求体写入 `Volume/Log`。上游控制台输出由封装层捕获，仅在 DEBUG 级别写入本工具日志。

---

## 3. 安装

### 3.1 安装上游（一次性）

```bash
git clone --depth 1 https://github.com/JoeanAmier/TikTokDownloader.git ~/DouK-Downloader
cd ~/DouK-Downloader
python3.12 -m venv .venv        # 上游要求 Python >= 3.12
PIP_INDEX_URL=https://pypi.org/simple .venv/bin/pip install -r requirements.txt
```

> **实测注意**：上游 `requirements.txt` 的锁定版本较新（如 `aiosqlite==0.22.1`），部分国内/云厂商 PyPI 镜像尚未同步，直接安装会报 `No matching distribution found`。此时用 `PIP_INDEX_URL=https://pypi.org/simple` 从官方源安装即可（本环境已验证成功）。
>
> 上游 Web UI 模式在 5.8 中“尚未更新、暂未开放”，与本工具无关，不要使用。

### 3.2 安装本工具

```bash
cd douyin-case-collector
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/douyin-collect --help
```

运行时依赖只有 `httpx`；测试另需 `pytest`（`pip install -e ".[dev]"`）。

---

## 4. 配置

复制示例配置：

```bash
cp config.example.toml config.toml
```

关键配置项：

| 配置 | 含义 | 默认 |
| --- | --- | --- |
| `upstream.home` | DouK-Downloader 仓库根目录 | 空（需填或走外部模式） |
| `upstream.python` | 运行上游的解释器 | 自动找 `<home>/.venv/bin/python` |
| `upstream.port` | 上游 API 端口 | `5555` |
| `upstream.server_url` | 已自行启动的上游地址（外部模式） | 空 |
| `request.min_interval` / `max_interval` | 两次上游 API 调用间的随机延时（秒） | 4 / 8 |
| `request.concurrency` | 并发上限 | 1 |
| `request.max_retries` | 失败重试上限（含首次） | 3 |
| `request.timeout` / `backoff_base` | 请求超时 / 退避基数 | 30s / 2s |
| `collect.max_pages` / `page_size` | 页数 / 每页数量（>=5） | 1 / 10 |
| `collect.max_items` | 单次最多写入作品数 | 20 |
| `collect.download_media` | 是否下载视频 | false |
| `output.dir` / `resume` | 输出目录 / 断点续采 | `data` / true |
| `security.cookie_env` | Cookie 所在环境变量名 | `DOUYIN_COOKIE` |
| `security.cookie_file` | Cookie 文件（建议 chmod 600，优先于环境变量） | 空 |
| `logging.level` | 日志级别 | INFO |

环境变量覆盖（优先级高于配置文件）：

```bash
DOUYIN_UPSTREAM_HOME / DOUYIN_UPSTREAM_PYTHON / DOUYIN_SERVER_URL / DOUYIN_UPSTREAM_PORT
DOUYIN_OUT_DIR / DOUYIN_MAX_ITEMS / DOUYIN_MAX_PAGES
DOUYIN_MIN_INTERVAL / DOUYIN_MAX_INTERVAL / DOUYIN_CONCURRENCY / DOUYIN_MAX_RETRIES
DOUYIN_DOWNLOAD_MEDIA / DOUYIN_COOKIE / DOUYIN_COOKIE_FILE / DOUYIN_LOG_LEVEL
DOUYIN_COLLECTOR_CONFIG
```

### Cookie 安全

```bash
export DOUYIN_COOKIE='ttwid=...; sessionid=...; ...'
```

- Cookie 只存在于环境变量 / 受权限保护的文件中，**不写入代码、不写入输出、不写入日志**；
- `doctor` 只显示“是否提供、长度、包含哪些标记字段”，不回显内容；
- 托管模式下 Cookie 通过子进程环境变量注入上游内存，不落 `settings.json`；
- 外部模式（`--server-url`）下 Cookie 由上游自己管理（其 `Volume/settings.json`），本工具不传输 Cookie。

---

## 5. 使用示例

### 5.1 前置检查

```bash
douyin-collect doctor
```

检查上游目录/版本/解释器/依赖、Cookie 是否提供、输出目录可写、限速参数等。**Cookie 是否有效只能在真实请求时确认。**

若采集返回退出码 2，可加 `--log-level DEBUG` 重跑，日志中会保留上游原始提示（例如“请先登录，再继续搜索吧”），便于区分 Cookie 失效、未登录与风控。

退出码约定：

| 退出码 | 含义 |
| --- | --- |
| 0 | 成功（包含 0 条结果、单条评论失败已记录的情况） |
| 1 | 上游调用失败（HTTP 5xx、响应格式异常等） |
| 2 | 上游返回 200 但无数据（未登录 / Cookie 失效 / 风控 / 无结果） |
| 3 | 配置或参数错误 |
| 4 | 上游不可用（无法启动或连不上） |
| 130 | 用户中断 |

### 5.2 关键词搜索

```bash
douyin-collect search --keyword "AI 视频" --pages 1 --count 10 --max-items 10
douyin-collect search --keyword "AI 短片" --sort latest --publish-time week --channel video
douyin-collect search --keyword "数字人" --with-comments --max-items 5
```

### 5.3 作者主页

```bash
douyin-collect account --url "https://www.douyin.com/user/MS4wLjABAAAA..." --pages 1 --max-items 10
douyin-collect account --sec-uid MS4wLjABAAAA... --tab post
```

### 5.4 单条作品 / 评论

```bash
douyin-collect video --url "https://v.douyin.com/xxxxxxx/" --with-comments
douyin-collect video --id 7300000000000000001 --download
douyin-collect comments --id 7300000000000000001 --pages 1 --count 20
```

> `comments` 子命令的 `--pages/--count` 控制评论分页；`search/account` 的 `--pages/--count` 控制作品分页，其附带评论使用配置中的 `collect.comment_pages/comment_count`。

### 5.5 外部上游模式

若希望自己管理上游进程（例如长期运行、多工具共用）：

```bash
cd ~/DouK-Downloader && .venv/bin/python main.py
# 菜单选择 “Web API 模式”，并在其 settings.json 配置好 Cookie
douyin-collect search --keyword "AI 视频" --server-url http://127.0.0.1:5555
```

### 5.6 离线验证（无需抖音账号）

内置 mock 上游按 DouK Web API 的响应结构回放 fixtures，可用于验证解析、限速、重试、去重、输出：

```bash
# 终端 A
python -m douyin_collector mock-server --port 5599

# 终端 B
python -m douyin_collector search --keyword "AI 视频" \
  --server-url http://127.0.0.1:5599 --out data-mock
python -m douyin_collector search --keyword "AI 视频" \
  --server-url http://127.0.0.1:5599 --out data-mock --with-comments --download
```

mock 支持故障注入：关键词 `__retry__` 会先返回两次 429（验证重试），`__business_error__` 会返回 `data: null`（验证业务失败退出码 2）。

### 5.7 输出

```
data/
├─ works.jsonl        # 一行一条作品
├─ works.csv          # 同字段，缺失值为空字符串
├─ comments.jsonl
├─ comments.csv
├─ media/             # 可选，<作品ID>.mp4
└─ logs/collect-YYYYmmdd-HHMMSS.log
```

作品字段：

| 字段 | 说明 |
| --- | --- |
| `work_id` | 作品 ID（去重主键） |
| `share_url` | 作品链接 |
| `desc` | 标题/文案 |
| `author_nickname` / `author_sec_uid` | 作者昵称 / sec_uid |
| `create_time` | 发布时间（上游格式化；时间戳按东八区转换） |
| `digg_count` / `comment_count` | 点赞数 / 评论数，取不到为 `null`（CSV 为空） |
| `collect_count` / `share_count` / `play_count` | 收藏/分享/播放，取不到留空 |
| `media_type` | 视频 / 图集 |
| `media_url` | 视频直链（上游返回的第一个可下载地址） |
| `video_path` | 本地相对路径（仅 `--download` 成功时） |
| `download_status` | `skipped` / `downloaded` / `failed` |
| `source` | `search:<关键词>` / `account:<sec_uid>` / `video:<id>` |
| `collected_at` | 采集时间 |

评论字段：`work_id`、`comment_id`、`text`、`author_nickname`、`author_uid`、`create_time`、`digg_count`、`reply_count`、`ip_label`、`source`、`collected_at`。

行为说明：

- 默认 `resume=true`：以 `works.jsonl` / `comments.jsonl` 中已有主键去重，重复运行只追加新内容；`output.resume=false` 会清空重写。
- 下载默认关闭；图集作品自动跳过视频下载。单文件超过 `collect.max_media_mb` 时视为失败。
- 单条评论抓取失败只记录日志，不中断整批。

---

## 6. 合规与风险提示

1. **只采集公开内容**：仅使用平台对已登录用户展示的公开作品与公开评论，不采集私密账号、私信、通讯录、手机号等隐私数据。
2. **不绕过登录与风控**：不实现验证码破解、设备指纹伪造、接口签名逆向或代理池轮换；遇到未登录/风控提示应停止，而不是尝试规避。
3. **遵守平台条款与法律**：使用前自行确认抖音用户协议、robots 规则及所在地法律（著作权、个人信息保护等）；采集素材仅用于内部研究/案例整理，不得二次分发或商用。
4. **控制频率**：默认 1 页、最多 20 条、请求间隔 4–8 秒、并发 1，且上游自身还有约 6 秒的随机延时。不要调大并发或缩小间隔做批量刷取。
5. **数据最小化**：只保留分析所需字段；评论中的昵称/IP 属地等属于个人信息，注意访问控制与保留期限。
6. **账号风险**：使用个人账号 Cookie 高频请求可能导致账号被限流或封禁，请自行评估并优先使用专用账号。
7. **上游许可**：DouK-Downloader 为 GPL-3.0，二次分发/修改需遵守其许可；本项目因在进程内导入其代码，同样以 GPL-3.0 发布。

---

## 7. 验证状态（如实说明）

| 验证项 | 状态 | 说明 |
| --- | --- | --- |
| 代码结构 / 单元测试 / 离线端到端 | ✅ 已通过 | `python -m pytest`：14 项通过（解析、去重、CSV 空值、429 重试、业务失败退出码、下载、Cookie 不落盘） |
| 上游仓库可访问、可安装 | ✅ 已验证 | 克隆 `5.8`；依赖从 `pypi.org` 安装成功（默认镜像缺 `aiosqlite==0.22.1`） |
| 无头启动上游 Web API | ✅ 已验证 | 子进程启动约 1s，`GET /token` 返回 `{"message":"验证成功！"}` |
| 真实抖音搜索请求链路 | ⚠️ 仅联通 | 本环境可访问抖音接口，但**没有有效 Cookie**，上游内部返回 `status_code=2483 请先登录，再继续搜索吧`（`--log-level DEBUG` 可见），本工具按设计以退出码 2 报告“未返回可用数据” |
| 真实作品字段 / 评论 / 视频下载 | ❌ 未验证 | 无有效登录 Cookie，未做真实端到端数据校验；相关字段映射仅由 mock fixtures 与上游源码字段核对 |
| Cookie 注入上游是否生效 | ❌ 未验证 | 需要有效 Cookie 才能观察到登录态变化 |

**真实运行前置条件**：部署机器需能正常访问抖音（含 `www.douyin.com`、`v.douyin.com` 及视频 CDN），并提供一个已登录、仍有效的抖音 Cookie；上游要求 Python >= 3.12。

### 上游接口变化风险

- 上游计划在 `6.0` 彻底重构（可能改为 GUI/WebUI）。`upstream_boot.py` 启动时会校验 `VERSION_MAJOR == 5`，不匹配会明确报错而不是静默失败。
- 若接口字段变化：优先改 `normalize.py`（已兼容 `aweme_detail`/`statistics`/`author.*` 等原始别名）；若路由变化：改 `client.py` 的 5 个路径；若启动方式失效：改 `upstream_boot.py` 或回退到 5.x tag。
- 若上游完全不可用：备选 `jiji262/douyin-downloader`（MIT，`douyin-dl-cli`）或直接调用抖音 Web 接口（需自行处理签名/风控，不推荐）。

---

## 8. 目录结构

```
.
├─ config.example.toml
├─ pyproject.toml
├─ README.md
├─ LICENSE                     # GPL-3.0
├─ src/douyin_collector/
│  ├─ cli.py                   # 子命令、退出码、上游生命周期串联
│  ├─ config.py                # TOML + 环境变量，Cookie 安全读取
│  ├─ upstream.py              # 端口检查、子进程拉起、就绪探测、停止
│  ├─ upstream_boot.py         # 在上游解释器中无头启动 APIServer（5.x 适配层）
│  ├─ client.py                # Web API 调用、限速、重试、错误分类
│  ├─ limiter.py               # 随机间隔令牌节奏（并发安全）
│  ├─ normalize.py             # 字段归一化（缺失留空）
│  ├─ writers.py               # JSONL + CSV，主键去重/续采
│  ├─ downloader.py            # 可选视频下载（大小上限、重试）
│  ├─ service.py               # 搜索/主页/单作品/评论编排
│  ├─ doctor.py                # 前置条件检查
│  ├─ mock_upstream.py         # 离线 mock 上游
│  ├─ logging_setup.py         # 日志 + 脱敏
│  └─ fixtures/*.json          # mock 数据
└─ tests/                      # 14 项测试
```
