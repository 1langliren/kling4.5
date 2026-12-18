# R01 AI 视频生成平台对比报告

> 项目：AI Video Studio（AI Video Production Agent Team）
> 文档编号：R01
> 版本：v1.0（研究稿）
> 研究日期：2026-12-17（Asia/Shanghai）
> 研究范围：Kling 官方平台/API/MCP、fal.ai、Runware，附 Higgsfield 作为创作平台参考
> 核心对象：Kling 4.5 Preview（`kling-4.5-preview`）

---

## 0. 阅读说明

### 0.1 研究方法与边界

- 本报告只使用**公开可访问的资料**：官方文档、官方定价页、官方博客、第三方平台模型页与文档。
- **未调用任何付费视频生成 API**，未注册付费账号，未产生任何视频生成费用。
- 所有价格均为**页面标价快照**，不是结算价；币种、折扣、区域（中国大陆/海外）、活动期均可能不同。
- 凡是官网需要登录或依赖前端脚本渲染、抓取时无法取得数值的内容，一律标注 **待核实**，不做推算填充。
- 报告区分「官方价格」与「第三方平台转售价」。第三方价格可能包含其自身加价或补贴，**不能当作官方价格**。

### 0.2 证据等级（沿用项目规划书第 2.3 节）

| 等级 | 含义 | 本报告中的典型来源 |
|---|---|---|
| A | 官方文档、官方公告、官方定价页 | kling.ai 文档与定价页、fal.ai 模型页、runware.ai 模型页 |
| B | 多个独立来源一致 | 多个第三方页面给出同一档价格 |
| C | 单个公开作品/教程/媒体报道 | 单一科技媒体报道的消费端价格 |
| D | 研究推论 | 由单价推算的总价、选型判断 |

> 注：本报告中「第三方平台自身的定价页」属于该平台的 A 级证据（对其自身计费而言是官方口径），但**对 Kling 官方价格只是 B/C 级间接证据**。表中会同时标注两种视角。

### 0.3 来源编号

正文用 `[S1]`–`[S26]` 引用，完整链接、访问日期见第 8 节。

---

## 1. 结论摘要

1. **Kling 4.5 Preview 已于 2026-12-14 面向订阅用户开放、2026-12-15 开放 API Beta**，官方 API 为独立模型路径（`/text-to-video/kling-4.5-preview`、`/image-to-video/kling-4.5-preview`、`/draft-to-video/kling-4.5-preview`），并支持 3–45 秒单次直出、480p 草稿 → 1080p 成片。[S2][S3][S14]（A）
2. **三家的计费口径不同**：Kling 官方 API 按「积分/Unit × 秒」计费；fal.ai 按「美元/秒」计费；Runware 也按「美元/秒」计费但存在限时折扣与原价两套数字。**不能直接横向比较单价**，必须先统一到「每秒输出、同一分辨率、同一时长」。[S10][S11][S17][S21]（A）
3. **Kling 4.5 Preview 的官方美元（USD）单价在英文定价页尚未列出**（英文表只列到 Kling 3.0 / O1 / 2.6 / 2.5 Turbo），而中文定价页已列出 4.5 Preview 的积分价：480p 0.4 积分/秒、1080p 1.5 积分/秒，限时特惠分别为 0.3 / 1.2 积分/秒。中文页与英文页不同步，**美元价待核实**。[S10][S11]（A + 待核实）
4. **同一 1080p 每秒单价，三处公开标价不一致**：fal.ai 为 \$0.197/s，Runware 为 \$0.1968/s（标注原价 \$0.246/s），官方中文页折算基准未知。差异约 ±25%，说明**跨平台比价必须以接入当天的实际计费页为准**，不能写死在系统里。[S17][S21]（A，差异属事实观察）
5. **Draft Mode 不是「省钱模式」，而是「试错模式」**：45 秒 1080p 直接生成与「45 秒 480p 草稿 + 45 秒 1080p 转正」相比，后者成本约高 25%（以 fal 单价计算：\$8.87 → \$11.07）。只有在**草稿阶段就淘汰候选**时，草稿才真正省钱。[S5][S17]（D，算术推论）
6. **默认时长是最容易踩的成本坑**：Kling 4.5 Preview 的 `settings.duration` 缺省值为 **30 秒**；不传该参数且提示词里没有明确时长时，按 30 秒计费。[S3]（A）
7. **第一版选型建议**：以 **Kling 官方 API** 为主接入（鉴权、异步任务、回调、错误码、计费明细最完整）；**fal.ai 作为对照与容灾备份**（同一模型、接口更简单、按秒美元计价便于核算）；**Runware 暂不接入**（模型 ID/参数体系与官方差异较大，短期增加适配成本）；**MCP/CLI 仅用于研究与内部实验**，不作为产品运行链路。[S3][S13][S17][S22]（D，选型判断）

