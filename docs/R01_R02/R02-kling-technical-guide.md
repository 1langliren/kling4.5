# R02 Kling 4.5 模型技术说明书

> 项目：AI Video Studio（AI Video Production Agent Team）
> 文档编号：R02
> 版本：v1.0（研究稿）
> 研究对象：Kling 4.5 Preview（模型 ID：`kling-4.5-preview`）
> 研究日期：2026-12-17（Asia/Shanghai）
> 资料语言：官方英文文档为主，中文定价页为辅

---

## 0. 阅读说明

### 0.1 核实原则

- 只写**官方文档明确写出**的内容；官方没写的字段一律标 **待核实**，不推测、不照抄第三方博客。
- 第三方平台（fal.ai / Runware / 聚合站）的描述只用于**交叉印证**，不作为参数来源。
- 模型处于 **Preview / API Beta** 阶段，本文所有字段都可能变化；开发前必须按第 10 节清单重新核对。
- 本文**未调用任何付费生成接口**。

### 0.2 证据等级

| 等级 | 本报告中的含义 |
|---|---|
| A | 官方文档/官方博客原文明确写出 |
| B | 官方多处描述一致，或官方与多个独立平台一致 |
| C | 单一第三方平台描述，仅作参考 |
| D | 本文推论（会显式标注） |

---

## 1. 官方资料索引

| 编号 | 资料 | URL | 更新/发布日期 | 访问日期 | 用途 |
|---|---|---|---|---|---|
| S1 | Video Capability Map | https://kling.ai/document-api/guides/capability-map/video | 2026-10-20 更新 | 2026-12-17 | 模型能力总表 |
| S2 | API Updates（4.5 Preview Beta 公告） | https://kling.ai/document-api/updates/api | 2026-12-15 | 2026-12-17 | 发布状态、端点、草稿模式 |
| S3 | 4.5 Preview – Text to Video | https://kling.ai/document-api/api/video/4-5-preview/text-to-video | 未标注 | 2026-12-17 | 请求/响应字段 |
| S4 | 4.5 Preview – Image to Video | https://kling.ai/document-api/api/video/4-5-preview/image-to-video | 未标注 | 2026-12-17 | 首尾帧规则 |
| S5 | 4.5 Preview – Draft to Video | https://kling.ai/document-api/api/video/4-5-preview/draft-to-video | 未标注 | 2026-12-17 | 草稿转正、查询字段 |
| S6 | Authentication | https://kling.ai/document-api/api/get-started/authentication | 未标注 | 2026-12-17 | 鉴权、域名 |
| S7 | Error Codes | https://kling.ai/document-api/api/get-started/error-codes | 未标注 | 2026-12-17 | 错误处理 |
| S8 | Concurrency Rules | https://kling.ai/document-api/api/get-started/concurrency-rules | 未标注 | 2026-12-17 | 并发与重试 |
| S9 | Callback Protocol / Webhook Signature | https://kling.ai/document-api/api/get-started/callbacks | 未标注 | 2026-12-17 | 回调与签名 |
| S10 | Video Pricing（英文） | https://kling.ai/document-api/pricing/base/video | 未标注 | 2026-12-17 | 计费（未含 4.5） |
| S11 | Video Pricing（中文，含 4.5） | https://klingai.com/document-api/pricing/base/video | 未标注 | 2026-12-17 | 4.5 积分价 |
| S12 | Quick Start | https://kling.ai/document-api/guides/get-started/quick-start | 未标注 | 2026-12-17 | 控制台、资源包 |
| S13 | Kling MCP & CLI Guide | https://kling.ai/app/mcp/guide?lang=en | 未标注 | 2026-12-17 | MCP 工具、限制 |
| S14 | Kling 4.5 Preview is Now Live（官方博客） | https://kling.ai/blog/kling45preview-is-now-live-subscribers-get-early-access | 2026-12-14 | 2026-12-17 | 能力描述、音频、语言 |
| S15 | Kling Skills（Agent Skill） | https://kling.ai/document-api/api/get-started/kling-skills | 2026-10-28 更新 | 2026-12-17 | 任务耗时、素材保留 |
| S16 | Kling 4.0 Release Note（对照） | https://kling.ai/release-note/release-notes/Kling_4 | 2026-10 | 2026-12-17 | 代际差异对照 |
| S17 | fal.ai – Kling 4.5 Preview 模型页 | https://fal.ai/models/kling/v4.5-preview/text-to-video | 未标注 | 2026-12-17 | 第三方交叉印证 |
| S18 | Runware – Kling 4.5 Preview 文档 | https://runware.ai/docs/models/klingai-video-4-5-preview | 2026-12-14 | 2026-12-17 | 第三方交叉印证 |

