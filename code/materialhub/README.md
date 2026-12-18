# 素材中控（materialhub）

面向 AI 视频生产的跨平台素材自动获取系统：给定一句视频需求，自动生成检索词，并发到多个平台检索、去重、下载，并把元数据与许可信息统一归档到本地目录 + SQLite 索引。

```
需求文本
  → 检索词规划（规则词表；可插 LLM）
  → 多源并发检索（插件式 adapter）
  → 去重（URL 规范化 + 文件 SHA-256）
  → 下载（画质 / 格式选择）
  → 归档（library/<source>/<type>/<id>.<ext> + <id>.json + SQLite）
  → CLI / Agent 工具消费（search_materials / fetch_material / list_materials / check_license）
```

## 功能

- **插件式来源适配器**：新增平台 = 新增一个文件 + `@register`，核心管线不改。
- **首批 7 个来源**：抖音（封装 DouK-Downloader FastAPI）、哔哩哔哩、YouTube（yt-dlp）、Pexels、Pixabay、Internet Archive、Wikimedia Commons。
- **检索词生成**：内置中英领域词表 + 媒体类型模板，输出结构化 `QuerySpec`；可注入任意 LLM 回调（`LLMQueryPlanner`），失败自动回退规则规划器。
- **跨源并发检索**：线程池并发；每个来源独立令牌桶限速；单源失败不影响其他来源。
- **两级去重**：URL 规范化（去追踪参数 / 排序 query / 去移动端域名）与文件 SHA-256；重复素材保留记录但不重复占盘。
- **下载策略**：`best / smallest / 720 / 1080 / 2160` 画质选择 + 格式偏好（mp4/jpg…）；失败时抖音会用 detail 接口刷新过期 CDN 链接再重试一次。
- **元数据落库**：平台、原始链接、作者、发布时间、时长、分辨率、标签、许可与使用限制、下载状态、错误原因。
- **失败可追溯**：检索/下载/可用性检查失败全部写入 `failures` 表，CLI 与工具均可查询。
- **CLI + Agent 工具**：面向人用 `materialhub ...`，面向 Agent 用纯 JSON 的 `call_tool(...)`。

## 安装

要求 Python ≥ 3.10（已在 3.13 验证）。

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .

# 需要 YouTube / B 站下载时（yt-dlp）
pip install -e ".[youtube]"

# 跑测试（含假 DouK 服务）
pip install -e ".[dev]"
pytest
```

## 快速开始

```bash
materialhub init
materialhub sources                                  # 查看各平台可用性与缺失配置
materialhub plan "城市夜景航拍空镜，用于科技产品广告"   # 只生成检索词，不联网
materialhub run "城市夜景航拍空镜" --sources bilibili --limit 5 --max-downloads 2 --quality 1080
materialhub list --source bilibili --limit 10
materialhub license bilibili:BV1cL411V7Nf --use commercial
```

默认数据目录 `~/.materialhub`，可用 `--home` 或 `MATERIALHUB_HOME` 覆盖。

## 配置

### 环境变量

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `MATERIALHUB_HOME` | 否 | 数据根目录，默认 `~/.materialhub` |
| `MATERIALHUB_DB` / `MATERIALHUB_LIBRARY` / `MATERIALHUB_CACHE` | 否 | 分别覆盖索引库、素材库、缓存目录 |
| `MATERIALHUB_TIMEOUT` / `MATERIALHUB_RETRIES` | 否 | 请求超时秒数（默认 25）与重试次数（默认 3） |
| `MATERIALHUB_PROXY` | 否 | HTTP(S) 代理 |
| `DOUK_BASE_URL` | 抖音必填 | DouK-Downloader 服务地址，如 `http://127.0.0.1:8000` |
| `DOUK_COOKIE` | 抖音必填 | 浏览器复制的抖音 Cookie；失效即失败，不做绕过 |
| `DOUK_API_TOKEN` | 否 | DouK 若开启 Bearer 鉴权则填写 |
| `BILIBILI_COOKIE` | 否 | `SESSDATA=...`，可显著降低风控概率；下载时也会转成 yt-dlp cookie 文件 |
| `YOUTUBE_COOKIES_FILE` | 否 | Netscape 格式 cookie 文件路径（`yt-dlp --cookies`），用于需要登录/年龄验证的视频 |
| `PEXELS_API_KEY` | Pexels 必填 | <https://www.pexels.com/api/> |
| `PIXABAY_API_KEY` | Pixabay 必填 | <https://pixabay.com/api/docs/> |
| `MATERIALHUB_RPS_<SOURCE>` | 否 | 覆盖单源限速，如 `MATERIALHUB_RPS_BILIBILI=0.3` |