---

## 2. 平台与接入形态总览

| 编号 | 平台 / 服务 | 接入形态 | 4.5 Preview 可用性 | 主要用途定位 | 证据 |
|---|---|---|---|---|---|
| P1 | Kling 官方 Web（kling.ai） | 网页/客户端订阅制 | 是（订阅用户早期访问，会员最高 5 折） | 模型体验、官方案例、参数直觉建立 | A [S14][S16] |
| P2 | Kling 官方 API | REST，异步任务 | 是（Beta，2026-12-15 起） | 第一版正式接入方向 | A [S2][S3] |
| P3 | Kling MCP / CLI | 远程 MCP（OAuth）或 CLI | 是（MCP 工具集覆盖视频生成） | 研究、Agent 内实验、批量脚本 | A [S13] |
| P4 | fal.ai | REST Queue API | 是（`kling/v4.5-preview/*`） | 第三方对照、容灾、快速验证 | A [S17][S18] |
| P5 | Runware | REST（`api.runware.ai/v1`） | 是（`klingai:kling-video@4.5-preview`） | 第三方对照、比价 | A [S22] |
| P6 | Higgsfield | 网页创作平台（订阅+积分） | 是（2026-12 changelog 已上线） | 创作者工作流研究 | A [S25][S26] |

> 说明：P4/P5 的「A 级」指其**自身文档**的准确性；它们对 Kling 模型能力的描述属于转述，遇到与官方冲突时以 `[S1]` 能力矩阵为准。

---

## 3. 平台能力矩阵

### 3.1 模型能力（以官方能力矩阵为准）

Kling 4.5 Preview 官方能力（截至 2026-12-17）[S1][S2]：

| 维度 | Kling 4.5 Preview | 备注 |
|---|---|---|
| 模型 ID | `kling-4.5-preview` | A |
| 输入类型 | 文本、图片 | A |
| 时长 | 3–45 秒（整数秒） | A |
| 分辨率 | 480p（草稿）、1080p（成片） | A |
| 画幅比例 | 21:9、16:9、4:3、1:1、3:4、9:16、adaptive | A |
| 原生音频 | 支持（文生视频、图生视频均支持） | A |
| 单/多镜头 | 支持 | A |
| 首帧 / 尾帧 | 支持（尾帧可选，不能只给尾帧） | A |
| 多关键帧 | 不支持 | A |
| Omni Reference（图片/视频/元素参考） | 不支持 | A |
| 视频参考输入 / 视频编辑 | 不支持 | A |
| 音色参考（Voice Reference） | 不支持 | A |
| 动态范围 | SDR（无 HDR） | A |
| 草稿模式 | 支持（480p 草图 → 14 天内转 1080p） | A |
| 提示词模式 | `director`（默认）/ `precision`（企业白名单） | A |

### 3.2 工程接入能力矩阵