> 官方未提供独立的「Kling 4.5 Preview 使用手册 / 提示词指南」页面（`/api/usage-guide/kling-4-5-preview` 抓取时无正文），当前可用的一手说明只有 S1–S5、S14。**待核实**是否有后续补充。

---

## 2. 发布状态与定位

| 项目 | 内容 | 证据 |
|---|---|---|
| 发布节奏 | 2026-12-14 面向订阅用户开放；2026-12-15 开放 API Beta | A [S14][S2] |
| 开放范围 | 「API access for select enterprise customers and developers」+ MCP/CLI | A [S14] |
| 状态 | Preview（非正式版），官方称将继续迭代后正式发布 | A [S14] |
| 模型定位 | 长镜头叙事（单次最长 45 秒）、复杂运动、强化声画、草稿模式 | A [S1] |
| 输入模态 | 文本、图片（首帧/尾帧） | A [S1][S4] |
| 与 4.0 的关系 | 4.5 是「更长时长 + 更强提示词遵循」的预览分支；**不是 4.0 的能力超集**（见 4.2） | A [S1][S2] |

---

## 3. 核心参数表

### 3.1 生成能力

| 参数 | 取值 | 默认值 | 证据 |
|---|---|---|---|
| 模型 ID | `kling-4.5-preview` | — | A [S1] |
| 生成模式 | 文生视频、图生视频（首帧/首尾帧）、草稿转正 | — | A [S3][S4][S5] |
| 时长 | 3–45 秒，整数秒（枚举 3,4,…,45） | **30 秒** | A [S3] |
| 分辨率 | 480p（草稿）、1080p（成片） | 1080p | A [S3] |
| 画幅比例 | 21:9、16:9、4:3、1:1、3:4、9:16、adaptive | adaptive | A [S3] |
| 动态范围 | SDR（不支持 HDR） | — | A [S1] |
| 原生音频 | 支持（文生、图生均支持）；官方博客称双声道立体声 | — | A [S1][S14] |
| 单/多镜头 | 支持 | — | A [S1] |
| 首帧 / 尾帧 | 支持（尾帧可选；不支持只给尾帧） | — | A [S1][S4] |
| 多关键帧 | 不支持 | — | A [S1] |
| 提示词模式 | `director`（模型改写）/ `precision`（企业白名单，用户完全自控） | `director` | A [S3] |
| 提示词长度 | 纯英文 ≤ 52,000 字符；纯非英文 ≤ 22,000 字符；混合满足 `E/52000 + N/22000 ≤ 1` | — | A [S3] |
| 水印 | `watermark_info.enabled`，默认 `false`；不支持自定义水印 | false | A [S3] |
| 帧率（fps） | **待核实** | — | — |
| 1080p 实际像素尺寸 | **待核实** | — | — |
| 输出封装 / 码率 | **待核实** | — | — |

> 提示词长度注意：API 文档按「字符数」限制（52,000 / 22,000），官方博客按「token」描述（单条提示词最高 16,000 tokens）[S3][S14]。两者口径不同，实现时以 API 字段限制为准（A → B）。
>
> 交叉印证：fal.ai 与 Runware 的模型页同样标注「3–45 秒、480p/1080p、文本或首/尾帧输入」[S17][S18]，与官方一致（B）。

