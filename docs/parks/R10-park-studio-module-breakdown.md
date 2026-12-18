# R10 · Park Studio 可复用模块拆解 + 适配 Kling 4.5 视频生产流程的改造清单

| 项 | 值 |
|---|---|
| 目标仓库 | [zinan92/park-studio](https://github.com/zinan92/park-studio)（MIT） |
| 核查版本 | 本地克隆 `main` @ `4f4aa50`（2026-12-11），`pyproject.toml` 声明 `0.6.1` |
| 核查时间 | 2026-12-17 |
| 核查方式 | 全量 clone（`git fetch --unshallow`，76 commits）+ 逐文件阅读 + 本地实跑测试 |
| 本团队仓库 | `kling4.5` 在本次执行环境中**不可读取**（Team materials 不可用、`/workspace` 为空起步）。因此本文中"我们项目"一侧**仅依据需求目标流程**描述，不含对现有代码的假设。 |
| 交付物定位 | 决策文档：哪些模块抄、怎么改、改到什么程度、3 周内不做什么 |

---

## 0. 结论先行（TL;DR）

**该抄的只有 4 件"契约与骨架"，不是功能。**

1. **MCP 工具层骨架**：`TOOLS` 声明 + `dispatch_tool` 纯转发 + stdio JSON-RPC 循环，结构简单到可整段照抄、只替换工具表（`mcp_server.py:30-208`, `211-325`, `407-420`）。
2. **SOP 模板建模**：`steps[]` 上带 `owner: human|agent` 字段，把"谁负责哪一步"变成数据而非文档（`workflow.py:20-59`）。
3. **SQLite 单文件 + 线程安全连接代理 + 幂等 DDL**：`_LockedConnection` 直接可用（`db.py:14-108`）。
4. **SSE 事件协议与命名**：`seq/type/ts` + 业务字段扁平展开 + 前端按事件名分组刷新（`events.py:21-38`; `static/js/core.js:1210`）。

**必须自建、Park Studio 里没有实现的 5 件（这是本次改造的真正工作量）。**

| # | 能力 | Park Studio 现状 | 证据 |
|---|---|---|---|
| 1 | 成本估算与预算闸门 | **完全没有**。全仓无 cost/token/price 记账，只有操作流水与同步状态 | `db.py:176-183`, `337-346`；`grep -rn "cost\|费用\|token" --include=*.py src` 仅命中封面算法变量与文案 |
| 2 | 生成任务提交与轮询 | 没有视频生成。唯一的"任务表"是**内存字典**，进程重启即丢 | `cutter.py:604-657` |
| 3 | 审批不可被 Agent 自签 | 用 `confirmed=True` 参数自证，Agent 可自行传入 | `publisher.py:1672-1673`; `mcp_server.py:196-207` |
| 4 | 质量审核 | 只有"人眼看预览 + 平台数据回填"，无机审 rubric、无逐镜 accept/reject | `workflow.py:136-141`; `metrics.py:1111+` |
| 5 | 知识沉淀 | 归档只是清空在制位；`publish.json` 落盘与复盘表是结果数据，不是可检索的经验 | `workflow.py:613-766`; `publisher.py:426-477` |

**明确不抄**：CDP 自动填表（`cdp.py`、`publisher.py:1061-1542`）、官方 CLI 真发布（`publisher.py:1662-1759`）、macOS 原生链路（Swift 挑帧/断行、launchd、DMG）、12 平台运营与评论线索（`operations.py`）、2656 款素材库（`materials.py`）。

**3 周能交付的现实范围**：只做 P0（单 provider + SQLite + 无对象存储 + 11 个 MCP 工具 + 一个审核页），P1 视进度，P2 明确出界。理由见 §8.1。

---

## 1. 核查结论：前期判断的逐条对账

> 规则：每条给"结论 / 证据 / 需要的修正"。证据均为 `文件:行号`，可自行打开核对。

### 1.1 判断为**准确**的

| 前期判断 | 结论 | 证据 |
|---|---|---|
| MCP 约 15 个 stdio 工具 | **精确为 15 个**，另有 2 个 `resources`（`park-studio://status`、`://workflows`） | `mcp_server.py:30-208`, `364-391` |
| 本地优先、数据留本机 | 数据落 `~/.park-studio/studio.db`，配置 `config.yaml`（`0o600`），Cookie 走独立 Chrome profile | `db.py:95-107`; `config.py:109-113`, `148-164`; `cdp.py:60-64` |
| 三套 SOP 模板 `talk_video / screen_or_broll / text_card` | 准确，均为线性步骤表，每步带 `owner` 与文案 | `workflow.py:20-59` |
| 单条在制约束 | 准确，靠 KV 单键 `workflow_active_item` 实现 | `workflow.py:61`, `68-93` |
| 输入是已拍好的原片 | 准确。`.mp4/.mov` 路径 → ffprobe → 本地转写 → 规划 | `workflow.py:360-510`; `cutter.py:127-160`, `206-282` |
| 不做视频生成、未接 Kling/Sora/Veo | 准确。全仓无相关调用；`kling/sora/veo` 仅命中素材目录 JSON 的文案字段 | `grep -ril "kling\|sora\|veo3\|runway"` → 仅 `bundled_catalog/catalog/*.json` |
| 真正的"生成"只有封面图 | 准确：Codex CLI `image_gen`（需本机 codex 登录）+ ffmpeg 本地兜底 | `covers.py:283-383`, `395-478` |
| SSE 实时看板 | 准确：`GET /api/events` → `StreamingResponse(events.BUS.subscribe())` | `app.py:902-908`; `events.py:51-69` |
| 人机边界"写成机器可读规则" | 部分准确，但分散在 **4 处**，且只有 2 处是代码强制（见 §1.3） | `workflow.py:220-227`; `mcp_server.py:20-28`; `README.md:320-324`; `publisher.py:61-96` |
| macOS 专属栈 | 准确，但**可分级**：硬依赖仅在挑帧/断行/转写/守护，核心 API 与 SQLite 在 Linux 可跑（实测见 §1.4） | `covers.py:28-30`, `158-236`; `cutter.py:237-260`; `daemon.py:1-25`; `desktop/macos/ParkStudioApp.swift` |

### 1.2 判断为**不准确 / 需修正**的

| 前期判断 | 实际情况 | 证据 | 对我们的影响 |
|---|---|---|---|
| "SOP 状态机" | **不是状态机，是线性步骤表 + 硬编码跃迁**。没有 `allowed_transitions`、没有当前态校验；`produce_package` 可以从任意阶段被调用，`apply_decisions` 也不校验前置 | `workflow.py:96-101`（仅取 index）、`231-310`、`513-610`、`613-766` | 我们涉及钱和对外发布，**必须补显式转移表 + 守卫**，不能照抄"函数即状态" |
| "覆盖选题→写稿→粗剪→封面→发布→复盘" | MCP 工具**不覆盖剪辑渲染**：`/api/cut/{id}/render`、`/api/cut/{id}/proofread` 只有 HTTP，无对应 MCP 工具；封面也只能通过 `produce_package` 间接触发 | `mcp_server.py:30-208`（无 cut 类工具） vs `app.py:1921-1955`（cut 路由只走 HTTP） | MCP 覆盖面要按我们流程重划，不能以为"有 SOP 就有工具" |
| "失败退避" | 只有 **AI HTTP 层 3 次线性退避**（0.8s、1.6s）+ 引擎链式回退；剪辑任务失败只记日志不重试；发布侧是"断点续传 + 文件指纹"，不是退避 | `ai.py:219-248`, `148-176`; `cutter.py:635-647`; `publisher.py:99-165`, `1695-1699` | 生成任务必须自建**持久化重试（指数退避 + 上限 + 幂等键）**，Park Studio 无可抄实现 |
| "成本/失败记录" | **成本：没有**。失败记录：有 3 处（`daemon_logs` 操作流水、`platform_sync_state` 的 `status/error_msg/last_attempt_at/last_success_at`、`publish_checkpoints.json` 的 `error`） | `db.py:176-183`, `337-346`, `573-609`; `publisher.py:110-165` | 失败记录模式可抄；**成本账本必须从零设计**（本次核心增量） |
| "诚实空态" | 分析/复盘页确实零伪造（源码注释明示）；**但首次启动会 seed 演示数据**：2 条选题、1 份示例逐字稿/镜头表、EP41/EP42 两个发布期次，需手动 purge 才回到 Clean Slate | `metrics.py:4`; `operations.py:4`; `db.py:374-570`; `app.py:862-876` | 我们**不要 seed 业务数据**；空态就是空态，演示走独立 fixture DB |
| "不建议照搬多平台批量发布" | **结论对，但理由要更硬**：CDP 路径确实是"只填不点发"+DOM 拦截；但 `studio_commit_cli_publish` 在 `confirmed=True` 下会**通过官方 CLI 真实投稿**（抖音） | `publisher.py:61-96`（拦截）、`33`；`publisher.py:1662-1759`; `mcp_server.py:196-207` | 风险点不是"能不能自动发"，而是"**Agent 可以自己把 confirmed 传成 true**"——我们的审批必须不可自签 |
| "单条在制"是优点 | 对我们**是缺点**：一个视频项目天然多镜头并行、多项目排队；KV 单键无 DB 约束，多进程会互相覆盖 | `workflow.py:61-93` | 改为 `projects` 表 + `stage` 列 + 并发上限（`quota`），不做全局单条 |

### 1.3 人机边界的真实强度（重要）

| 位置 | 形式 | 是否机器强制 |
|---|---|---|
| `workflow.py:20-59` | 模板里 `owner: human/agent` | 否，仅数据 + 前端展示 |
| `workflow.py:220-227` | `get_studio_status().rules` 字符串数组 | 否，写给 Agent 读 |
| `mcp_server.py:20-28` | `SERVER_INSTRUCTIONS` 自然语言 | 否，靠模型自觉 |
| `publisher.py:61-96` | 注入 DOM 拦截"发布/投稿"按钮点击 | **是**（仅 CDP 路径，浏览器内） |
| `publisher.py:1672-1673` | `if not confirmed: raise` | **是**，但 `confirmed` 由调用方（含 Agent）给 |
| `publisher.py:1668`, `1715` | `private_status=1` 仅自己可见 | 半强制，默认 0（公开），由调用方决定 |

**结论**：Park Studio 的"硬边界"实际上是**软约定 + 两个可绕过的代码开关**。我们做 Kling 时，审批必须是"服务端写入的、带审批人身份的、Agent 无写权限的记录"，否则等于没有。

### 1.4 实跑验证（不是读 README）

```bash
# 环境：Linux, Python 3.13.5, ffmpeg/ffprobe 存在于 /usr/bin
python3 -m venv .venv
./.venv/bin/pip install fastapi uvicorn pyyaml httpx websockets pytest
PYTHONPATH=src ./.venv/bin/python -m pytest -q
# → 69 passed, 2 warnings in 34.87s
```

补充事实：

- `tests/test_step3.py:309-327`、`test_step4.py:79-95` 在检测到 `ffmpeg` 时会跑**真实合成渲染**，本次 Linux 环境命中了该分支并通过。
- 说明：**核心 API + SQLite + schema + SOP + MCP + ffmpeg 管线在 Linux 可运行**；macOS 依赖集中在 `covers.py` 的 Vision Swift 脚本、`mlx-whisper`、`daemon.py` 的 launchd，以及 `cdp.py:99` 的 `_bring_to_front_macos`。
- GitHub 元数据（2026-12-17 抓取）：`createdAt = 2026-11-23`，star **90**（与交接的 89 同量级）；LICENSE 为 MIT，版权 `Copyright (c) 2026 Park (zinan92)`。

---

## 2. 仓库画像（决定改造策略的 6 个数字）

| 指标 | 值 | 含义 |
|---|---|---|
| 源码规模 | `src/park_studio` 25 个模块，**19,122 行** | 中等偏大，全量通读不现实 |
| 最大单文件 | `app.py` **3,047 行**（路由 + 业务 + 静态托管） | 典型"早期项目"结构，路由层不可复用 |
| 前三文件占比 | `app.py` + `publisher.py`(1,940) + `metrics.py`(1,773) ≈ **35%** 代码 | 这三块恰好是我们**不需要**的（发布/采集） |
| 前端 | 原生 JS **9,593 行** + 1.4MB 静态资源，零构建 | 可读但无组件化；SSE 收到事件后**全量重拉** `syncFromBackend()`（`core.js:1196-1209`） |
| 历史 | 76 commits，2026-11-22 → 2026-12-11，**单作者**，5 个 tag（v0.1.0–v0.5.0） | 20 天 5 个版本 → 接口稳定性预期低 |
| 测试 | 13 个文件 / **69 用例全通过**（Linux, Py3.13） | 测试写法（monkeypatch 打桩外部 AI、假 mp4 字节）值得照抄 |

**版本漂移实例**（作为"API 可能破坏性变更"的实证）：`pyproject.toml` 写 `0.6.1`，而 MCP `serverInfo.version` 仍为 `0.6.0`（`mcp_server.py:343`）。同一发布里两处版本号不一致，说明没有单一版本源。

---

## 3. 模块拆解

复用度定义：

- **直接复用**：拷贝即可，几乎不改。
- **改写**：保留结构与思路，需重写关键实现（约 30%–70% 可用）。
- **仅参考**：只借设计判断/协议/命名，代码基本重写。
- **不采用**：不引入。

### 3.1 总表

| # | 模块 | 关键文件（行） | 职责 | 复用度 | 理由 / 迁移要点 |
|---|---|---|---|---|---|
| 1 | MCP 工具契约 | `mcp_server.py:30-208`, `211-325`, `328-404`, `407-420` | 15 工具声明、dispatch 转发到本地 HTTP、stdio JSON-RPC | **改写** | 骨架极干净（纯转发、无业务），可直接照抄；但需加：`schemaVersion`、工具 `readOnlyHint` 注解、幂等键入参、progress 通知、去掉 `commit_cli_publish` 类写操作 |
| 2 | SOP 模板 | `workflow.py:20-59`, `96-101` | 3 套线性步骤 + owner + 文案 | **改写** | 保留 `steps[{id,label,owner,desc}]`；补 `transitions` 表、前置校验、阶段枚举落库 |
| 3 | 在制项约束 | `workflow.py:61-93` | KV 单键存当前 item（大 JSON） | **仅参考** | 单键无约束、并发覆盖、大 JSON 字段不可查询；改用 `projects` 表 |
| 4 | SSE 事件总线 | `events.py:1-76` | 线程安全内存 pub/sub，20s 心跳，队列 64 满丢旧 | **改写** | 协议与事件命名直接可用；但无鉴权、无持久化、无补发、跨进程无效 → 加 `events` outbox 表 + `Last-Event-ID` 续传 |
| 5 | SQLite 层 | `db.py:14-108`, `110-353`, `356-370` | 线程安全连接代理、WAL、幂等 schema、迁移 | **改写** | `_LockedConnection` 与 PRAGMA 组合可直接用；表结构仅 `publish_episodes`/`daemon_logs` 思路可借，业务表全部重设 |
| 6 | FastAPI 路由层 | `app.py`（3,047） | 全部 REST + 静态托管 + 内联业务 | **仅参考** | 单文件巨兽，路由与业务耦合；我们按 `routers/projects.py` 等拆分 |
| 7 | 发布引擎 | `publisher.py:1061-1542`, `1543-1660` | CDP 并行填表、串行 UI 队列、断点续传、流式等封面 | **不采用** | 平台条款与合规风险；但 **3 个模式要借**：文件指纹、提交前截图存档、`awaiting_user` 暂停态 |
| 8 | CDP 客户端 | `cdp.py:26-398`, `399-440` | 自研 Chrome DevTools 客户端 + Cookie 导入导出 | **不采用** | Kling 走官方 HTTP API；Cookie 导出属凭据外泄面，服务端禁用 |
| 9 | 封面 | `covers.py:158-236`, `283-383`, `395-478` | Vision 挑帧、Codex image_gen、ffmpeg 三画幅 | **仅参考** | macOS+闭源 CLI 双依赖；但"多画幅派生 + 取首帧做审核缩略图"思路可用 |
| 10 | 剪辑/转写 | `cutter.py`, `videocut.py` | 转写、删口误、压停顿、ASS 字幕、-16 LUFS | **仅参考** | 我们输入是生成片段，无需删口误；`probe_video`、SRT 解析、拼接滤镜图可局部借 |
| 11 | Editroom 桥接 | `editroom.py:74-135`, `153-288` | 引擎解析、帧对齐 `editSpec` | **仅参考** | `editSpec`（帧对齐的时间线 JSON）可作为"分镜 → 剪辑指令"中间表示，思路值得继承 |
| 12 | 指标/复盘 | `metrics.py:1111+` | 12 平台采数、KPI、周报 | **仅参考** | 采数实现与平台 DOM 强绑定；只借"口径文档化 + 零伪造"原则 |
| 13 | 平台能力矩阵 | `platforms.py:27-125` | 每平台 publish/followers/works/retention + tier | **仅参考** | 这个"能力 × 稳定性等级"表结构**很适合平移成模型能力矩阵**（支持首尾帧/时长/比例/音频） |
| 14 | 官方 CLI 路由 | `platform_cli.py:72-146`, `815+` | 官方 CLI 优先、失败回落 CDP | **不采用** | 与平台账号强绑定，服务端多用户不可用 |
| 15 | 运营 | `operations.py` | 评论聚类、线索、AI 分身 | **不采用** | 与我们流程无关 |
| 16 | 对标拆解 | `benchmarks.py:799-960` | 7 角度拆解 prompt + 结构化输出 | **仅参考** | prompt 结构与"先转写再拆解"顺序可复用到"参考片 → 提示词" |
| 17 | Obsidian 只读 | `vault.py:575-737` | 白名单目录只读扫描、检索 | **仅参考** | 只读挂载 + 目录白名单做法可作知识库输入侧规范 |
| 18 | 主动巡检 | `proactive.py:46-62`, `128-204`, `224-354` | 静默时段、收件箱、`dedup_key` 去重、文件夹轮询 | **改写** | `inbox_items.dedup_key UNIQUE` + 静默时段很实用；把"扫目录"换成"扫任务状态" |
| 19 | 素材库 | `materials.py` | 2656 款素材 + 预览 | **不采用** | 与生成流程无关 |
| 20 | 工程目录规范 | `projects.py:1-40` | 单期目录约定（final/上传/文案.txt） | **仅参考** | 我们需 `assets/{sha256}` 内容寻址 + 归档目录，不必沿用 |
| 21 | AI 引擎 | `ai.py:110-216`, `219-248`, `310-324` | 多 CLI 后端、3 次退避、JSON 抽取 | **改写** | 服务端不该依赖 CLI；但"统一入口 + `extract_json_block` + 明确中文报错"直接抄 |
| 22 | 配置 | `config.py:10-106`, `126-164` | YAML 深合并 + 默认值 | **仅参考** | 密钥不得进 YAML；改 env / systemd credentials |
| 23 | 依赖体检 | `deps.py` | ffmpeg/whisper/yt-dlp/node/chrome 检测与一键装 | **仅参考** | `doctor` 概念保留，安装器改为容器镜像 |
| 24 | launchd 守护 | `daemon.py` | macOS 开机自启 plist | **不采用** | Linux 用 systemd（§7.1） |
| 25 | CLI | `server.py:51-172` | `serve/doctor/cookies/mcp install` | **仅参考** | `doctor` 保留；`cookies` 必须删 |
| 26 | 前端 | `static/js/*.js`（9,593 行） | 6 工作台、SSE 联动、i18n | **仅参考 + 局部改写** | SSE 消费、toast、`hash` 路由可借；但事件后全量重拉、无视频对比播放器，审核台要重写 |
| 27 | macOS 壳 | `desktop/macos/ParkStudioApp.swift`（553 行） | WKWebView 封装 | **不采用** | 我们服务端 Linux + 浏览器 |
| 28 | 测试 | `tests/*.py`（13 文件 / 69 用例） | 端到端、打桩外部依赖、假 mp4 字节 | **直接复用** | 组织方式与 monkeypatch 手法可直接照搬；`test_milestone1_mcp.py` 是很好的 MCP 契约测试模板 |

### 3.2 四个值的细看

**(1) MCP 层为什么值得抄结构、不值得抄内容**

```python
# mcp_server.py:30-46 —— 声明即契约
{
  "name": "studio_get_status",
  "description": "...",
  "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
}
# mcp_server.py:232-235 —— dispatch 纯转发，无业务逻辑
if name == "studio_get_status":
    return _call_backend("GET", "/api/workflow/status", base_url=base_url, timeout=30.0)
```

优点：工具层与业务层解耦，HTTP 是唯一真相，SSE 自然联动。
缺陷：`handle_jsonrpc` 只实现 `initialize/ping/tools/*/resources/list|read`（`328-404`），没有 `notifications/cancelled`、`prompts`、`logging`，也没有 `outputSchema` 与 `structuredContent`；工具间存在"先 GET status 再 POST"的组合调用（`280-289`, `315-319`），在并发下会取到别的在制项。**我们改成显式传 `project_id`/`task_id`，禁止隐式全局上下文。**

**(2) SOP 模板的可用与不可用**

可用：`owner` 字段把"人写稿 / Agent 转写"变成结构化数据，可在 UI、MCP 提示、校验三处复用（`workflow.py:220-227` 就是同一份规则换了个形态）。
不可用：步骤跃迁散落在 4 个函数里，`ingest_video` 会顺手 `start_item`（`375-381`），`produce_package` 不检查是否已拍板。**我们做 `transitions` 表 + `guard` 函数**，非法转移统一报 `E_INVALID_STATE`。

**(3) SSE 协议值得抄，实现要换**

```json
{"seq": 17, "type": "package_ready", "ts": 1765000000.123, "itemId": "...", "route": "#pub-pack", "toast": "..."}
```
前端按事件名注册同一处理器（`core.js:1210`），收到就 `syncFromBackend()`。简单可靠。
问题：`_subs` 是**进程内列表**（`events.py:18`），多 worker / 重启后事件丢失；`Queue(maxsize=64)` 满了丢最旧（`events.py:53`）；无鉴权（`app.py:902`）。
→ 我们落 `events` 表 + `Last-Event-ID` 补发；单进程部署时保留内存扇出。

**(4) 发布引擎里真正值钱的三个模式（代码不抄，模式抄）**

| 模式 | 出处 | 我们的用法 |
|---|---|---|
| 文件指纹续跑 | `_file_fingerprint` = `size:mtime:name`（`publisher.py:99-108`），指纹变化才重做 | 生成任务用 `sha256(prompt+params+model)` 作幂等键，避免重复提交计费 |
| 提交前截图存档 | `publish_tasks.screenshot_path` + `awaiting_user` 态（`publisher.py:1513`） | 审核态必须绑定"被审的具体产物"（`asset_id`）而非项目 |
| 并发执行 + 串行 UI | `semaphore(max_concurrent)` + `ui_lock`（`publisher.py:1589-1592`） | 我们反过来：提交可并发（受配额），**审核与审批必须串行且留痕** |

---

## 4. 差距映射：Park Studio 六工位 vs Kling 4.5 六阶段

| Kling 4.5 阶段 | Park Studio 最接近的东西 | 覆盖度 | 缺口（必须新建） |
|---|---|---|---|
| ① 需求结构化 | `topics.title/body` + `start_item(title, script)` | **20%** | 无 schema（目标/受众/卖点/必现元素/禁忌/时长/比例/语言/参考片）；无版本；无"人写事实、Agent 不得编造"的字段级约束 |
| ② 分镜与提示词 | `abRollPlan`、`shots_json`、`editSpec` | **25%** | 这些是**剪辑指令**（A/B-roll、时间码），不是生成提示词；无提示词版本、无 negative、无模型参数、无 seed 管理 |
| ③ 成本估算与审批 | 无 | **0%** | 价目表、估算器、预算闸门、审批单、审批人身份、审批与对象的绑定 |
| ④ 生成任务提交与轮询 | `CutJobManager`（内存）、`publish_checkpoints.json` | **5%** | 无 provider 适配、无任务表、无幂等、无超时/取消、无退避、无回调 |
| ⑤ 质量审核 | `awaitingHuman` + 人眼看预览 | **10%** | 无机审 rubric、无逐镜结论、无对比播放、无"驳回原因"结构化 |
| ⑥ 归档与知识沉淀 | `clear_active_item` + `publish.json` 落盘 + 复盘表 | **35%** | 归档只是清位；无"成功提示词库 / 失败案例库 / 模型差异笔记"，无检索注入 |

**一句话**：Park Studio 的流程骨架是"人拍片 → 机器做后期包装"，我们的流程是"人定需求 → 机器生成画面 → 人审片"。**骨架可借，中间三个环节（成本、生成、审核）必须新建。**

---

## 5. 适配改造清单

### 5.1 模块级动作

#### A. 新增（10 个）

| 模块 | 职责 | 关键设计 | 优先级 |
|---|---|---|---|
| `brief` | 需求结构化与版本冻结 | Pydantic `Brief` schema；`source` 字段区分 human/agent；`locked_at` 后只能新增版本 | P0 |
| `shots` | 分镜 CRUD 与顺序 | `UNIQUE(project_id, idx)`；状态机 `draft→planned→approved→generating→generated→accepted/rejected` | P0 |
| `prompts` | 提示词版本（不可变） | 每次修改插入新行；`UNIQUE(shot_id, version)`；记录 `created_by` 与 `change_note` | P0 |
| `pricing` | 价目表与估算 | `price_book` 带 `effective_from/to`；估算结果**快照单价**写进审批单，避免调价后历史失真 | P0（静态表可先手填） |
| `budget` | 预算闸门 | `projects.budget_cents/spent_cents`；提交前校验 `spent + estimate <= budget`，否则 `E_BUDGET_EXCEEDED` | P0 |
| `approvals` | 审批单（唯一可信审批源） | `gate` 枚举 + `subject_hash`；Agent 只读不写；写入口在 UI/CLI | P0 |
| `generation` | provider 适配与任务编排 | `Provider` 抽象：`submit/poll/cancel/parse`；幂等键唯一约束；`provider_task_id` 可空（提交前即落库） | P0 |
| `worker` | 轮询与重试 | 独立进程；`next_poll_at` 列驱动；指数退避 `min(2^n * 5s, 10min)`；上限后可人工重试 | P0 |
| `qc` | 质量审核 | 机审（规则 + 可选视觉模型打分）+ 人审（accept/reject + 理由枚举）；写 `reviews` | P1 |
| `knowledge` | 知识沉淀 | 成功提示词模式、失败案例（含错误码）、模型差异；标签 + 可选向量检索 | P2 |

#### B. 替换（6 处）

| 原实现 | 替换为 | 原因 |
|---|---|---|
| KV 单键 `workflow_active_item`（`workflow.py:61-93`） | `projects` 表 + `stage` 列 + 转移校验 | 单键无约束、不可查询、并发覆盖 |
| 内存 `CutJobManager`（`cutter.py:604-657`） | `generation_tasks` 表 + worker 进程 | 重启丢任务；无重试；无进度持久化 |
| 进程内 `EventBus`（`events.py`） | `events` 表（outbox）+ 内存扇出；多实例时换 Redis/NATS | 无补发、无鉴权、跨进程无效 |
| `config.yaml` 明文密钥（`config.py`） | env / systemd `EnvironmentFile`（`0600`）/ 密钥服务 | 服务端不能把 key 落在可读文件 |
| macOS 依赖（Vision Swift、mlx-whisper、launchd） | ffmpeg/ffprobe + PIL/字幕烧录；`faster-whisper`（可选）；systemd | Linux 优先部署 |
| `confirmed=true` 自证式发布（`publisher.py:1672`） | `approvals` 表 + 审批人身份 + 二次确认页面 | Agent 不得自签 |

#### C. 删减（不引入）

`cdp.py`、`publisher.py` 的填表/官方 CLI 部分、`platform_cli.py`、`operations.py`、`materials.py`、`metrics.py` 的平台采集器、`benchmarks.py` 的 CDP 抓取、`desktop/macos`、`daemon.py`、`scripts/*.sh`（DMG/官网部署）。

> 依据：这些部分合计约 **7.4k 行**（`publisher` 1940 + `metrics` 1773 + `benchmarks` 1209 + `platforms` 875 + `operations` 850 + `cdp` 479 + `materials` 283 ≈），占源码 39%，且与我们的目标流程无关。其中 `platforms.py` 只借"能力 × 稳定性等级"的表结构（§3.1 #13），代码不搬。

#### D. 保留并改写（4 个）

`mcp_server.py`（结构）、`events.py`（协议）、`db.py`（连接层）、`ai.py`（LLM 统一入口 + JSON 抽取）。

### 5.2 文件级改造清单（以 park-studio 为底）

| 动作 | 文件 | 具体改动 |
|---|---|---|
| 拷贝后改 | `mcp_server.py` | ① `TOOLS` 全量替换为 §6.2 清单；② `dispatch_tool` 加 `schemaVersion` 校验与幂等键透传；③ 增加 `tools/list` 的 `annotations.readOnlyHint`；④ 删除 `install_mcp_config` 的 cookies 相关能力 |
| 拷贝后改 | `db.py:14-108` | 保留 `_LockedConnection` + PRAGMA；`SCHEMA` 换成 §7.2；`_seed_if_empty` **整段删除** |
| 拷贝后改 | `events.py` | 保留 `EventBus` 与 SSE 帧格式；`publish()` 内**先写 `events` 表再扇出**；`subscribe(last_event_id)` 支持补发 |
| 拷贝后改 | `ai.py:219-248`, `310-324` | 保留退避与 JSON 抽取；把"CLI 后端"换成"HTTP provider + 结构化输出校验（jsonschema）" |
| 只读参考 | `workflow.py` | 抄 `steps[{id,label,owner,desc}]` 与 `nextForAgent` 提示词写法，其余重写 |
| 只读参考 | `proactive.py:128-204` | 抄 `inbox_items.dedup_key` + 静默时段，用于"任务长时间无进展"提醒 |
| 直接复用 | `tests/test_milestone1_mcp.py` | 作为 MCP 契约测试模板：monkeypatch 掉外部调用，断言事件序列与阶段跃迁 |
| 删除 | `cdp.py`, `platform_cli.py`, `operations.py`, `materials.py`, `desktop/`, `daemon.py` | 不进入我们的代码库 |

---

## 6. MCP 工具设计（Kling 4.5）

### 6.1 设计原则（与 Park Studio 的差异）

| 原则 | Park Studio | 我们 |
|---|---|---|
| 上下文 | 隐式全局"在制项"，工具内部先查 status | **显式 `project_id` / `task_id`**，无全局态 |
| 审批 | `confirmed=true` 参数 | **审批只能由 UI 写入**；MCP 仅 `request_approval` / `get_approval` |
| 幂等 | 文件指纹 | **显式 `idempotency_key`** + DB 唯一约束，重复提交返回原任务 |
| 长任务 | 同步阻塞到完成（`timeout=300`） | **提交即返回**（`queued`），轮询/SSE 推进 |
| 错误 | 字符串 error + `isError` | **结构化错误码**（§6.5），Agent 可分支处理 |
| 版本 | 无 | 每个出参带 `schemaVersion`；工具名稳定，字段只增不改 |

### 6.2 工具清单

**P0（3 周内必须，11 个）**

| # | 工具名 | 读/写 | 输入（关键字段） | 输出（关键字段） | 人类审批点 |
|---|---|---|---|---|---|
| 1 | `k45_get_status` | 读 | `project_id?` | `stage`, `nextForAgent`, `pendingApprovals[]`, `budget{limit,spent,remaining}`, `counters{pendingTasks,failedTasks}` | — |
| 2 | `k45_create_project` | 写 | `title`, `template`(`ad_short\|narrative\|product_demo`), `budget_cents`, `owner` | `project{id,code,stage}`, `schemaVersion` | —（创建本身不花钱） |
| 3 | `k45_upsert_brief` | 写 | `project_id`, `payload{objective,audience,selling_points[],must_include[],must_avoid[],duration_s,aspect,language,refs[]}`, `source`(`human\|agent:draft`) | `brief{version,locked_at}`, `validation{}` | **A1 需求冻结**：Agent 只能写草案，`locked_at` 仅由 A1 通过时服务端写入 |
| 4 | `k45_generate_shots` | 写 | `project_id`, `brief_version`, `max_shots` | `shots[{id,idx,duration_ms,shot_type,scene,dialogue,status}]` | **A2 分镜定稿**：逐镜或批量 approve |
| 5 | `k45_revise_prompt` | 写 | `shot_id`, `positive`, `negative`, `params{model,duration_s,ratio,resolution,seed}`, `note` | `promptVersion{id,version,params}` | 绑定 **A2**（提示词变更使已批预算失效） |
| 6 | `k45_estimate_cost` | 读 | `project_id`, `scope`(`all\|shot_ids[]`) | `lines[{shot_id,model,unit,quantity,amount_cents}]`, `total_cents`, `price_book_version` | —（只算不批） |
| 7 | `k45_request_approval` | 写 | `project_id`, `gate`, `subject{type,id,hash}`, `note` | `approval{id,state:pending,expires_at}` | 创建审批请求（≠通过） |
| 8 | `k45_get_approval` | 读 | `approval_id` 或 `project_id` | `approvals[{gate,state,decided_by,decided_at,note}]` | — |
| 9 | `k45_submit_generation` | 写 | `project_id`, `items[{shot_id,prompt_version_id}]`, `idempotency_key` | `tasks[{task_id,state:queued,attempt}]`, `blocked[]` | **A3 预算审批**：未批则整体拒绝 `E_APPROVAL_REQUIRED` |
| 10 | `k45_get_generation` | 读 | `task_id?` / `project_id` | `tasks[{state,progress,attempt,error_code,asset_urls[],cost_cents}]` | — |
| 11 | `k45_archive_project` | 写 | `project_id`, `summary`, `knowledge{tags[],notes}` | `project{stage:archived}`, `knowledgeIds[]` | **A4 归档确认**（可选，默认要求人工点确认） |

**P1（第 2 周视进度）**

| # | 工具名 | 读/写 | 输入 | 输出 | 审批 |
|---|---|---|---|---|---|
| 12 | `k45_cancel_generation` | 写 | `task_id`, `reason` | `task{state:canceled}`, `refund_estimate_cents` | — |
| 13 | `k45_retry_generation` | 写 | `task_id`, `reason`, `bump_budget?` | `task{state:queued,attempt++}` | 追加费用超阈值 → 重新走 A3 |
| 14 | `k45_record_review` | 写 | `task_id`, `rubric{identity,motion,text,safety}`, `verdict`(`pass\|fail\|needs_human`), `note` | `review{id,score,verdict}` | 机审可自动；`verdict=pass` 仍需 **A4 人审** |
| 15 | `k45_get_costs` | 读 | `project_id?`, `from`, `to`, `group_by`(`project\|model\|day`) | `rows[]`, `total_cents` | — |
| 16 | `k45_search_knowledge` | 读 | `query`, `kind?`, `limit` | `items[{title,body,tags,score}]` | — |

**明确不暴露给 Agent 的工具（服务端 UI / CLI 专用）**

| 能力 | 原因 |
|---|---|
| `approve` / `reject` | Agent 若能调用，审批即形同虚设（Park Studio 的 `confirmed=true` 就是这个坑） |
| `set_price_book` / `adjust_budget` | 影响成本闸门，必须财务/负责人操作 |
| `delete_project` / `purge` | 不可逆操作，仅 UI + 二次输入项目编号 |

### 6.3 审批点（5 个 gate）

| Gate | 触发时机 | 审批人 | 通过后允许 | 失效条件 |
|---|---|---|---|---|
| **A1 `brief_freeze`** | `upsert_brief` 后 | 需求方 | 生成分镜 | brief 内容变更 |
| **A2 `shot_lock`** | `generate_shots` + `revise_prompt` 后 | 导演/主创 | 进入成本估算 | 任一 shot/prompt 变更（`subject_hash` 变化） |
| **A3 `budget`** | `submit_generation` 前 | 负责人/财务（超阈值时） | 提交生成任务 | 估算金额变化、价目表版本变化、超 `expires_at` |
| **A4 `output_accept`** | `record_review` 后 | 审核人 | 归档 / 进入下游 | 产物 `asset_id` 变化 |
| **A5 `publish`**（如涉及对外分发） | 归档后 | 账号持有人 | 对外发布 | 复用 Park Studio"只填不点发"原则：Agent 最多准备素材 |

**三条硬约束（写进服务端代码，不是文档）**

1. `approvals` 表的写操作只存在于 UI/CLI 路由，MCP 层无对应 handler（`dispatch_tool` 白名单里没有 `approve`）。
2. `submit_generation` 执行前**重新计算** `cost` 并比对 `approvals.subject_hash`，不匹配即拒绝——防止"批了 A 版提示词、提交 B 版"。
3. 审批记录与被审对象**双向可查**：`approvals.subject_id` ↔ `reviews.task_id` ↔ `costs.task_id`。

### 6.4 项目状态机（含转移校验）

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> brief_locked: A1 通过
    brief_locked --> shots_locked: A2 通过
    shots_locked --> cost_approved: A3 通过
    cost_approved --> generating: submit_generation
    generating --> qc: 全部任务 succeeded
    generating --> generation_failed: 存在 failed 且超重试上限
    generation_failed --> generating: retry_generation
    qc --> accepted: A4 通过
    qc --> shots_locked: 人审驳回（改提示词）
    accepted --> archived: archive_project
    draft --> canceled: cancel
    brief_locked --> canceled: cancel
    archived --> [*]
```

| 当前态 | 允许的下一态 | 守卫 |
|---|---|---|
| `draft` | `brief_locked`, `canceled` | brief 字段完整 + `source=human` |
| `brief_locked` | `shots_locked`, `canceled` | 每镜有 `current_prompt_version`，且 params 合法 |
| `shots_locked` | `cost_approved` | 存在未过期的 `budget` 审批且 `subject_hash` 匹配 |
| `cost_approved` | `generating` | 预算未超；每镜 `status=approved` |
| `generating` | `qc`, `generation_failed` | 任务终态聚合 |
| `qc` | `accepted`, `shots_locked` | 全部机审 `pass` 才允许进 A4 |
| `accepted` | `archived` | 归档摘要非空 |

> Park Studio 没有这层：任意函数都能被调（`workflow.py:613` 的 `produce_package` 只检查"有没有 item"）。我们把这层做成**单一入口** `transition(project_id, action, actor)`，所有写接口都过它。

### 6.5 错误码（Agent 可分支）

| 码 | 含义 | Agent 应采取的动作 |
|---|---|---|
| `E_INVALID_STATE` | 当前阶段不允许该操作 | 读 `k45_get_status` 后重试 |
| `E_APPROVAL_REQUIRED` | 缺少对应 gate 的有效审批 | 调 `k45_request_approval` 并提示人 |
| `E_APPROVAL_EXPIRED` | 审批过期或 `subject_hash` 不匹配 | 重新申请审批 |
| `E_BUDGET_EXCEEDED` | 超项目/单次预算 | 停止，向人报告金额缺口 |
| `E_IDEMPOTENT_REPLAY` | 幂等键已存在 | 直接用返回的原任务，不重复提交 |
| `E_PROVIDER_RATE_LIMIT` | 上游限流（带 `retry_after_s`） | 等待后重试，勿立即重提 |
| `E_PROVIDER_AUTH` | 凭据无效 | 停止，报运维 |
| `E_CONTENT_POLICY` | 上游内容审核拒绝 | 记录到 `reviews`，提示改写提示词，**不要自动重试** |
| `E_TASK_TIMEOUT` | 轮询超时 | 转人工判断是否取消 |
| `E_ASSET_MISSING` | 产物下载/校验失败 | 重试下载（不改任务状态） |

### 6.6 SSE 事件（沿用 Park Studio 命名风格）

| 事件 | 载荷要点 |
|---|---|
| `project.created` / `brief.updated` / `brief.locked` | `projectId`, `version` |
| `approval.requested` / `approval.decided` | `approvalId`, `gate`, `decidedBy` |
| `budget.warning` | `projectId`, `remainingCents`, `ratio` |
| `shots.generated` / `prompt.revised` | `projectId`, `shotIds[]` |
| `task.submitted` / `task.progress` / `task.succeeded` / `task.failed` | `taskId`, `state`, `progress`, `errorCode` |
| `review.recorded` / `shot.accepted` | `reviewId`, `assetId`, `verdict` |
| `project.archived` | `projectId`, `knowledgeIds[]` |

---

## 7. 落地建议

### 7.1 技术栈与部署形态

| 层 | 选择 | 理由 |
|---|---|---|
| 运行时 | Python 3.12（实测 3.13 可跑通其 69 项测试，但部分视频/图像库轮子仍滞后，取稳） | Park Studio 要求 ≥3.11（`pyproject.toml`） |
| Web | FastAPI + uvicorn，**`--workers 1`** | SQLite 单写者 + 进程内 SSE；要扩容时先换 Postgres + Redis（§8.5） |
| DB | SQLite（WAL、`busy_timeout=10000`、`foreign_keys=ON`） | 沿用 `db.py:102-107` 的 PRAGMA 组合；单机足够 |
| 任务 | 独立 worker 进程（同一 venv，`python -m k45.worker`） | 与 API 解耦；重启不丢任务（任务在表里） |
| 媒体 | `ffmpeg`/`ffprobe`（探测、抽帧、拼接、转码、缩略图） | Linux 可用，实测 Park Studio 的 ffmpeg 分支在 Linux 通过 |
| 前端 | 先原生 JS 单页（参考 `core.js` 的 SSE 消费），不引构建链 | 3 周内不折腾前端工程化；审核台需要视频对比，用原生 `<video>` 双联即可 |
| 部署 | systemd（API + worker 两个 unit）+ Caddy 反代 + 127.0.0.1 绑定 | 与 `server.py` 一致默认只听本地；对外用反代加 Basic Auth/OIDC |

目录建议：

```text
/opt/k45/
  app/            # FastAPI routers（projects/briefs/shots/tasks/reviews/approvals/costs/events）
  core/           # config, db, migrations, ids, clock, errors
  domain/         # 状态机、预算、审批、估算（纯函数，可单测）
  providers/      # base.py（抽象）, kling.py, fake.py（离线联调用）
  worker/         # poller, retry, scheduler
  mcp/            # server.py（stdio 瘦客户端）, tools.py（声明）
  web/            # 静态审核台
  tests/          # 契约测试 + 领域单测 + fake provider 端到端
/var/lib/k45/
  k45.db  assets/<sha256>/  exports/
```

systemd 示例（API）：

```ini
[Unit]
Description=K45 API
After=network-online.target

[Service]
Type=simple
User=k45
WorkingDirectory=/opt/k45
EnvironmentFile=/etc/k45/k45.env      # 0600，放 KLING_API_KEY 等
ExecStart=/opt/k45/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8800 --workers 1 --timeout-keep-alive 30
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

worker 同构，仅 `ExecStart=/opt/k45/.venv/bin/python -m worker.main`，并加 `Restart=on-failure`。

### 7.2 最小数据模型

原则：**金额用整数分**；**时间统一 UTC ISO8601 字符串**；**所有派生物可追溯到提示词版本与任务**；**审批与费用不软删**。

```sql
CREATE TABLE projects (
  id INTEGER PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,            -- 对外短号，如 P-2026-0007
  title TEXT NOT NULL,
  template TEXT NOT NULL,               -- ad_short | narrative | product_demo
  stage TEXT NOT NULL DEFAULT 'draft',
  owner TEXT NOT NULL,
  budget_cents INTEGER NOT NULL DEFAULT 0,
  spent_cents INTEGER NOT NULL DEFAULT 0,
  currency TEXT NOT NULL DEFAULT 'CNY',
  archived_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX idx_projects_stage ON projects(stage);

CREATE TABLE briefs (                  -- 需求结构化，版本化
  id INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(id),
  version INTEGER NOT NULL,
  payload_json TEXT NOT NULL,          -- 目标/受众/卖点/必现/禁忌/时长/比例/语言/参考片
  source TEXT NOT NULL,                -- human | agent（写 locked 时强制 human）
  locked_at TEXT,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(project_id, version)
);

CREATE TABLE shots (
  id INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(id),
  idx INTEGER NOT NULL,
  duration_ms INTEGER NOT NULL,
  shot_type TEXT,                      -- wide | medium | close | product
  scene TEXT,                          -- 画面描述（结构化）
  dialogue TEXT,
  status TEXT NOT NULL DEFAULT 'draft',
  current_prompt_version INTEGER,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(project_id, idx)
);

CREATE TABLE prompt_versions (         -- 不可变版本
  id INTEGER PRIMARY KEY,
  shot_id INTEGER NOT NULL REFERENCES shots(id),
  version INTEGER NOT NULL,
  positive TEXT NOT NULL,
  negative TEXT,
  params_json TEXT NOT NULL,           -- {model,duration_s,ratio,resolution,seed}
  model TEXT NOT NULL,
  created_by TEXT NOT NULL,            -- human | agent:<name>
  change_note TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(shot_id, version)
);

CREATE TABLE generation_tasks (
  id INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(id),
  shot_id INTEGER NOT NULL REFERENCES shots(id),
  prompt_version_id INTEGER NOT NULL REFERENCES prompt_versions(id),
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  idempotency_key TEXT NOT NULL UNIQUE,   -- sha256(prompt+params+model) 或调用方提供
  provider_task_id TEXT,
  state TEXT NOT NULL DEFAULT 'queued',   -- queued|submitted|running|succeeded|failed|canceled|expired
  attempt INTEGER NOT NULL DEFAULT 1,
  next_poll_at TEXT,
  progress INTEGER NOT NULL DEFAULT 0,
  error_code TEXT,
  error_msg TEXT,
  raw_submit_json TEXT,
  raw_result_json TEXT,
  submitted_at TEXT,
  finished_at TEXT,
  updated_at TEXT NOT NULL
);
CREATE INDEX idx_tasks_poll ON generation_tasks(state, next_poll_at);

CREATE TABLE assets (
  id INTEGER PRIMARY KEY,
  task_id INTEGER NOT NULL REFERENCES generation_tasks(id),
  kind TEXT NOT NULL,                  -- video | poster | last_frame | caption
  path TEXT NOT NULL,                  -- assets/<sha256>.mp4
  sha256 TEXT,
  bytes INTEGER,
  duration_ms INTEGER,
  width INTEGER,
  height INTEGER,
  created_at TEXT NOT NULL
);

CREATE TABLE costs (                   -- 一次计费事件（不合并、不软删）
  id INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(id),
  task_id INTEGER REFERENCES generation_tasks(id),
  category TEXT NOT NULL,              -- generation | llm | storage | retry
  provider TEXT NOT NULL,
  quantity REAL NOT NULL,              -- 秒 / 千 token / 次
  unit TEXT NOT NULL,
  unit_price_cents INTEGER NOT NULL,   -- 快照单价
  amount_cents INTEGER NOT NULL,
  currency TEXT NOT NULL DEFAULT 'CNY',
  billable INTEGER NOT NULL DEFAULT 1,
  note TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_costs_project ON costs(project_id, created_at);

CREATE TABLE approvals (               -- 唯一可信审批源
  id INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(id),
  gate TEXT NOT NULL,                  -- brief_freeze | shot_lock | budget | output_accept | publish
  subject_type TEXT NOT NULL,          -- brief | shots | budget_plan | asset
  subject_id TEXT NOT NULL,
  subject_hash TEXT NOT NULL,          -- 被审内容的指纹，防"批 A 提 B"
  request_json TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'pending',
  requested_by TEXT NOT NULL,
  decided_by TEXT,
  decided_at TEXT,
  decision_note TEXT,
  expires_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_approvals_lookup ON approvals(project_id, gate, state);

CREATE TABLE reviews (
  id INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(id),
  shot_id INTEGER REFERENCES shots(id),
  task_id INTEGER REFERENCES generation_tasks(id),
  asset_id INTEGER REFERENCES assets(id),
  level TEXT NOT NULL,                 -- auto | human
  rubric_json TEXT NOT NULL,           -- {identity,motion,text,safety}
  score REAL,
  verdict TEXT NOT NULL,               -- pass | fail | needs_human
  reviewer TEXT,
  note TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE events (                  -- SSE 补发 + 审计
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  type TEXT NOT NULL,
  project_id INTEGER,
  payload_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE knowledge (               -- 沉淀
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,                  -- prompt_pattern | failure_case | model_note
  project_id INTEGER REFERENCES projects(id),
  shot_id INTEGER REFERENCES shots(id),
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  tags_json TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL
);

CREATE TABLE price_book (              -- 价目表版本化
  id INTEGER PRIMARY KEY,
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  unit TEXT NOT NULL,                  -- second | image | request
  unit_price_cents INTEGER NOT NULL,
  currency TEXT NOT NULL,
  effective_from TEXT NOT NULL,
  effective_to TEXT,
  source_note TEXT NOT NULL,           -- 官方定价页 URL + 抓取日期（必须写）
  UNIQUE(provider, model, effective_from)
);
```

设计要点（与 Park Studio 的对比）：

- Park Studio 把整个在制项塞进一个 KV JSON（`workflow.py:81-88`），字段变更多、无法索引；这里全部拆表。
- `approvals.subject_hash` 是**新增的关键字段**：Park Studio 无此概念，导致"批完再改"无痕迹。
- `costs.unit_price_cents` 快照单价：Park Studio 连成本表都没有，`price_book` 的 `effective_from` 是防止历史账目被调价污染的必需设计。
- `generation_tasks.prompt_version_id` 外键：**产物永远能追到那一次提示词**，这是知识沉淀与复盘的前提。

### 7.3 分阶段 MVP

| 阶段 | 周期 | 交付 | 退出标准（可验证） | 明确不做 |
|---|---|---|---|---|
| **P0 闭环** | 第 1 周 | 项目/brief/分镜/提示词单版本；静态价目表 + 估算；手动审批页；**单 provider** 提交 + 轮询 + 落资产；人审 accept/reject；归档摘要；**11 个 P0 MCP 工具**；契约测试 | 用 fake provider 跑完 1 个项目 3 个镜头：`draft → archived`，`costs` 合计与 `projects.spent_cents` 一致，每笔费用能追到 `approval_id` 与 `task_id` | 多 provider、向量检索、成本报表、SSE 补发 |
| **P1 可控** | 第 2 周 | 提示词多版本对比；`subject_hash` 绑定审批；预算闸门与超支拦截；**worker 退避重试 + 断点恢复 + 幂等**；机审 rubric + 抽帧对比页；SSE 事件流 | 强杀 worker 后重启，任务自动续跑且**不重复计费**；重复 `submit_generation` 返回 `E_IDEMPOTENT_REPLAY` 且只产生一条 `costs` | 多租户、对象存储、移动端 |
| **P2 沉淀** | 第 3 周（可裁剪） | 知识库检索与提示词注入；成本报表与日报；多模型路由/降级 | 同类需求第二次做：`search_knowledge` 能召回上次成功提示词并直接复用为 `prompt_version` | 自动发布、数字人、配乐、批量投放 |

> 若 3 周只剩 2 周：**砍掉 P2，P1 只保"重试 + 幂等 + 预算闸门"三项**——这三项直接关系到钱和可恢复性，机审可降级为纯人工。

### 7.4 不建议 fork 整个仓库

理由（可复核）：

1. 39% 代码（发布/采集/素材）与我们无关，删改成本 > 重写成本。
2. `app.py` 3,047 行单文件，路由与业务耦合，改造时会持续踩到无关分支。
3. 上游是 20 天 5 个版本的单作者项目，接口不稳定（§1.2、§8.2）；fork 后每次上游改动都是冲突源。

**建议做法**：新建仓库，把 `events.py`、`db.py:14-108`、`mcp_server.py:30-208/211-325`、`tests/test_milestone1_mcp.py` 作为"参考实现"拷进来改，其余按 §7.2 重写。在文件头注明来源与 MIT 声明（§8.3）。

### 7.5 验证方式（提交前必做）

| 层 | 验证 | 对应 Park Studio 的做法 |
|---|---|---|
| 领域逻辑 | 状态机全转移表单测（含非法转移） | 无（他们的跃迁无校验），我们补 |
| 金额 | 估算 vs `costs` 汇总对账；调价后历史不变 | 无，我们补 |
| 幂等 | 同 `idempotency_key` 并发提交 10 次 → 1 任务 1 费用 | 无，我们补 |
| 恢复 | `kill -9` worker，重启续跑 | 无（内存 job 表，`cutter.py:604-657`），我们补 |
| 上游 | `fake.py` provider 全程离线跑通；真实 provider 只做冒烟 | `tests` 全量 monkeypatch 外部 AI 的思路（`test_milestone1_mcp.py:31-60`） |
| MCP | `tools/list` schema 快照 + 每个工具的错误码断言 | `test_milestone1_mcp.py` |

---

## 8. 风险

### 8.1 项目仅 3 周、单作者

| 项 | 事实 | 影响 | 缓解 |
|---|---|---|---|
| 上游成熟度 | 76 commits / 20 天 / 单作者 / 5 个 tag / 19k 行 | "能跑"≠"能改"；结构仍在变动 | 只抄 4 个骨架文件，不 fork |
| 我们工期 | 3 周要覆盖 6 个阶段 + MCP + 审核台 | 范围必然溢出 | 严格按 §7.3 的 P0 退出标准验收；P2 可弃 |
| 关键路径 | 生成 provider 联调不可控（审核/限流/回调） | 阻塞整条链路 | P0 就用 `fake.py` 打通全流程，真实 provider 并行冒烟；provider 抽象从第一天就存在 |
| 单点 | 一人负责开发 + 联调 + 部署 | 请假/阻塞即停摆 | 把"可演示闭环"锁在 P0 第一周末，之后每项都是增量 |

### 8.2 API 可能破坏性变更（双向风险）

**上游（Park Studio）**：

- 3 周内 5 次版本跳（`git tag` → v0.1.0…v0.5.0），`pyproject` 0.6.1 与 MCP `serverInfo` 0.6.0 已不一致（`mcp_server.py:343`）。
- MCP 工具无 `schemaVersion`、无弃用策略；工具内部存在"GET status → POST"的隐式依赖（`mcp_server.py:280-289`, `315-319`），上游改字段即断。
- 结论：**不做 git submodule / 不做运行时依赖**，只抄代码。

**下游（Kling 4.5）**：

- 我们尚未拿到官方 API 文档：端点、字段名、状态枚举、回调、并发限制、计费口径、内容审核返回码**全部待核实**（§9）。
- 缓解：`providers/base.py` 定义我们的领域模型，`kling.py` 只做映射；所有上游原始响应存 `raw_submit_json/raw_result_json`，字段变更时可在不改历史数据的前提下重放解析。
- 版本策略：工具出参带 `schemaVersion`；只增字段不改语义；`price_book.source_note` 记录定价来源与抓取日期。

### 8.3 许可与合规

| 项 | 结论 | 依据 |
|---|---|---|
| Park Studio 许可 | MIT，可商用、可修改、可闭源分发；**必须保留版权声明与许可全文** | `LICENSE`：`Copyright (c) 2026 Park (zinan92)` |
| 仓库内无 NOTICE | 无额外条款；但第三方依赖（FastAPI/MIT、Starlette/BSD、uvicorn/BSD、httpx/BSD、PyYAML/MIT）需自行汇总声明 | `pyproject.toml` |
| 不引入的闭源件 | Vision Swift 脚本为本仓库源码（可抄但需 macOS）；**Codex `image_gen` 是外部 CLI，不可随我们分发** | `covers.py:283-383` |
| 平台条款 | CDP 填表与"官方 CLI 直发"均可能违反平台自动化条款；我们**整体不采用** | `publisher.py:4-7`, `1662-1759` |
| 凭据 | Park Studio 支持 Cookie 导出（600 权限）；服务端**禁止**任何账号凭据落盘明文 | `cdp.py:399-440` |
| 生成内容合规 | 需关注：深度合成/AI 生成标识、肖像与商标、训练数据来源、商用授权范围（Kling 侧条款待核实） | 待核实 |
| 内部数据 | `assets/` 可能含未公开素材；归档与知识库需设访问控制与保留期 | 自建 |

### 8.4 技术与产品风险

| 风险 | 说明 | 缓解 |
|---|---|---|
| SQLite 单写者 | API + worker 并发写会 `database is locked` | 沿用 `busy_timeout`；worker 批量短事务；超量即迁 Postgres |
| 长任务与超时 | 生成可能分钟级；HTTP 同步等待会拖死连接 | 提交即返回 + 轮询/SSE；`generation_tasks.next_poll_at` 驱动 |
| 事件丢失 | 进程内总线（`events.py`）重启即丢 | `events` 表 + `Last-Event-ID` 补发 |
| 成本失控 | 重试、失败计费、并发叠加 | 预算闸门 + 单次阈值 + `E_BUDGET_EXCEEDED` 硬拦；`costs` 逐笔落库 |
| 生成质量不可控 | 同提示词多次结果差异大 | 保留 seed；每镜多候选（P1）；机审筛选后再人审 |
| 审核积压 | 人工成为瓶颈 | 抽帧对比页 + 机审预筛 + 批量 accept（仅对机审全 pass 的镜头） |
| 密钥 | 上游 key 高价值 | systemd `EnvironmentFile` 0600 / 密钥服务；日志脱敏 |

### 8.5 已知会先撞上的天花板

1. **单进程 API**：一旦要多副本，SSE 与内存扇出失效 → 必须 Postgres + Redis（P2 之后）。
2. **资产存储**：`assets/` 单盘到 TB 级会拖慢备份 → 对象存储 + CDN 签名 URL。
3. **多租户**：`projects.owner` 是字符串，不是权限模型；对外开放前需补 RBAC。

---

## 9. 待核实清单（不要当成结论用）

| # | 事项 | 当前状态 | 建议核实方式 |
|---|---|---|---|
| 1 | Kling 4.5 官方 API：端点、鉴权、提交/查询/取消、状态枚举、回调、并发与 QPS | **完全未核实** | 读官方文档 + 沙箱冒烟；把返回体原样存 `raw_*_json` |
| 2 | Kling 4.5 计费口径：按秒/按次/按分辨率；失败是否计费；重试是否重复扣费 | **未核实** | 官方定价页 + 小额实测；`price_book.source_note` 必填 |
| 3 | 内容审核返回结构与拒绝粒度（整单/单镜） | **未核实** | 构造边界提示词实测；映射到 `E_CONTENT_POLICY` |
| 4 | 生成任务最长耗时与超时策略 | 未核实 | 实测 P95；据此设 `next_poll_at` 与超时 |
| 5 | 我们团队仓库 `kling4.5` 现有代码与约定 | **本次环境不可读** | 由父 Agent 补仓库权限或提供代码后重做"改造落点"章节 |
| 6 | Park Studio 的 CDP 发布链路在 Linux 的真实可用性 | 未验证（测试全部打桩/跳过浏览器） | 若未来确需分发，再单独验证，不进本次范围 |
| 7 | Park Studio 首次启动 seed 数据是否会在真实用户机上出现 | 代码显示会（`db.py:374-570`），但 README 声称"严格零假数据" | 可起一次服务看 `publish_episodes`；本结论仅供参考 |
| 8 | Star 数 89 → 实测 90（2026-12-17） | 已核对，量级一致 | GitHub 页面 `stargazerCount` |
| 9 | Park Studio 是否声明正式 API 稳定性承诺 | 未发现任何 semver/兼容承诺文档 | 全仓检索无 `deprecat`/`breaking change` 策略 |

---

## 10. 附录：证据索引与复现命令

### 10.1 关键证据（按本文出现顺序）

| 主题 | 位置 |
|---|---|
| 15 个工具声明 | `src/park_studio/mcp_server.py:30-208` |
| 工具 → HTTP 转发 | `src/park_studio/mcp_server.py:211-325` |
| JSON-RPC 处理（仅 initialize/ping/tools/resources） | `src/park_studio/mcp_server.py:328-404` |
| stdio 循环 | `src/park_studio/mcp_server.py:407-420` |
| MCP 版本与 pyproject 不一致 | `src/park_studio/mcp_server.py:343`；`pyproject.toml` |
| 3 套 SOP 模板 + owner | `src/park_studio/workflow.py:20-59` |
| 单条在制 KV | `src/park_studio/workflow.py:61-93` |
| 机器可读 rules | `src/park_studio/workflow.py:220-227` |
| 阶段跃迁（无校验） | `src/park_studio/workflow.py:276`, `477`, `599`, `746` |
| SSE 总线 | `src/park_studio/events.py:15-76` |
| SSE 路由 | `src/park_studio/app.py:902-908` |
| 前端 SSE 消费（全量重拉） | `src/park_studio/static/js/core.js:1191-1215` |
| SQLite 连接代理 + PRAGMA | `src/park_studio/db.py:14-108` |
| Schema | `src/park_studio/db.py:110-353` |
| 首次启动 seed | `src/park_studio/db.py:374-570` |
| 操作流水 | `src/park_studio/db.py:573-577` |
| 同步状态（失败记录） | `src/park_studio/db.py:337-346`, `580-609` |
| DOM 发布防误触 | `src/park_studio/publisher.py:61-96` |
| 文件指纹 / 断点 | `src/park_studio/publisher.py:99-165`, `1695-1699` |
| 并发填表 + 串行 UI | `src/park_studio/publisher.py:1589-1592` |
| 官方 CLI 真发布 | `src/park_studio/publisher.py:1662-1759` |
| 平台本地化画像 | `src/park_studio/publisher.py:573-599` |
| 6 动机标题 | `src/park_studio/publisher.py:738-835` |
| 内存任务表 | `src/park_studio/cutter.py:604-657` |
| AI 退避与回退 | `src/park_studio/ai.py:148-176`, `219-248` |
| JSON 抽取 | `src/park_studio/ai.py:310-324` |
| macOS Vision 挑帧 | `src/park_studio/covers.py:28-30`, `158-236` |
| Codex 封面 | `src/park_studio/covers.py:283-383` |
| launchd | `src/park_studio/daemon.py:1-25` |
| 能力矩阵（可平移为模型矩阵） | `src/park_studio/platforms.py:27-125` |
| 真实 ffmpeg 测试分支 | `tests/test_step3.py:309-327` |
| MCP 契约测试模板 | `tests/test_milestone1_mcp.py:12-100` |

### 10.2 复现命令

```bash
git clone https://github.com/zinan92/park-studio.git
cd park-studio
git fetch --unshallow
git log --reverse --format='%ad' --date=short | head -1   # 2026-11-22
git log -1 --format='%ad' --date=short                    # 2026-12-11
git log --format='%an' | sort | uniq -c                   # 单作者
git tag                                                   # v0.1.0 … v0.5.0

python3 -m venv .venv
./.venv/bin/pip install fastapi uvicorn pyyaml httpx websockets pytest
PYTHONPATH=src ./.venv/bin/python -m pytest -q             # 69 passed

# 关键事实自查
grep -rn "kling\|sora\|veo3\|runway" --include=*.py src    # 无命中（仅 catalog JSON 文案）
grep -rn "cost\|费用\|token" --include=*.py src            # 无成本记账
sed -n '20,60p' src/park_studio/workflow.py                # SOP 模板
sed -n '30,208p' src/park_studio/mcp_server.py             # 工具清单
```

---

**文档结论一句话**：Park Studio 给我们的不是代码，而是**四个可验证的骨架决策**（MCP 瘦客户端、owner 字段、SQLite 单写者 + 连接代理、SSE 扁平事件）；它缺的恰好是我们最需要的三件（钱、任务、审批不可自签）。3 周内把它当"设计参考 + 测试写法参考"，而不是"代码基线"，是唯一现实的路径。