| 能力项 | Kling 官方 API | fal.ai | Runware |
|---|---|---|---|
| 鉴权方式 | `Authorization: Bearer <API_KEY>`（控制台创建，支持 IP 白名单）[S6] | `Authorization: Key $FAL_KEY` [S19] | `Authorization: Bearer $RUNWARE_API_KEY` [S23] |
| API 域名 | `https://api-singapore.klingai.com` [S6] | `https://queue.fal.run` [S19] | `https://api.runware.ai/v1` [S23] |
| 任务模型 | 提交任务返回 `task id`，轮询或回调 | 队列：`IN_QUEUE` / `IN_PROGRESS` / `COMPLETED` [S19] | `taskUUID` + `deliveryMethod: async`（默认）[S22] |
| 状态查询 | `GET /tasks?task_ids=` 支持逗号批量 [S5] | `/requests/{id}/status`，支持 SSE 流式 [S19] | `getResponse` 轮询 [S22][S23] |
| 回调 | `options.callback_url` + Webhook Secret 签名 [S9] | `webhook_url` [S19] | `webhookURL` [S22] |
| 取消任务 | 文档未提供取消接口（待核实） | 支持 `PUT .../cancel`（运行中为「请求取消」）[S19] | 文档未强调取消（待核实） |
| 错误码 | 完整分级表（401/400/429/500 系列）[S7] | HTTP 状态码为主（待核实分级细节） | 429 + `Retry-After`，错误码如 `inferenceRateLimitExceeded` [S24] |
| 并发控制 | 按账号 × 模型 × 资源包计算，超限报 `1303` [S8] | 队列排队，未见明确并发上限（待核实） | 组织级「结果/秒」限流 [S24] |
| 结果保留 | 输出 30 天后清理；草稿转正窗口 14 天 [S3][S5] | CDN 可配置过期；请求负载默认保留 90 天 [S20] | 按请求 `ttl` 控制（最小 60 秒），默认值待核实 [S22] |
| 费用透明度 | 查询响应含 `usage.output_duration` 与 `billing` 明细（cash/unit、list_price）[S5] | 模型页标价 + 按秒计费 | `includeCost` 可返回单任务成本 [S22] |
| 单请求多变体 | 未提供（需多次提交，待核实） | 取决于模型参数（待核实） | `numberResults` 1–4 [S22] |

---

## 4. 价格模式

### 4.1 Kling 官方 API（按积分/秒计费）

官方英文定价页（视频）未列出 4.5 Preview；官方中文定价页已列出 [S10][S11]：

| 模型 | 计费方式 | 480p | 1080p | 备注 |
|---|---|---|---|---|
| Kling 4.5 Preview | 按秒，总时长 = 输出时长 | 0.4 积分/秒（限时 0.3） | 1.5 积分/秒（限时 1.2） | 中文页原文「0.4积分/秒 0.3积分/秒限时特惠」 |
| Kling 4.5 Preview（样片生正片） | 按秒，总时长 = 输出时长 | — | 1.5 积分/秒（限时 1.2） | 草稿转正单独计费 |

对照参考（官方英文页同一张表内的其他模型，用于判断「积分↔美元」比例）[S10]：

| 模型 | 720p | 1080p | 4K |
|---|---|---|---|
| Kling 3.0（无声） | 0.6 Units（\$0.084）/s | 0.8 Units（\$0.112）/s | 3.0 Units（\$0.42）/s |
| Kling 2.6（无声） | 0.3 Units（\$0.042）/s | 0.5 Units（\$0.07）/s | — |

- 由英文表可反推 **1 Unit ≈ \$0.14**（0.084/0.6、0.112/0.8、0.42/3.0 三处一致）。
- 若把该比例套用到 4.5 Preview，1080p 约为 **\$0.21/s**，限时约 **\$0.168/s**；480p 约 **\$0.056/s**，限时约 **\$0.042/s**。
- **该换算为 D 级推论**，且与 fal（\$0.197）、Runware（\$0.1968，原价 \$0.246）都不完全一致，因此**不写入系统配置**，仅作为量级参考。[S10][S17][S21]

API 资源包与结算方式（A）[S12]：

- 视频资源包分 **Basic / Pro / General / Flagship** 四档，不同档位支持的模型与能力不同；
- 支持「资源包（unit）」与「账户余额（cash）」两种扣费，查询响应里的 `billing[].charge_type` 会区分 `unit` 与 `cash`；
- 资源包具体售价需登录 `kling.ai/dev/pricing` 查看，**抓取时页面为前端渲染，价格待核实**。

### 4.2 Kling 官方 Web（订阅 + 积分）

官方会员页标价（USD，月付，首月折扣另计）[S16]：

| 套餐 | 月费（标价） | 每月积分 | 每 100 积分单价 | 4.5 Preview 权益 |
|---|---|---|---|---|
| Basic | \$0 | 每日免费额度 | — | 不可用 |
| Standard | \$10（首月 \$6.99） | 660 | \$1.06 | 低至 5 折 |
| Pro | \$37（首月 \$25.99，之后约 \$32.56） | 3,000 | \$0.87 | 低至 5 折 |
| Premier | \$207（首月 \$144.99，之后约 \$181.99） | 18,000 | \$0.81 | 低至 5 折 |
| Ultra+ | \$619（首月 \$432.99，之后约 \$544.99） | 57,000 | \$0.76 | 低至 5 折 |

要点（A）[S16]：