### 3.2 画幅与时长优先级（A）[S3]

| 参数 | 规则 |
|---|---|
| `aspect_ratio` | 传具体比例时**参数优先**；省略或传 `adaptive` 时，模型先识别提示词中的显式比例（如 "9:16 portrait"）；仍未识别则用 **16:9** |
| `duration` | 传值时**参数优先**；省略时使用提示词中明确写的秒数；都没有则默认 **30 秒** |
| 分辨率 | **只由 `settings.resolution` 控制**，提示词里写 "1080p" 不会改变输出分辨率 |

### 3.3 图片输入约束（图生视频，A）[S4]

| 项目 | 规则 |
|---|---|
| 格式 | `.jpg` / `.jpeg` / `.png` |
| 大小 | ≤ 30 MB |
| 最小边 | 宽、高均 ≥ 300 px |
| 宽高比 | 2:5 – 5:2 之间 |
| 数量 | 必须且只能 1 张首帧；可选 1 张尾帧（合计最多 2 张）；**不允许只给尾帧** |
| 传参 | `url` 或 Base64；`id` 为可选索引，需在提示词中用 `@id` 引用并说明作用 |
| 顺序 | 同时提供首尾帧时，`contents` 数组按「首帧 → 尾帧」顺序排列 |

---

## 4. 能力边界

### 4.1 4.5 Preview 不支持的能力（A）[S1]

| 能力 | 4.5 Preview | 说明 |
|---|---|---|
| Omni Reference（图片/视频/元素参考） | 不支持 | 4.0 / 3.0 Omni / O1 支持 |
| 视频参考 / 视频编辑输入 | 不支持 | 4.0 支持最多 5 段、合计 30 秒 |
| 多关键帧（Multi-Keyframes） | 不支持 | 4.0 支持 |
| 音色参考（Voice Reference） | 不支持 | 2.6 支持 |
| 元素管理（Element） | 不支持 | 4.0 / 3.0 Omni / O1 支持 |
| 动作控制（Motion Control） | 不支持 | 仅 3.0 / 2.6 |
| HDR / 4K | 不支持 | 4.0 支持 10-bit HDR（1080p/4K）与 4K |

### 4.2 与 Kling 4.0 的关键差异（B，依据 S1/S16）

| 维度 | 4.5 Preview | 4.0 |
|---|---|---|
| 最长时长 | 45 秒 | 30 秒 |
| 分辨率 | 480p / 1080p | 720p / 1080p / 4K |
| 画幅 | 含 4:3、3:4 | 21:9 / 16:9 / 1:1 / 9:16 / adaptive |
| 参考能力 | 仅首尾帧 | 图/视频/元素/音色全量参考 |
| 视频输入 | 无 | 有（含编辑） |
| 草稿模式 | 有（480p → 1080p） | 无 |
| 适用场景 | 长镜头、叙事完整度、快速试错 | 参考一致性、4K/HDR、元素复用 |

> D 级推论：**4.5 不是用来替代 4.0 的**，二者应按「长叙事 vs 强参考」分工，而不是按版本号高低排序。

---

## 5. API 接入说明

### 5.1 域名与鉴权（A）[S6]

| 项目 | 内容 |
|---|---|
| 域名 | `https://api-singapore.klingai.com`（原 `https://api.klingai.com` 已迁移，适用于中国大陆以外服务器） |
| 鉴权头 | `Authorization: Bearer <API_KEY>`（`Bearer` 与 Key 之间必须有空格） |
| API Key 获取 | 控制台 `kling.ai/dev/api-key` → 「+ Create a new API Key」；**只显示一次** |
| 安全建议 | 放环境变量；控制台支持 **IP 白名单** |
| 旧版鉴权 | AccessKey + SecretKey → JWT（HS256，`exp` 建议 1800 秒），仅适用于旧版「`model_name` 放在 body」的接口；4.5 Preview 属于新版路径式接口，用 API Key |

### 5.2 任务提交：文生视频（A）[S3]

- `POST /text-to-video/kling-4.5-preview`
- `Content-Type: application/json`