### 配置文件（可选）

读取顺序：`MATERIALHUB_CONFIG` → `~/.materialhub/config.toml` → `./materialhub.toml`；环境变量优先级更高。

```toml
timeout = 30
retries = 3
proxy = ""

[paths]
library = "~/media/materialhub/library"

[rate_limits]
douyin = 0.5
bilibili = 0.5
pexels = 3.0

[sources.douyin]
base_url = "http://127.0.0.1:8000"
cookie = "ttwid=...; passport_csrf_token=..."

[sources.pexels]
api_key = "..."

[sources.youtube]
cookies_file = "~/cookies/youtube.txt"
```

### 抖音：DouK-Downloader

抖音适配器不内嵌 DouK-Downloader 代码（上游为 GPL-3.0，独立进程部署更清晰），只通过其 FastAPI 调用：

```bash
# 按上游文档部署 TikTokDownloader / DouK-Downloader 5.8 并启动 API 服务
export DOUK_BASE_URL=http://127.0.0.1:8000
export DOUK_COOKIE='<从浏览器复制的 Cookie>'
materialhub search "城市夜景" --sources douyin
```

已封装的接口：`/douyin/search/general`、`/douyin/detail`、`/douyin/comment`、`/douyin/share`、`/douyin/account`（后四个通过 `DouyinAdapter.detail/comments/share/account` 调用，可用于二次开发）。

## CLI

| 命令 | 说明 |
| --- | --- |
| `materialhub init` | 初始化目录与 SQLite |
| `materialhub sources` | 来源列表、可用性、缺失配置提示 |
| `materialhub plan "<需求>" [--media video,image,audio]` | 只生成检索词 |
| `materialhub search "<需求>" [--sources ...] [--limit N]` | 检索 + 去重 + 入库，不下载 |
| `materialhub run "<需求>" [--max-downloads N] [--quality best\|1080\|720] [--format mp4] [--dry-run]` | 全流程 |
| `materialhub list [--source] [--media] [--status] [--query]` | 查询本地库 |
| `materialhub show <material_id>` | 完整元数据 JSON |
| `materialhub license <material_id> [--use commercial\|internal]` | 许可与使用限制评估 |
| `materialhub failures [--source]` | 失败记录 |
| `materialhub stats` / `materialhub export --out x.jsonl` | 统计 / 导出 |
| `materialhub tool <name> '<json>'` 或 `... tool --list` | 调用 Agent 工具 |

所有子命令都支持 `--json`（也可写在子命令前），适合脚本与 Agent 消费。

## Agent 工具接口

```python
from materialhub import Runtime, Toolbox, call_tool

runtime = Runtime.create()
toolbox = Toolbox(runtime)
result = call_tool("search_materials", {"request": "城市夜景航拍", "media_types": ["video"]}, toolbox=toolbox)
```

| 工具 | 关键输入 | 关键输出 |
| --- | --- | --- |
| `search_materials` | `request`(必填), `sources`, `media_types`, `limit_per_source`, `download`, `max_downloads`, `quality`, `prefer_format`, `max_results` | `counts{found,new,duplicates,downloaded,failed}`, `queries[]`, `materials[]`, `downloads[]`, `failures[]` |
| `fetch_material` | `material_id`(必填), `quality`, `prefer_format` | `path`, `sha256`, `size_bytes`, `variant`, `license`, `duplicate_of` |
| `list_materials` | `source`, `media_type`, `status`, `query`, `limit`, `offset` | `items[]`, `count` |
| `check_license` | `material_id` 或 `license_text`/`license_url`，`intended_use` | `license`, `assessment{allowed,reasons,required_actions}` |
| `get_material` / `plan_queries` / `list_sources` / `list_failures` | 见 `materialhub tool --list` | JSON |

约定：成功 `{"ok": true, ...}`；失败 `{"ok": false, "error": "...", "error_code": "..."}`，不抛异常。

`search_materials` 返回示例（节选）：