- 订阅权益包含「不限任务并发」「1080p/4K 生成」「去水印」「可商用」等，但 4.5 Preview 的**可用性以当期活动为准**；
- 会员积分与 API 积分**不是同一套计量**，不能互相换算（会员页给的是「100 Credits = \$0.87」，API 页给的是「Units」）。

### 4.3 fal.ai

官方模型页标价（A）[S17][S18]：

| 分辨率 | 单价 | 说明 |
|---|---|---|
| 480p（Draft Mode） | \$0.049 / 秒 | 5 秒草稿 = \$0.245 |
| 1080p | \$0.197 / 秒 | 5 秒成片 = \$0.985 |
| 480p 草稿转 1080p（draft-to-video） | \$0.197 / 秒 | 转正按 1080p 单价再收一次 |

- 计费方式：按输出秒数计费（pay-as-you-go），未见订阅门槛；
- 数据保留：请求负载默认保留 **90 天**（可用 `X-Fal-Store-IO: 0` 关闭）；CDN 文件过期时间可配置（`X-Fal-Object-Lifecycle-Preference`）[S20]；
- 队列 API 支持提交、查询、流式状态、取消、webhook [S19]。

### 4.4 Runware

官方模型/系列页标价（A）[S21][S22]：

| 分辨率 | 现价 | 标注原价 | 说明 |
|---|---|---|---|
| 480p | \$0.0528 / 秒 | \$0.066 / 秒（页面标注 20% OFF） | — |
| 1080p | \$0.1968 / 秒 | \$0.246 / 秒 | — |

- 计费方式：按秒计费；可用 `includeCost` 在响应中返回单任务成本 [S22]；
- 任务形态：`taskType: videoInference` + `taskUUID`，默认异步，支持 `webhookURL` 或轮询 [S22][S23]；
- 支持 `numberResults` 1–4（同参数不同种子出多个结果）[S22]；
- 提供 Zero Data Retention 选项 [S22]；
- 组织级限流按「结果/秒」计，超限返回 429 与 `Retry-After` [S24]。

### 4.5 Higgsfield（创作平台，非 API 接入对象）

官方定价（USD，2026-12-14 更新）[S25]：

| 套餐 | 每月积分 | 月付 | 年付折算 |
|---|---|---|---|
| Free | 0 | 免费 | 免费 |
| Starter | 270 | \$19 | \$19/月（年付 \$228） |
| Plus | 1,200 | 首月 \$47，之后 \$59 | \$30/月（年付 \$360） |
| Ultra | 3,000 | 首月 \$79，之后 \$129 | \$45/月（年付 \$540） |
| Ultra | 6,000 | 首月 \$150，之后 \$250 | \$80/月（年付 \$960） |
| Ultra | 9,000 | 首月 \$225，之后 \$375 | \$115/月（年付 \$1,380） |

- 2026-12 changelog 已上线 Kling 4.5 Preview（单条最长 45 秒、故事大纲自动分镜、480p Draft Mode）[S26]（A）。

### 4.6 成本对照（同一任务口径）

以「**45 秒、1080p、单条成片**」为例（D 级算术，仅用于横向对齐）：

| 路径 | 单价 | 45 秒成本 | 备注 |
|---|---|---|---|
| fal.ai 直出 1080p | \$0.197/s | **\$8.87** | [S17] |
| Runware 直出 1080p | \$0.1968/s | **\$8.86**（原价 \$11.07） | [S21] |
| Kling 官方 API 直出 1080p | 1.5 积分/s（限时 1.2） | 67.5 积分（限时 54 积分） | 美元价待核实 |
| fal.ai 草稿路线 | 0.049 + 0.197 | **\$11.07** | 比直出贵约 25% |
| Runware 草稿路线 | 0.0528 + 0.1968 | **\$11.23** | 比直出贵约 27% |

其他易踩的成本点（A + D）：

- **默认 30 秒**：漏传 `duration` 且提示词未写时长 → 按 30 秒计费；30 秒 1080p 在 fal 为 **\$5.91** [S3][S17]。
- **草稿转正不能改参数**：时长与画幅比例锁定为草稿值，改需求只能重新生成 [S5]。
- **失败是否计费**：官方定价页未明确说明失败任务退费规则，**待核实**；`billing` 字段只在任务结束后返回 [S5]。

---

## 5. 各平台优缺点

### 5.1 Kling 官方 API