| 字段 | 类型 | 必填 | 默认 | 取值 |
|---|---|---|---|---|
| `prompt` | string | 是 | — | 可同时包含正向与负向描述 |
| `settings.resolution` | string | 否 | `1080p` | `480p` / `1080p` |
| `settings.aspect_ratio` | string | 否 | `adaptive` | 21:9 / 16:9 / 4:3 / 1:1 / 3:4 / 9:16 / adaptive |
| `settings.duration` | int | 否 | `30` | 3–45 |
| `settings.prompt_mode` | string | 否 | `director` | `director` / `precision`（企业白名单） |
| `options.callback_url` | string | 否 | — | 回调地址 |
| `options.external_task_id` | string | 否 | — | 自定义任务 ID，账号内唯一，可用于查询 |
| `options.watermark_info.enabled` | bool | 否 | `false` | 是否同时产出带水印版本 |

```bash
curl --location 'https://api-singapore.klingai.com/text-to-video/kling-4.5-preview' \
  --header 'Content-Type: application/json' \
  --header "Authorization: Bearer ${KLING_API_KEY}" \
  --data '{
    "prompt": "Close-up: A single drop of water falls from the tip of a leaf into a shallow dish, creating concentric ripples that spread outward. Warm light streaming through a nearby window illuminates the ripples with a golden glow. Macro cinematography, photorealistic style.",
    "settings": {
      "duration": 5,
      "resolution": "1080p",
      "aspect_ratio": "16:9"
    },
    "options": {
      "watermark_info": { "enabled": false }
    }
  }'
```

响应（提交成功即返回任务 ID，**不含视频**）：

```json
{
  "code": 0,
  "message": "string",
  "request_id": "string",
  "data": {
    "id": "string",
    "status": "submitted",
    "create_time": 1781080778802,
    "update_time": 1781080794151,
    "external_id": "string"
  }
}
```

### 5.3 任务提交：图生视频（A）[S4]

- `POST /image-to-video/kling-4.5-preview`
- 使用 `contents` 数组承载提示词与首尾帧；**该接口字段表中未列出 `aspect_ratio`**（画幅由首帧决定，具体规则待核实）。

```json
{
  "contents": [
    { "type": "prompt", "text": "A girl sat on the train, looking out the window with a melancholic expression, her head swaying with the train." },
    { "type": "first_frame", "url": "https://p2-kling.klingai.com/kcdn/.../image_25.png" }
  ],
  "settings": { "duration": 10, "resolution": "480p" },
  "options": { "watermark_info": { "enabled": false } }
}
```

首尾帧对象结构：`{ "type": "first_frame" | "last_frame", "url" | "id", "id": "可选索引" }`。

### 5.4 草稿模式与转正（A）[S5]

```text
① 提交 T2V / I2V 任务，settings.resolution = "480p"
        ↓
② 查询任务，取 data[].outputs[].id 作为 draft_id
        ↓
③ POST /draft-to-video/kling-4.5-preview，body 只传 draft_id（+ options）
        ↓
④ 再查询，得到 1080p 成片
```

| 规则 | 内容 |
|---|---|
| 转正接口 | `POST /draft-to-video/kling-4.5-preview` |
| 请求字段 | `draft_id`（必填）、`settings.resolution`（仅支持 `1080p`，省略即 1080p）、`options.*` |
| 不接受 | 提示词、图片等任何输入字段；**时长与画幅不可更改** |
| 有效期 | 草稿任务成功后 **14 天内**可转正；精确截止时间见 `outputs[].expires_at` |
| 文件保留 | 草稿视频本身与普通产物一样保留 **30 天**（过期后仍可下载，但不能转正） |
| 计费 | 两步**分别计费**：草稿按 480p 费率，每次转正按 1080p 费率；只做草稿则只收草稿费 |
| 计费时长 | 转正任务的 `usage.output_duration` 继承草稿的 `output_duration` |
| 前置校验 | 草稿需满足：属于当前鉴权身份、`status=succeeded`、输出为 480p、未过期；否则返回参数错误 |