```json
{
  "ok": true,
  "request": "城市夜景航拍",
  "queries": [{"text": "城市夜景航拍", "language": "zh", "media_type": "video"}],
  "counts": {"found": 12, "new": 11, "duplicates": 1, "downloaded": 0, "failed": 0},
  "materials": [{
    "material_id": "bilibili:BV1cL411V7Nf",
    "source": "bilibili",
    "media_type": "video",
    "title": "超高质量【城市夜景】",
    "page_url": "https://www.bilibili.com/video/BV1cL411V7Nf",
    "author": "赛博牛仔",
    "published_at": "2021-10-20T11:08:53+00:00",
    "duration": 214.0,
    "resolution": null,
    "license": "哔哩哔哩平台条款（版权归原作者）",
    "license_summary": "哔哩哔哩平台条款（版权归原作者）｜商用:禁止｜署名:需要｜衍生:未声明",
    "status": "new",
    "local_path": null
  }]
}
```

## 支持矩阵与实测状态

“本次实测”指 2026-12-17 在开发沙箱内实际发起网络请求的结果（非模拟）：

| 来源 | 检索 | 下载 | 凭据 | 本次实测 |
| --- | --- | --- | --- | --- |
| 哔哩哔哩 | ✅ WBI 签名 + 匿名 buvid | ✅ yt-dlp | Cookie 可选 | **检索真实跑通**（12 条结果、时长/发布时间正确）；**下载被 HTTP 412 拦截**（机房 IP 风控），已记录失败 |
| 抖音 | ✅ DouK `/search/general` | ✅ 直链 / detail 刷新 | `DOUK_BASE_URL` + `DOUK_COOKIE` | **未连真实服务**（无 DouK 实例与 Cookie）；用本地假 FastAPI 服务验证全部接口、重试、Cookie 错误、链接刷新与端到端下载 |
| YouTube | ✅ yt-dlp `ytsearch` | ✅ yt-dlp | cookie 文件可选 | **未跑通**：沙箱到 youtube.com 的 TLS 连接被中断；检索/下载逻辑用 mock 单测 |
| Pexels | ✅ 官方 API | ✅ 官方 CDN | `PEXELS_API_KEY` | **未跑通**：无 API Key；解析用真实响应结构 fixture 单测 |
| Pixabay | ✅ 官方 API | ✅ 官方 CDN | `PIXABAY_API_KEY` | **未跑通**：无 API Key；同上 |
| Internet Archive | ✅ advancedsearch + metadata | ✅ 直链 | 无需 | **未跑通**：沙箱到 archive.org 连接失败；解析用 fixture 单测 |
| Wikimedia Commons | ✅ MediaWiki API | ✅ 直链 | 无需 | **未跑通**：commons.wikimedia.org 请求超时；解析用 fixture 单测 |
| 本地端到端（下载/哈希去重/落库/失败） | — | ✅ | — | **跑通**：pytest 中用本地 HTTP 文件服务验证 |

> 结论：真实联网环境下只验证了「B 站检索」这一条链路。其余平台的适配器代码、解析、限速重试与失败路径均由单元测试覆盖；拿到对应 Key / Cookie / 可访问网络后，无需改代码即可启用。

## 归档结构与元数据

```
<home>/
├── index.sqlite3          # materials / searches / failures
├── cache/                 # 临时 cookie 文件等
└── library/
    └── bilibili/video/
        ├── bilibili_BV1cL411V7Nf.mp4
        └── bilibili_BV1cL411V7Nf.json   # sidecar：完整元数据 + 许可 + sha256 + fetched_at
```

SQLite `materials` 关键列：`uid / source / source_id / url_key / media_type / title / page_url / download_url / author / published_at / duration / width / height / tags / license_json / local_path / sha256 / size_bytes / status / error`。

许可字段 `license_json` 为三态结构化记录：

```json
{
  "name": "CC BY-SA 4.0",
  "url": "https://creativecommons.org/licenses/by-sa/4.0/",
  "commercial_use": true,
  "derivatives": true,
  "attribution_required": true,
  "share_alike": true,
  "redistribution_allowed": true,
  "restrictions": ["衍生作品需相同方式共享", "必须署名原作者并附许可链接"]
}
```

`check_license` / `materialhub license` 会按 `intended_use` 给出 `allowed`（True / False / None=需人工确认）与必须执行的动作。抖音、B 站、YouTube 默认按“版权归原作者、仅内部参考、不得再分发”记录，不把平台可访问误当作可商用授权。

## 限速、重试与失败处理

- 每来源一个线程安全令牌桶（默认：抖音 0.5 rps、B 站 0.5、YouTube 0.3、Pexels 3、Pixabay 1.5、IA 1.5、Wikimedia 1）。
- 429/5xx 指数退避 + 抖动，遵守 `Retry-After`；最终失败抛出带 `status` 与 `attempts` 的 `HTTPStatusError`。
- 所有失败写 `failures(source, stage, target, error, attempts, created_at)`；CLI `failures`、工具 `list_failures` 可查。
- 301/302 由 requests 自动跟随；不绕过登录、付费墙、验证码；遇到 412 / `v_voucher` 只做一次降速重试，仍失败则如实报错。