**优点（A）**
- 能力定义与参数来源最权威：能力矩阵、字段说明、默认值、限制条件都在同一套文档里 [S1][S3]。
- 错误码体系完整，可区分鉴权、欠费、内容审核、并发超限、服务端错误 [S7]。
- 查询响应自带 `usage.output_duration` 与 `billing` 明细，天然适合做成本对账 [S5]。
- 支持 Webhook 签名（Webhook Secret，独立于 API Key，可轮换）[S9]。
- 支持 IP 白名单，适合服务端部署 [S6]。

**缺点 / 风险（A + D）**
- 处于 **Beta/Preview** 状态，接口与计费可能调整；官方明确「正式开发前需重新核对」[S2][S14]。
- 英文定价页与中文定价页不同步，美元单价缺失，**成本预估需要二次核实** [S10][S11]。
- 并发按「账号 × 模型 × 资源包」计算，资源包档位直接决定吞吐，采购前需确认 [S8]。
- 结果 URL 30 天清理，必须自建转存 [S3]。

### 5.2 fal.ai

**优点（A）**
- 接口形态简单：统一 Queue API，`submit → status → result`，支持 SSE 与 webhook，**可取消** [S19]。
- 按秒美元计价，价格直接可读，便于做预算表 [S17]。
- 数据保留策略清晰且可配置（90 天请求负载、CDN 过期可设）[S20]。
- 同一模型多端点（text-to-video / image-to-video / draft-to-video），便于 A/B 对照。

**缺点 / 风险（A + D）**
- 属于转售层，**模型版本与参数更新滞后于官方**的风险不可完全排除（需每次核对模型页）。
- 参数命名与官方不同，切换服务商需要适配层映射 [S17][S18]。
- 单价高于/低于官方取决于当期活动，不能作为长期基准。

### 5.3 Runware

**优点（A）**
- 单端点聚合多模型，`taskUUID` 统一，`includeCost` 可直接拿到任务成本 [S22]。
- 支持 `numberResults` 1–4，多候选场景少写循环 [S22]。
- 提供 Zero Data Retention，合规场景有加分 [S22]。
- 限流语义清晰（结果/秒、429 + `Retry-After`，且明确「未处理不重复计费」）[S24]。

**缺点 / 风险（A + D）**
- 模型 ID 与参数体系（`width`/`height`、`frameImages`、`draftId`）与官方差异最大，**适配成本最高** [S22]。
- 页面同时展示「折扣价/原价」，比价时容易误读 [S21]。
- 默认 `ttl` 与结果保留策略未在模型页明确给出默认值，**待核实** [S22]。

### 5.4 Higgsfield

**优点（A）**：创作工具链完整（镜头控制、工作流编排），4.5 上线及时，适合研究创作者怎么用 [S25][S26]。
**缺点（A + D）**：订阅+积分制，不适合作为后端 API；无公开任务级 API 文档，自动化能力有限。

### 5.5 Kling MCP / CLI

**优点（A）**：官方托管，OAuth 登录，18 个工具覆盖生成、元素、任务查询；适合研究阶段在 Agent 内快速试验 [S13]。
**缺点（A）**：结果 URL 仅 24 小时；任务提交后**不可取消**；仅支持个人工作区付费积分；非订阅用户仅 1 个并发；5 QPS 限流 [S13]。

---

## 6. 对第一版选型的建议

### 6.1 推荐方案

| 优先级 | 选择 | 理由 | 风险控制 |
|---|---|---|---|
| 主接入 | **Kling 官方 API** | 参数与限制最权威、错误码完整、计费明细可对账 | 版本 Beta，接口字段做适配层隔离；上线前重核文档 |
| 对照/备份 | **fal.ai** | 同模型、按秒美元计价、可取消、队列成熟 | 仅作备份，参数映射走 Provider Adapter |
| 暂不接入 | Runware | 参数体系差异大、适配成本高、短期无独有能力 | 保留为第二阶段候选 |
| 仅研究用 | Kling MCP / CLI | 适合 Agent 内实验与批量脚本 | 不进入产品运行链路；24h URL、不可取消 |
| 仅研究用 | Higgsfield | 创作者工作流与镜头控制参考 | 不作为 API 依赖 |

### 6.2 建议理由（D 级判断，依据见上）