```bash
curl --location 'https://api-singapore.klingai.com/draft-to-video/kling-4.5-preview' \
  --header 'Content-Type: application/json' \
  --header "Authorization: Bearer ${KLING_API_KEY}" \
  --data '{
    "draft_id": "959936926239691806",
    "settings": { "resolution": "1080p" }
  }'
```

### 5.5 状态查询（A）[S5]

- `GET /tasks?task_ids=<id1>,<id2>` 或 `GET /tasks?external_task_ids=<ext1>,<ext2>`
- 两种参数**不能同时使用**；均支持英文逗号批量。
- 仅支持查询异步任务。

| 字段 | 说明 |
|---|---|
| `data[].status` | `submitted` / `processing` / `succeeded` / `failed` |
| `data[].message` | 失败原因（如触发内容风控） |
| `data[].outputs[].type` | `video` / `image` / `audio` / `element` / `voice` |
| `data[].outputs[].id` | 结果 ID；**480p 时该 ID 即 `draft_id`** |
| `data[].outputs[].url` | 结果 URL，防盗链格式；**生成内容 30 天后清理** |
| `data[].outputs[].watermark_url` | 带水印版本 URL |
| `data[].outputs[].expires_at` | 草稿转正截止时间（草稿任务返回） |
| `data[].outputs[].duration` | 文件实际时长（秒） |
| `data[].usage.input_duration` | 输入视频总时长（4.5 无视频输入，通常为 0） |
| `data[].usage.output_duration` | **计费时长**（秒），按 3.2 规则确定 |
| `data[].billing[]` | 扣费明细：`charge_type`（`cash`/`unit`）、`cash_type`、`amount`、`currency`、`package_type`、`list_price`、`list_price_original` |

> 成本核算必须以 `usage.output_duration` 为准，不要用 `outputs[].duration`（文件实际时长可能存在取整差异）。

### 5.6 回调与签名（A）[S9]

- 提交任务时设置 `options.callback_url`，任务状态变化时服务端主动推送。
- 回调体结构与查询结果的单条任务一致（`id`、`status`、`message`、`create_time`、`update_time`、`external_id`、`outputs`、`usage`、`billing`）。
- **Webhook Signature**：在控制台「Basic Settings → Webhook」创建 **Webhook Secret**（与 API Key 独立），开启后回调请求会附带签名相关请求头，用于校验「来源可信、内容未被篡改、时间戳在有效窗口内」。
- 前提条件：已配置 `callback_url`，且服务端提供 **HTTPS** 回调端点。
- Secret 轮换：标准轮换有 **7 天宽限期**（新旧 Secret 均可验签）；紧急轮换则旧 Secret **立即失效**。

### 5.7 错误处理（A）[S7]

| HTTP | 服务码 | 含义 | 建议处理 |
|---|---|---|---|
| 200 | 0 | 成功 | — |
| 401 | 1000–1004 | 鉴权失败（为空/无效/未生效/过期） | 检查 Header 与 Key 有效期 |
| 429 | 1100 | 账号状态异常 | 核对账号配置 |
| 429 | 1101 | 欠费（后付费） | 充值 |
| 429 | 1102 | 资源包耗尽/过期（预付费） | 购买资源包或开通后付费 |
| 403 | 1103 | 无权访问该 API/模型 | 核对账号权限（4.5 为 Beta，可能需开通） |
| 400 | 1200 | 请求参数无效 | 检查必填与类型 |
| 400 | 1201 | 具体参数错误（Key 错误/取值非法） | 按 `message` 修正 |
| 404 | 1202 | 请求方法无效 | 核对 HTTP 方法与路径 |
| 404 | 1203 | 资源不存在（如模型） | 核对模型/路径 |
| 400 | 1300 | 被平台策略拦截 | 检查策略 |
| 400 | 1301 | 触发内容安全策略 | 修改输入后重试 |
| 429 | 1302 | 请求过多，超出速率限制 | 降频/稍后重试 |
| 429 | 1303 | 并发或 QPS 超资源包上限 | 降并发，指数退避 |
| 429 | 1304 | 触发 IP 白名单策略 | 联系客服 |
| 500 | 5000 | 服务内部错误 | 稍后重试 |
| 503 | 5001 | 服务暂不可用（维护） | 稍后重试 |
| 504 | 5002 | 服务内部超时（积压） | 稍后重试 |