## 扩展新平台

```python
# materialhub/adapters/myplatform.py
from ..models import Availability, Material, SearchQuery
from ..license import platform_license
from .base import BaseAdapter
from .registry import register


@register
class MyPlatformAdapter(BaseAdapter):
    name = "myplatform"
    display_name = "My Platform"
    media_types = ("video",)
    preferred_languages = ("en",)

    def availability(self) -> Availability:
        return Availability(True, "就绪")

    def search(self, query: SearchQuery) -> list[Material]:
        data = self.http.get_json("https://api.example.com/search", params={"q": query.text})
        return [Material(source=self.name, source_id=item["id"], media_type="video",
                         title=item["title"], page_url=item["url"],
                         download_url=item["file"], license=self.license_info(None))
                for item in data["items"]]

    def license_info(self, material):
        return platform_license("unknown")
```

在 `materialhub/adapters/__init__.py` 的 `BUILTIN_MODULES` 加一行即可；第三方包也可通过 entry point 注册：

```toml
[project.entry-points."materialhub.adapters"]
myplatform = "my_pkg.adapter:MyPlatformAdapter"
```

## 测试

```bash
pytest            # 94 passed
```

覆盖范围：

- `test_adapters.py`：7 个适配器契约（名称/媒体类型/可用性/接口）、Pexels/Pixabay/Wikimedia/IA/Bilibili 解析、WBI 签名稳定性、`v_voucher` 重试、YouTube mock 检索与下载。
- `test_douyin.py`：启动本地假 DouK FastAPI，验证检索/详情/评论/分享/账号、5xx 重试、Cookie 失效报错、过期链接刷新、管线端到端下载、失败入库。
- `test_dedupe.py`：URL 规范化（追踪参数、host、query 排序）、批内/跨源/历史库去重。
- `test_pipeline.py`：跨源并发、失败隔离、可用性跳过、dry-run、画质选择、哈希去重（同内容不同 URL）、失败落库、重复运行。
- `test_store.py` / `test_license_store.py`：SQLite 落库、刷新不覆盖下载状态、许可 JSON 持久化、统计、失败记录、配置优先级与脱敏。
- `test_http.py`：令牌桶间隔、503 重试、404 不重试、流式下载哈希与大小上限。
- `test_querygen.py`：中英检索词、时长/填充词剔除、LLM JSON 解析与回退。
- `test_tools.py` / `test_cli.py`：四个核心工具及 CLI 全命令 JSON/人类可读输出。

## 已知限制

1. **凭据与网络决定可用性**：抖音必须有可用 Cookie 与 DouK 实例；Pexels/Pixabay 必须有 Key；YouTube 需要网络可达且 yt-dlp 为较新版本。
2. **B 站下载易被风控**：本沙箱机房 IP 请求视频页返回 HTTP 412；住宅网络或配置 `BILIBILI_COOKIE` 后可重试。项目不做签名破解或验证码绕过。
3. **YouTube 检索依赖 yt-dlp 上游**：平台接口变化可能导致失败，升级 `yt-dlp` 即可。
4. **Pexels / Pixabay 无发布时间字段**：API 未提供，落库为 `null`；其余平台字段完整度见各 adapter。
5. **去重以页面 URL + 文件哈希为准**：不同编码/转码的同一素材不会被判重（哈希不同）。
6. **抖音同一条图文会拆成多条素材**，`page_url` 带 `image_index` 以区分不同图片。
7. **检索词质量**：内置词表为通用领域词，垂直领域建议接入 `LLMQueryPlanner`；LLM 只负责生成检索词，不参与许可判断。
8. **许可字段不等于法律意见**：`check_license` 仅结构化平台声明，商用前仍需人工复核源站与作者授权。

## 合规声明

- 仅采集公开可访问内容；不绕过登录、付费墙、验证码或平台反爬机制。
- Cookie / API Key 只从环境变量或本地配置文件读取，不写入代码、日志或数据库；`materialhub config` 输出脱敏。
- 平台条款与作者授权优先于本工具的任何默认许可标记；下载不改变原作品版权归属。
- DouK-Downloader 为独立 GPL-3.0 项目，本项目仅按其公开 HTTP 接口调用，不包含其代码。