1. **第一版只需一个 Provider**：规划书第 3.2 节要求避免同时接入多个服务商；三家参数命名、状态机、计费口径都不同，同时接入会把「研究期的不确定性」直接放大到工程期。
2. **官方 API 是唯一能拿到完整 `billing` 明细的路径**，这与项目「成本控制 Agent」的目标直接对齐 [S5]。
3. **fal.ai 作为对照的价值在于「可取消」与「统一队列」**，这两点在调试和失败重试阶段能省很多时间 [S19]。
4. **Draft Mode 必须做成显式策略**：默认不启用；只有「镜头/动作不确定、预计会淘汰候选」时才启用，并在预算审批里写明「草稿 + 转正」两笔费用。
5. **价格不写死**：所有单价放进配置表，并标注「查询日期 + 来源 URL + 币种/单位」，与规划书 3.1 节「不将价格硬编码」一致。

### 6.3 接入前必须补齐的核查项

| 核查项 | 当前状态 | 说明 |
|---|---|---|
| Kling 4.5 Preview 官方美元单价 | 待核实 | 英文定价页未列，中文页为积分价 [S10][S11] |
| API 资源包（Basic/Pro/General/Flagship）售价与并发档位 | 待核实 | 需登录 `kling.ai/dev/pricing` [S12] |
| 失败任务是否计费 / 是否返还积分 | 待核实 | 定价页与付费服务条款未明确 |
| 4.5 Preview 帧率（fps）与 1080p 实际像素 | 待核实 | 官方文档未给出 |
| 官方 API 是否支持取消任务 | 待核实 | 文档未列出取消接口 |
| TRAE 对远程 MCP + OAuth 的支持方式 | 待核实 | 需在 TRAE 侧实测 [S13] |
| fal.ai 并发上限与失败计费规则 | 待核实 | 文档未明确 |
| Runware 结果默认保留时长 | 待核实 | 模型页仅说明 `ttl` 可设 [S22] |

---

## 7. 与研究原则的对应

- 本报告**未调用付费视频生成 API**，所有能力描述来自文档与模型页。
- 所有价格均标注来源与查询日期；官方美元价缺失处标注「待核实」，未用第三方价格冒充官方价格。
- 涉及「本平台最优」的判断均标注为 D 级推论，并给出可复核的依据链接。
- 第三方平台的模型描述只作为转述证据；能力结论统一回到官方能力矩阵 [S1]。

---

## 8. 来源索引