实现建议（D）：

1. **区分「可重试」与「不可重试」**：1000–1103、1200–1203、1300–1301 属参数/权限/内容问题，重试无意义；1302、1303、5000–5002 可退避重试。
2. **幂等**：用 `options.external_task_id`（账号内唯一）做幂等键，避免网络超时导致重复扣费。
3. **错误落地**：保存 `code`、`message`、`request_id` 三件套，`request_id` 是官方排查问题的凭证。

### 5.8 并发与任务时长（A）[S8][S15]

| 项目 | 规则 |
|---|---|
| 并发定义 | 账号可同时处理的生成任务数；仅限制「创建任务」接口，查询不占并发 |
| 计算维度 | 按「账号 × 模型版本 × 资源包类型（video/image）」独立计算，同一账号下所有 API Key 共享 |
| 占用逻辑 | 从进入 `submitted` 到结束（含失败）占 1 个并发（视频任务），结束后立即释放 |
| 额度取值 | 取同类资源包中**最高并发值**（如同时有 5 并发与 10 并发包 → 10） |
| 超限返回 | `{"code": 1303, "message": "parallel task resource pack limit"}` |
| QPS | 官方并发页称系统**不设 QPS 限制**（并发与 QPS 无关）；但错误码表另列 `1302`「请求过多，超出速率限制」，两处表述存在张力，以实测为准（**待核实**） |
| 建议策略 | 指数退避（初始延迟 ≥ 1 秒）+ 任务队列控速 |
| 典型耗时 | 视频生成通常 **1–5 分钟**（来自官方 Kling Skills 说明，属于跨模型经验值） |

### 5.9 数据保留（A）[S5][S15]

| 对象 | 保留期 | 说明 |
|---|---|---|
| 生成视频/图片文件 | **30 天** | 查询响应中明确「30 天后清理」，需自行转存 |
| 草稿转正窗口 | **14 天** | 自草稿任务成功起算，见 `expires_at` |
| 任务记录 | 待核实 | 文档未给出任务查询记录保留期 |

---

## 6. MCP / CLI 接入（A）[S13]

### 6.1 接入方式

| 项目 | 内容 |
|---|---|
| MCP 端点（国际站） | `https://kling.ai/mcp` |
| 授权方式 | 浏览器 **OAuth 登录** Kling 账号并授权（无需手填 API Key） |
| 插件 | 官方提供 Claude / ChatGPT / Grok Build / Antigravity / OpenClaw 的安装入口；插件与 MCP 连的是**同一服务、同一套工具** |
| CLI | `npm i -g @klingai/cli-global`，`kling login` 浏览器登录，token 存在本地 `.credentials` |
| Agent Skill | `npx skills add klingai-tech/skills`；也可 `node kling.mjs account --import-credentials --api_key "<API_KEY>"` 手动绑定 |

> 对 TRAE 的兼容性：TRAE 是否支持「远程 MCP + OAuth 回调」需要实测，**待核实**；若不支持 OAuth，则 MCP 路线暂时不可用，只能走 API Key。

### 6.2 工具清单（18 个）

| # | 工具 | 类别 | 说明 |
|---|---|---|---|
| 1 | `who_am_i` | 能力发现 | 返回当前身份、可用模型与各工具参数规格；**首次调用应先执行** |
| 2 | `text_to_video` | 生成 | 返回 `generation_id`，用 `query_tasks` 轮询 |
| 3 | `image_to_video` | 生成 | 同上 |
| 4 | `text_to_image` | 生成 | — |
| 5 | `image_to_image` | 生成 | — |
| 6 | `omni_ref_video` | 生成 | 图/元素/视频/音频多模态参考 |
| 7 | `motion_control` | 生成 | 用 Motion Library 的 `motionId` 或参考视频驱动 |
| 8 | `motion_library_list` | 资产 | 列出可用动作库 |
| 9–13 | `element_create` / `element_list` / `element_get` / `element_update` / `element_delete` | 资产 | 元素（角色）管理 |
| 14 | `query_tasks` | 查询 | 用 `generation_id` 查状态与结果 URL |
| 15 | `file_upload` | 上传 | 申请一次性上传票据，客户端上传字节 |
| 16 | `feedback` | 反馈 | 上报任务问题 |
| 17 | `query_membership_and_credits` | 计费 | 查订阅与积分 |
| 18 | `logout` | 账号 | 退出/切换账号 |

### 6.3 MCP 的限制（A）

| 项目 | 限制 |
|---|---|
| 速率 | **5 QPS** |
| 并发 | 非订阅用户**同时仅 1 个**视频生成任务；订阅用户不受任务数限制 |
| 结果 URL | **仅 24 小时**有效（比 API 的 30 天短很多） |
| 取消 | 提交后**不可取消** |
| 计费 | 与官方平台同积分规则；**不享受闲时免费** |
| 工作区 | 仅支持**个人工作区**的付费积分，团队工作区权益不可用 |
| 赠送积分 | 官方赠送积分**不能**用于 MCP/CLI |
| 模型覆盖 | 需以 `who_am_i` 返回为准；官方 Kling Skills 页面（2026-10-28）列出的视频模型**不含 4.5 Preview**，说明该页更新滞后，4.5 是否已在 MCP 全量开放 **待核实** |

---

## 7. 计费要点

| 项目 | 内容 | 证据 |
|---|---|---|
| 计费口径 | 按「输出时长（秒）」计费，`usage.output_duration` 为准 | A [S5] |
| 4.5 积分价（中文页） | 480p：0.4 积分/秒（限时 0.3）；1080p：1.5 积分/秒（限时 1.2）；草稿转正按 1080p 计 | A [S11] |
| 4.5 美元价 | 英文定价页未列出，**待核实** | A+待核实 [S10] |
| 默认时长风险 | 未传 `duration` 且提示词未写时长 → 按 **30 秒**计费 | A [S3] |
| 草稿计费 | 草稿与转正**分别计费**；只做草稿只收草稿费 | A [S5] |
| 失败计费 | 官方未明确失败退费规则，**待核实** | — |
| 扣费明细 | 查询响应 `billing[]` 可区分资源包（`unit`）与余额（`cash`），含 `list_price` 与 `list_price_original`（用于识别限时优惠） | A [S5] |
| 资源包 | Basic / Pro / General / Flagship 四档，档位决定可用模型与并发；售价需登录查看，**待核实** | A [S12] |

**成本示例（D，按官方积分价、不换算美元）**

| 任务 | 计算 | 积分 |
|---|---|---|
| 5 秒 1080p 直出 | 5 × 1.5 | 7.5（限时 6） |
| 45 秒 1080p 直出 | 45 × 1.5 | 67.5（限时 54） |
| 45 秒 480p 草稿 | 45 × 0.4 | 18（限时 13.5） |
| 草稿 + 转正 | 45 × 0.4 + 45 × 1.5 | 85.5（限时 67.5） |
| 漏传时长的 1080p 任务 | 30 × 1.5 | 45（限时 36） |

---

## 8. 已知限制（汇总）

### 8.1 能力限制（A）

1. 仅支持文本与图片输入，**不支持视频参考、Omni Reference、多关键帧、音色参考、元素管理**。
2. 仅 **SDR**，无 HDR、无 4K。
3. 草稿转正**只能输出 1080p**，且不能修改时长/画幅。
4. `precision` 提示词模式**仅对企业白名单**开放，普通账号设置会报错。
5. 尾帧必须与首帧同时提供，**不能只用尾帧**。

### 8.2 工程限制（A）