| 编号 | 标题 | URL | 类型 | 页面日期 | 访问日期 | 证据 |
|---|---|---|---|---|---|---|
| S1 | Video Capability Map（Kling API 文档） | https://kling.ai/document-api/guides/capability-map/video | 官方文档 | 更新于 2026-10-20 | 2026-12-17 | A |
| S2 | API Updates（含 2026-12-15 4.5 Preview Beta 公告） | https://kling.ai/document-api/updates/api | 官方文档 | 2026-12-15 | 2026-12-17 | A |
| S3 | Kling 4.5 Preview – Text to Video – Create Task | https://kling.ai/document-api/api/video/4-5-preview/text-to-video | 官方文档 | 未标注 | 2026-12-17 | A |
| S4 | Kling 4.5 Preview – Image to Video – Create Task | https://kling.ai/document-api/api/video/4-5-preview/image-to-video | 官方文档 | 未标注 | 2026-12-17 | A |
| S5 | Kling 4.5 Preview – Draft to Video / Query Task | https://kling.ai/document-api/api/video/4-5-preview/draft-to-video | 官方文档 | 未标注 | 2026-12-17 | A |
| S6 | Authentication | https://kling.ai/document-api/api/get-started/authentication | 官方文档 | 未标注 | 2026-12-17 | A |
| S7 | Error Codes | https://kling.ai/document-api/api/get-started/error-codes | 官方文档 | 未标注 | 2026-12-17 | A |
| S8 | Concurrency Rules | https://kling.ai/document-api/api/get-started/concurrency-rules | 官方文档 | 未标注 | 2026-12-17 | A |
| S9 | Callback Protocol / Webhook Signature | https://kling.ai/document-api/api/get-started/callbacks | 官方文档 | 未标注 | 2026-12-17 | A |
| S10 | Basic APIs Pricing – Video（英文） | https://kling.ai/document-api/pricing/base/video | 官方定价页 | 未标注 | 2026-12-17 | A |
| S11 | Basic APIs Pricing – Video（中文，含 4.5 Preview 积分价） | https://klingai.com/document-api/pricing/base/video | 官方定价页 | 未标注 | 2026-12-17 | A |
| S12 | Quick Start（资源包与结算方式） | https://kling.ai/document-api/guides/get-started/quick-start | 官方文档 | 未标注 | 2026-12-17 | A |
| S13 | Kling MCP & CLI Guide | https://kling.ai/app/mcp/guide?lang=en | 官方文档 | 未标注 | 2026-12-17 | A |
| S14 | Kling 4.5 Preview is Now Live! Subscribers Get Early Access | https://kling.ai/blog/kling45preview-is-now-live-subscribers-get-early-access | 官方博客 | 2026-12-14 | 2026-12-17 | A |
| S15 | Kling Skills（Agent Skill 说明） | https://kling.ai/document-api/api/get-started/kling-skills | 官方文档 | 更新于 2026-10-28 | 2026-12-17 | A |
| S16 | Membership Plan（会员定价） | https://kling.ai/app/membership/membership-plan | 官方定价页 | 未标注 | 2026-12-17 | A |
| S17 | fal.ai – Kling 4.5 Preview Text to Video | https://fal.ai/models/kling/v4.5-preview/text-to-video | 第三方模型页 | 未标注 | 2026-12-17 | A（平台自身） |
| S18 | fal.ai – Kling 4.5 Preview Image to Video | https://fal.ai/models/kling/v4.5-preview/image-to-video | 第三方模型页 | 未标注 | 2026-12-17 | A（平台自身） |
| S19 | fal.ai – Queue API: Submit, Check Status, Get Results | https://docs.fal.ai/model-apis/queue | 第三方文档 | 未标注 | 2026-12-17 | A（平台自身） |
| S20 | fal.ai – Data Retention & Storage | https://fal.ai/docs/documentation/model-apis/media-expiration | 第三方文档 | 未标注 | 2026-12-17 | A（平台自身） |
| S21 | Runware – Kling API（系列定价页） | https://runware.ai/collections/family-kling | 第三方定价页 | 未标注 | 2026-12-17 | A（平台自身） |
| S22 | Runware – Kling 4.5 Preview 模型文档 | https://runware.ai/docs/models/klingai-video-4-5-preview | 第三方文档 | 2026-12-14 发布 | 2026-12-17 | A（平台自身） |
| S23 | Runware – Video Generation API | https://runware.ai/video-generation-api | 第三方文档 | 未标注 | 2026-12-17 | A（平台自身） |
| S24 | Runware – Rate Limits | https://runware.ai/docs/models-api/rate-limits | 第三方文档 | 未标注 | 2026-12-17 | A（平台自身） |
| S25 | Higgsfield – Pricing（Markdown 版） | https://higgsfield.ai/pricing.md | 第三方定价页 | 更新于 2026-12-14 | 2026-12-17 | A（平台自身） |
| S26 | Higgsfield – Changelog, December 2026 | https://higgsfield.ai/creator-hub/changelog/2026-12 | 第三方公告 | 2026-12 | 2026-12-17 | A（平台自身） |

> 未列入正式来源但因「仅页面标价、无法核验」而未采信的第三方比价站（如第三方聚合博客与二手转载）：所有数字均未写入本报告。

---

## 附录 A：术语对照

| 概念 | Kling 官方 | fal.ai | Runware |
|---|---|---|---|
| 计费单位 | Unit / 积分 | 秒（USD） | 秒（USD） |
| 任务标识 | `data.id`（task id） | `request_id` | `taskUUID` |
| 状态枚举 | submitted / processing / succeeded / failed | IN_QUEUE / IN_PROGRESS / COMPLETED | 异步响应 + `getResponse` |
| 草稿 | `resolution: 480p` + `draft_id` | `draft_id` / `draft_expires_at` | `inputs.draftId` |
| 画幅控制 | `aspect_ratio`（含 adaptive） | `aspect_ratio` | `width` / `height` |

## 附录 B：待核实清单（汇总）

1. Kling 4.5 Preview 官方 USD 单价（英文定价页缺项）。
2. API 资源包售价与各档并发上限。
3. 失败任务计费/退费规则。
4. 4.5 Preview 帧率、1080p 实际分辨率。
5. 官方 API 是否提供取消接口。
6. TRAE 远程 MCP + OAuth 的兼容路径。
7. fal.ai 并发上限与失败计费。
8. Runware 结果默认保留时长。