6. 结果 URL **30 天**清理；MCP 路径更短（**24 小时**）。
7. 草稿转正窗口 **14 天**。
8. 并发受资源包档位限制，超限返回 `1303`；无 QPS 限制但有并发上限。
9. 官方 API 文档**未提供取消接口**（MCP 亦明确不可取消）。
10. 官方称结果 URL 为 hotlink protection（防盗链）格式，外链直嵌可能失败，建议转存后再分发。

### 8.3 信息缺口（待核实）

11. 帧率、1080p 实际像素、输出封装/码率。
12. 官方 USD 单价、资源包售价与各档并发。
13. 失败任务是否计费/返还。
14. 图生视频的画幅确定规则（请求体无 `aspect_ratio`）。
15. 任务查询记录的保留时长。
16. 4.5 Preview 是否已全量进入 MCP 工具集。
17. TRAE 对远程 MCP + OAuth 的支持情况。

---

## 9. 文档未覆盖但规划书关心的项

| 规划书 3.3 核查项 | 本文结论 |
|---|---|
| API 是否公开可用 / 是否 Preview | 公开可申请，但为 **Beta/Preview**；官方称「select enterprise customers and developers」，实际开通门槛待核实 |
| 是否支持目标模型与模式 | 支持 4.5 Preview 的文生、图生、草稿转正 |
| 鉴权与账号要求 | API Key + Bearer；控制台账号与网页账号一致 |
| 文生/图生/首尾帧 | 均支持；不支持视频参考 |
| 分辨率/时长/比例范围 | 480p/1080p；3–45 秒；7 种比例（含 adaptive） |
| 草稿/高清升级 | 支持 480p 草稿 → 1080p 成片（14 天窗口） |
| 任务查询/失败重试/取消/下载 | 查询与重试可做；**取消不可用**；下载需自行转存 |
| URL 有效期与素材保留 | 30 天（MCP 24 小时） |
| 计费/退款/失败计费 | 按输出秒计费；失败计费规则待核实 |
| 商用许可/隐私 | 官方会员权益页标注「生成内容可商用」；API 侧另有《付费服务条款》《隐私政策》《SLA》，具体条款需逐条复核（**待核实**） |
| MCP 与 TRAE 兼容 | 端点与工具明确；TRAE 侧兼容性待实测 |

---

## 10. 开发前重核清单

- [ ] 重新拉取 S1 能力矩阵，确认 4.5 的输入类型、时长、分辨率、比例未变。
- [ ] 重新核对 S2 API Updates，确认是否已从 Beta 转正式、字段是否改名。
- [ ] 核对 S10/S11 定价，补齐美元单价；记录查询日期。
- [ ] 实测 `settings.duration` 缺省行为，确认默认 30 秒仍成立。
- [ ] 实测 `precision` 模式权限报错形态。
- [ ] 实测草稿 14 天窗口与 `expires_at` 字段是否稳定返回。
- [ ] 实测回调签名头名称与校验算法（官方文档未在正文给出具体头名）。
- [ ] 实测并发上限报错文案与退避策略。
- [ ] 若走 MCP：先调 `who_am_i`，确认 4.5 是否在可用模型列表内。

---

## 附录：术语与字段速查

| 概念 | 字段/取值 |
|---|---|
| 模型 | `kling-4.5-preview` |
| 文生视频端点 | `POST /text-to-video/kling-4.5-preview` |
| 图生视频端点 | `POST /image-to-video/kling-4.5-preview` |
| 草稿转正端点 | `POST /draft-to-video/kling-4.5-preview` |
| 查询端点 | `GET /tasks?task_ids=` / `?external_task_ids=` |
| 草稿 ID | 480p 任务的 `data[].outputs[].id` |
| 计费时长 | `data[].usage.output_duration` |
| 转正截止 | `data[].outputs[].expires_at` |
| 任务状态 | `submitted` / `processing` / `succeeded` / `failed` |
| 提示词模式 | `director`（默认）/ `precision`（白名单） |
