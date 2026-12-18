# 《纸扎巷 7 号》第 01 集 · 生成运行手册

- 项目：AI Video Studio · 纸扎巷 7 号 · EP01《我的室友只吃硬币》
- 模型：Kling 4.5 Preview（`kling-4.5-preview`）
- 版本：v1.1 ｜ 编制日期：2026-12-18（Asia/Shanghai）
- 规格：**16 镜 / 成片 38.0s / 生成 53s / 9:16 / 480p 草稿 → 1080p**
- 依据：`script.md` v1.0、`prompts.md` / `prompts.json` v1.0（Prompt Pack）、`docs/R01_R02/R02-kling-technical-guide.md`、`docs/parks/R10-park-studio-module-breakdown.md`
- 同目录配套：`prompts.md` / `prompts.json`（逐镜提示词与参数，**以此为准**）、`budget.md`、`qc-checklist.md`
- 适用阶段：阶段一（只做接口与流程准备，不产生实际生成费用）

---

## 0. 结论先行

**当前环境不能生成，一条镜头也发不出去。** 缺的不是工具链，是凭据、额度与素材。

| 检查项 | 结果 | 说明 |
|---|---|---|
| Kling API 凭据 `KLING_API_KEY` | **缺失** | 全环境变量扫描无任何 kling/视频平台密钥 |
| `KLING_ACCESS_KEY` / `KLING_SECRET_KEY` | **缺失，且不适用** | 实测该 API 已不支持 AK/SK，见 §1.2 |
| 账号额度 / 余额 / 并发档位 | **未知** | 无登录态，无法查控制台，无法确认积分余量 |
| LibTV 登录态（www.libtv.com） | **无** | 浏览器配置目录为空，无任何 Cookie 存储 |
| Kling MCP | **不可用** | 环境内仅注册 `computer-use` 一个 MCP |
| Kling CLI（`@klingai/cli-global`） | **未安装** | 未擅自安装，避免产生登录与授权副作用 |
| 网络可达性 | **正常** | `api-singapore.klingai.com` 200、`kling.ai` 200、`www.libtv.com` 200 |
| ffmpeg / ffprobe | **可用** | ffmpeg 7.1.5，含 `ass` / `subtitles` / `drawtext` / `loudnorm` / `xfade` |
| 中文字体 | **够用但不完全一致** | 有 Noto Serif CJK（Bold/Regular），**无 SemiBold**，规范要求 SemiBold |
| 素材（角色卡 / 首帧 / 场景图） | **全缺** | 只有提示词与派生方案，`04_keyframe/` 内 0 张实际图片 |
| 提示词包 | **已就绪** | `prompts.md` / `prompts.json` v1.0：16 镜 + 20 条图像提示词，参数见 §5 |
| 配音 / 拟音 / BGM | **全缺** | 环境无任何 TTS、音效库、音乐库 |
| 时长与积分单价 | **文档已知，账号未确认** | 38.0s 成片 / 53s 生成，见 §13 |

本次执行**未提交任何生成任务、未调用任何付费接口、未产生费用**。唯一的 API 请求是一次不带密钥的 `GET /tasks` 探测（返回 401，`request_id=cc7067b1-3a43-4fd1-899d-70a54f9c7bbb`），用于确认域名存活与鉴权口径。

---

## 1. 环境核查记录（2026-12-18 实测）

### 1.1 凭据与登录态

- 环境变量扫描范围：`kling` / `libtv` / `jimeng` / `runway` / `pika` / `vidu` / `minimax` / `hailuo` / `dashscope` / `ark` / `bailian`，**无命中**。
- `~/.credentials`、`~/.kling*`：不存在（Kling 官方 CLI 的 token 落盘位置为空）。
- 浏览器：`~/.config/google-chrome*` 与 `/data/tool/cdp-client-browser` 中**没有任何 Cookies 数据库**，说明桌面浏览器从未登录过 LibTV / Kling，也不存在可复用的会话。

> 结论：既没有托管 API 的 Key，也没有 LibTV 的人工操作登录态。两条路径都停在第一步。

### 1.2 鉴权口径（重要，会推翻旧文档写法）

`docs/R01_R02/R02` 第 5.1 节写的是「旧版 AccessKey + SecretKey → JWT；4.5 Preview 属于新版路径式接口，用 API Key」。本次实测把这个结论钉死了：

```http
GET https://api-singapore.klingai.com/tasks?task_ids=probe   （未带任何鉴权头）
HTTP/2 401
{"code":1002,"message":"Authentication error. The current API does not support AK/SK; please go to the console (https://kling.ai/dev/api-key) to create API key.","request_id":"cc7067b1-3a43-4fd1-899d-70a54f9c7bbb"}
```

**含义：即使将来拿到 `KLING_ACCESS_KEY` / `KLING_SECRET_KEY`，对本项目这一套 4.5 端点也无效。** 需要的只有一个东西：控制台 `kling.ai/dev/api-key` 生成的 API Key，以 `Authorization: Bearer <API_KEY>` 使用。

### 1.3 工具链

| 工具 | 状态 | 备注 |
|---|---|---|
| ffmpeg / ffprobe | 7.1.5（Debian） | `ass`、`loudnorm`、`drawtext`、`concat`、`xfade` 均可用 |
| Noto Serif CJK | 30 个中文字体条目 | `NotoSerifCJK-Bold.ttc` 可正常渲染简体，已实测 |
| python3 / node / jq / curl | 可用 | 3.13.5 / 22.x |
| TTS（edge-tts / espeak / piper / say） | **全缺** | 配音无法在本环境自动生成 |
| MCP | 仅 `mcp.config.ext.computer-use` | 无 Kling MCP，也无 OAuth 回调配置 |

### 1.4 合成链路已做空跑验证（不涉及视频生成）

用纯色板 + 正弦音轨，验证了「中文角标 + 中文 ASS 字幕 + AI 标识 + 1080×1920/30fps + 48kHz」整条后期链路：

- 角标 `纸扎巷7号` 落在右上内侧，颜色 `#1C1C1C` 30% 透明度，未压到主体；
- 字幕实测包围盒 **y=1519–1554，x=383–694**，落在规范要求的 1380–1560 内；
- AI 标识行实测 **y=1333–1355**，不与字幕重叠；
- `loudnorm` 两遍法空跑实测：目标 -14 → `output_i=-13.99`；目标 -16 → `output_i=-15.99`，同一链路，仅改 `I` 参数；
- 成片参数实测：`h264 / 1080x1920 / yuv420p / 30fps / aac 48kHz`。

测试产物仅存在于 `/tmp/pipetest/`，**不是本集结果，也不会作为占位视频交付**。

---

## 2. 放行条件（Gate）

按 R10 的审批模型执行，任一 Gate 未通过即不得提交任务：

| Gate | 通过条件 | 当前状态 |
|---|---|---|
| **A1 需求冻结**（= script G1） | §5 的 16 镜、38.0s、台词表经主创确认；`script.md` v1.0 冻结 | 提示词包已就绪，**待签字** |
| **A2 分镜定稿**（= script G2） | 16 张首帧（10 张 KF＋6 张派生）就位；P01–P16 版本锁定；S09 尾帧是否启用已决定 | **阻塞**（0 张首帧图） |
| **A3 预算审批** | 凭据存在 + 账号额度 ≥ 预算 + 单价版本确认 + 负责人签字 | **阻塞**（无凭据、无额度） |
| **A4 成片验收**（= script G4） | 逐镜检查 + 合规检查通过 | 未开始 |
| **A5 发布** | 账号持有人手动发布（Agent 只准备素材，不代发） | 未开始 |

> 与 `script.md` §7.1 的四道门映射：G1 规格→A1/A2，G2 静帧→A2，G3 草稿→A3 之后、A4 之前，G4 成片→A4。**G3 通过即内容锁定**：草稿转正不可改时长与比例。

**阶段一默认动作：不提交。** 只有 A1–A3 全部通过，且用户明确授权「本集预算 X 积分」，才允许一次最小任务测试。

---

## 3. 生成路径 A：托管 API（Kling 4.5 Preview）

### 3.1 常量

| 项 | 值 |
|---|---|
| Base URL | `https://api-singapore.klingai.com` |
| 鉴权 | `Authorization: Bearer ${KLING_API_KEY}`（Bearer 与 Key 之间必须有空格） |
| 文生视频 | `POST /text-to-video/kling-4.5-preview` |
| 图生视频 | `POST /image-to-video/kling-4.5-preview` |
| 草稿转正 | `POST /draft-to-video/kling-4.5-preview` |
| 查询 | `GET /tasks?task_ids=` 或 `?external_task_ids=`（两者不可同时用） |
| 模型 ID | `kling-4.5-preview` |
| 结果保留 | 30 天（MCP 路径仅 24 小时） |
| 草稿转正窗口 | 草稿成功后 14 天 |

### 3.2 本集采用「图生视频 + 首帧」的原因

- 角色一致性靠首帧图，不靠提示词抽卡；这是 §1.3「先出首帧图，确认后再图生视频」的落地方式。
- 4.5 **不支持** Omni Reference / 元素管理 / 多关键帧 / 视频参考，所以角色一致性没有第二条路。
- 图生视频请求体**没有 `aspect_ratio` 字段**，画幅由首帧决定 → **首帧必须是 1080×1920**，否则整集比例会歪。

### 3.3 提交（图生视频）

```bash
# 首帧：1080x1920 PNG，≤30MB，宽高比 0.5625（在 2:5–5:2 范围内）
IMG_B64=$(base64 -w0 04_keyframe/S01_first_v1.png)

jq -n \
  --arg prompt "$PROMPT_S01" \
  --arg img "$IMG_B64" \
  --argjson dur 4 \
  --arg ext "ep01-S01-t01-$(sha256sum 04_keyframe/S01_first_v1.png | cut -c1-8)" \
  '{
    contents: [
      {type: "prompt", text: $prompt},
      {type: "first_frame", url: ("data:image/png;base64," + $img)}
    ],
    settings: {duration: $dur, resolution: "480p"},
    options: {external_task_id: $ext, watermark_info: {enabled: false}}
  }' > /tmp/payload_s01.json

curl -sS -X POST 'https://api-singapore.klingai.com/image-to-video/kling-4.5-preview' \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer ${KLING_API_KEY}" \
  --data @/tmp/payload_s01.json | tee logs/ep01_S01_t01_submit.json
```

要点：

- `duration` **必须显式传**，且按 §5 逐镜取值（3 或 4）。官方默认 30 秒，漏传按 30 秒计费（3 秒镜 → 45 积分，是正常价的 10 倍）。
- 首尾帧同批的 5 条（S01/S06/S08/S10/S13）：`contents` 数组按「首帧 → 尾帧」顺序追加 `{type:"last_frame", url:...}`；**不允许只给尾帧**。
- S09 尾帧可选：默认不传；若传，直接复用 S10 首帧，不额外生成。
- `resolution` 显式传 `480p`（草稿）或 `1080p`（直出），不要依赖默认。
- `external_task_id` 作幂等键，格式 `ep01-S01-t01-<首帧hash前8位>`，账号内唯一，网络超时可据此查回，避免重复扣费。
- `watermark_info.enabled=false`；无水印权益以账号档位为准。
- Base64 直传时是否需要 `data:image/png;base64,` 前缀，官方文档未写死，**首次联调需验证**；若不接受，改为公网 URL（结果需自行转存，官方 URL 是防盗链格式）。

### 3.4 轮询

```bash
curl -sS "https://api-singapore.klingai.com/tasks?external_task_ids=${EXT_ID}" \
  -H "Authorization: Bearer ${KLING_API_KEY}"
```

| 关注字段 | 用途 |
|---|---|
| `data[].status` | `submitted` / `processing` / `succeeded` / `failed` |
| `data[].message` | 失败原因（含风控拦截） |
| `data[].outputs[].id` | 480p 时该 ID 即 `draft_id` |
| `data[].outputs[].url` | 结果地址，30 天清理，**必须立即转存** |
| `data[].outputs[].expires_at` | 草稿转正截止时间 |
| `data[].usage.output_duration` | **计费时长，成本核算只认这个** |
| `data[].billing[]` | 扣费明细（`cash` / `unit`、`amount`、`list_price`） |

轮询建议：提交后 30s 起查，间隔 15s，最多 20 分钟；单镜典型耗时 1–5 分钟。

### 3.5 草稿转正

```bash
curl -sS -X POST 'https://api-singapore.klingai.com/draft-to-video/kling-4.5-preview' \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer ${KLING_API_KEY}" \
  -d '{"draft_id":"<480p 任务的 outputs[].id>","settings":{"resolution":"1080p"}}'
```

- 只能传 `draft_id`，不接受提示词/图片；**时长与画幅不可改**。
- 草稿与转正**分别计费**（480p 一次 + 1080p 一次）。
- 前置校验：草稿属于当前账号、`status=succeeded`、输出为 480p、未过期。

### 3.6 回调（可选，暂不启用）

- `options.callback_url` 需 **HTTPS** 公网端点，本环境无公网入口 → 本期用轮询，不配回调。
- Webhook Secret 与 API Key 独立，轮换有 7 天宽限；无端点前不要创建。

---

## 4. 生成路径 B：LibTV 手动（可灵 4.5 画布）

适用：没有 API Key、或账号额度只存在于 LibTV 站内权益时。现有资料未记录 LibTV 开放 API/CLI，**按纯手动路径处理**。

### 4.1 前置

1. 浏览器打开 `https://www.libtv.com`（当前可达，HTTP 200），**人工登录**（本环境无登录态，Agent 不代填账号密码）。
2. 确认会员档位是否含「无水印导出」与可灵 4.5 额度；截图存档到 `projects/ep01/logs/libtv_entitlement_2026xxxx.png`。

### 4.2 单镜操作序列

1. 新建/进入项目，画幅设 **9:16，1080×1920**。
2. 模型选 **可灵 4.5**，分辨率先 **480p 草稿**。
3. 上传该镜首帧图（1080×1920），选「图生视频」。
4. 粘贴 §6 提示词（风格锚点 + 分镜描述 + 负面词），**不要精简锚点**。
5. **手动把时长改成该镜目标秒数**（3 或 4，逐镜见 §5），不要留默认值——这是最容易多花钱的一步。
6. 生成 → 预览 → 判定（构图/角色/动作/是否有文字乱码）。
7. 下载无水印 MP4，按 §8 命名，落到 `clips/S01/`。
8. 登记 `manifest.jsonl`（字段见 §8.2），包含站内任务号、耗时、扣减积分。
9. 通过的镜头再走 1080p 高清（站内「高清/转正」），失败镜头回第 4 步改提示词，**不连续抽卡**。

### 4.3 手动路径的额外纪律

- 单镜返工 **≤3 次**，第 4 次必须先改提示词或改首帧图，不允许原样重抽（规范 §1.3）。
- 每次导出后立刻 `ffprobe` 记录真实分辨率/帧率/时长，站内显示的规格不可信。
- 下载文件名不允许保留 `(1)`、`副本` 之类的后缀。

---

## 5. 每镜参数表（EP01，16 镜）

统一参数：模型 `kling-4.5-preview`｜模式 **frames2video（图生视频）**｜草稿 480p → 成片 1080p｜比例 **9:16**（由首帧决定）｜帧率 30｜无水印。
逐镜参数以 `prompts.json` v1.0 为准；下表 `生成` 是 API 计费秒数，`成片` 是剪辑后秒数。

| 镜 | 标题 | 成片 | 生成 | 模式 | 分辨率 | 首帧 | 尾帧 | 字幕（后期贴） | 提示词ID |
|---|---|---|---|---|---|---|---|---|---|
| S01 | 咬碎硬币（钩子） | 3.0s | 4s | 首帧＋尾帧 | 480p→1080p | `S01_first_v1.png` | `S01_last_v1.png` | 我的室友，只吃硬币 | P01 |
| S02 | 数硬币，少三百二 | 2.5s | 3s | 仅首帧 | 480p→1080p | `S02_first_v1.png` | — | 少了三百二 | P02 |
| S03 | 嘴角金属屑与尾巴打结 | 2.5s | 3s | 仅首帧 | 480p→1080p | `S03_first_v1.png` | — | 无（2.5s 静场） | P03 |
| S04 | 罐底的账 | 2.0s | 3s | 仅首帧 | 480p→1080p | 派生（KF02＋IMG09） | — | 房租，明天 | P04 |
| S05 | 举扫把，「站住」 | 2.5s | 3s | 仅首帧 | 480p→1080p | 派生（KF03） | — | 站住 | P05 |
| S06 | 走廊追逃，墨点变小人 | 2.0s | 4s | 首帧＋尾帧 | 480p→1080p | `S06_first_v1.png` | `S06_last_v1.png` | 无 | P06 |
| S07 | 先推罐，再躲箱 | 2.5s | 3s | 仅首帧 | 480p→1080p | `S07_first_v1.png` | — | 无 | P07 |
| S08 | 红纸与一只眼 | 2.0s | 3s | 首帧＋尾帧 | 480p→1080p | `S08_first_v1.png` | `S08_last_v1.png`（同时作 S09 首帧） | 无（此镜不放字） | P08 |
| S09 | 掀盖，被看见 | 2.0s | 3s | **首帧必备；尾帧可选** | 480p→1080p | `S09_first_v1.png`（可接 S08 尾帧） | 可选：直接取 S10 首帧 | 无（留沉默） | P09 |
| S10 | 用尾巴把自己画成房租 | 3.0s | 4s | 首帧＋尾帧 | 480p→1080p | `S10_first_v1.png` | `S10_last_v1.png` | 我想把自己画成房租 | P10 |
| S11 | 放下扫把 | 2.0s | 3s | 仅首帧 | 480p→1080p | 派生（KF08） | — | 无（可留「……」） | P11 |
| S12 | 收下「房租」 | 2.5s | 3s | 仅首帧 | 480p→1080p | 派生（KF08＋IMG05） | — | 画得挺像 | P12 |
| S13 | 撕袖口，喂它 | 3.0s | 4s | 首帧＋尾帧 | 480p→1080p | `S13_first_v1.png` | `S13_last_v1.png` | 吃这个，纸不要钱 | P13 |
| S14 | 嚼纸，吐一个墨泡 | 2.5s | 3s | 仅首帧 | 480p→1080p | 派生（KF09 尾帧） | — | 无 | P14 |
| S15 | 门槛上分食 | 2.0s | 4s | 仅首帧（尾帧可选） | 480p→1080p | `S15_first_v1.png` | 可选（同光位） | 无（2s 静场） | P15 |
| S16 | 门牌与下集钩子 | 2.0s | 3s | 仅首帧；text2video 备选 | 480p→1080p | 派生（IMG08 裁切） | 可选（红纸角翘起） | 第01话／下集：三条腿的猫 | P16 |

- **合计：成片 38.0s / 16 镜；生成 53s（5 条 4s ＋ 11 条 3s）。** 与 `script.md` v1.0、`prompts.json` v1.0 的 `spec` 一致。
- 生成秒 ≠ 成片秒：成片裁到 2–3s，但生成最短 3s，**不要为余量生成 5s**（裁切不省钱）。
- 尾帧规则：尾帧必须与首帧同批提供。**同批首尾帧 5 条**：S01、S06、S08、S10、S13；**可省略 3 条**：S09、S15、S16。S08 尾帧＝S09 首帧；S09 尾帧可直接取 S10 首帧，不额外生成。
- **S09 特别说明**：按「首帧必备、尾帧可选」处理。首帧用 `S09_first_v1.png`，若 S08 已出片，可直接用 `ffmpeg -sseof -0.1` 提取 S08 末帧代替；尾帧不启用也能剪，启用时直接复用 S10 首帧，**不新增图片生成成本**。
- 所有 `duration` 为 3 或 4 的整数秒，在 3–45 范围内，符合 4.5 限制；漏传按 30s 计费。
- **画幅只由首帧决定**：首帧必须 1080×1920；S16 若改走 text2video，必须显式 `settings.aspect_ratio=9:16`。
- 首帧文件统一放在 `04_keyframe/`；派生首帧见 `prompts.md` §3.2 派生表（S04/S05/S11/S12/S14/S16 共 6 条）。
- S16 片尾字幕超过 12 字，按两行贴：`第01话` / `下集：三条腿的猫`，仍受 §10 单行 ≤12 字、≤2 行约束。

---

## 6. 提示词：以提示词包为唯一来源

### 6.1 正文不复制

16 条正文、20 条图像提示词（IMG01–IMG10、KF01–KF10）全部在 `prompts.md` / `prompts.json` v1.0，**本手册不再复制**，避免两处漂移。执行时整段粘贴，不精简。

提示词 ID 约定：`P01–P16` 对应 `S01–S16`，引用时写 `P09@v1.0`。

### 6.2 全局常量（原样粘，来自 prompts.json v1.0）

**风格锚**（每条正文第一段）：

```text
1980年代中国美术片风格，单线白描，墨线勾边，宣纸底色#F1E8D8，平涂无渐变、无高光、无3D渲染，大量留白，造型简洁圆润，线条有轻微手绘抖动。
```

**角色锁**（只写本镜出场角色）：

```text
墨团：直径30cm的纯黑墨团，横向略扁，头顶偏右一只断角（断口45°斜切，断口内有年轮线），两点墨眼大小不一、无眼白无高光，不说话时没有嘴，尾巴是毛笔尖，无四肢无手指，外轮廓4–6px墨线，平涂。全程同一只，不变形、不换造型、不出现绒毛尖刺。
```

```text
阿纸：1.5米高的纸人少女，宣纸裱糊、表面可见纤维，肩肘腕膝有折痕，头发是11条剪出来的纸条，两条线眼一条嘴线、无鼻，双手各4指，米白纸衣加赭石围裙，腰间挂小浆糊罐。全程同一人，不做真人皮肤、不做立体五官。
```

**通用负面词**（每镜必贴）：

```text
3D渲染，写实照片，厚涂，渐变阴影，高光，塑料质感，复杂背景，日式大眼，迪士尼风格，宫崎骏风格，煤球精灵风格，绒毛尖刺，多余手指，六指，真人，文字，汉字，字幕，水印，logo，分屏，快速运镜，镜头旋转，甩镜，画面闪烁，角色变形，换人，多角色，冥币，灵堂，香烛
```

**声音行**（每镜必贴）：

```text
无配乐、无人声、无对白，只保留极轻的环境底噪（No music, no voice, no dialogue, ambient sound only）。
```

**禁止行**：

```text
画面内不出现任何文字、数字、字幕与水印；不出现第二个人类或第二只妖怪；镜头不旋转、不甩、不加手持抖动。
```

### 6.3 组装与铁律

- 公式：`风格锚 + 角色锁（仅出场角色）+ 秒级动作时间轴 + 镜头 + 声音行 + 禁止行`，负面词放最后一行；LibTV 只有单输入框时，负面词紧接正文空一行贴入。
- **视频提示词里不写 9:16 / 1080p / 时长**：比例由首帧决定，分辨率与时长是独立参数。
- **不写「参考图」「与图1一致」「元素」**：4.5 Preview 无参考图能力，一致性靠首帧图＋外观清单＋尾帧串联。
- 单镜一个动作，最多 3 个时间窗；不写「环绕、快速推拉、手持晃动」。

### 6.4 画面内文字全部后期贴

| 位置 | 处理 | 原因 |
|---|---|---|
| S04 罐底计数痕迹 | 提示词只留空白红纸＋铅笔短线，数字后期贴 | 中文/数字 AI 直出易乱码 |
| S08 「房租」红纸 | 红纸留白，文字后期贴 | 同上 |
| S16 门牌「纸扎巷7号」与集数 | 门牌木纹留白，文字后期贴 | 同上 |
| 全部台词字幕 | ASS 叠加，见 §9.3 | 与声音对不齐由字幕兜底 |

---

## 7. 失败处理与重试

### 7.1 错误码分级

| 类别 | 错误码 | 动作 |
|---|---|---|
| 鉴权 | 1000–1004 | 停止，报运维补 Key；**不重试** |
| 账号/额度 | 1100、1101、1102 | 停止，报欠费/资源包耗尽；**不重试** |
| 权限/模型 | 1103 | 停止，确认 4.5 Beta 是否开通；**不重试** |
| 参数 | 1200、1201、1202、1203 | 修正参数后重提；**不盲目重试** |
| 内容策略 | 1300、1301 | **禁止自动重试**；记录被拒原文，改提示词/首帧后走 A2 复审 |
| 限流 | 1302、1303 | 指数退避：5s → 15s → 45s，最多 3 次；仍失败转人工 |
| 服务端 | 5000、5001、5002 | 同上退避，最多 3 次 |
| 产物 | 下载失败 / 校验失败 | 只重试下载，**不重提任务**（重提=再扣一次钱） |

### 7.2 硬规则

1. **任何生成任务都不自动重提。** 失败即停在 `generation_failed`，由人决定是否花第二次钱。
2. 单镜累计 **≤3 take**；第 4 次必须先改提示词或首帧，且需重新走 A2。
3. 幂等键 `external_task_id` 固定为 `ep01-<shot>-t<take>-<首帧hash8>`，避免超时导致重复扣费。
4. 失败必须记录 `code` + `message` + `request_id` 三件套，`request_id` 是官方排查凭证。
5. 内容被拒时**不换账号、不换 IP、不拆分规避**，只改内容。
6. **G3 草稿一旦通过，时长与比例即锁定**（草稿转正是按 1080p 再收一次费，且不可改时长/画幅）；此时发现问题只能改提示词并重新走草稿，不能「转正后再修」。
7. 尾帧未通过的镜头（S01/S06/S08/S10/S13）不得只重生成尾帧：4.5 必须首尾帧同批提交，重跑即整镜重跑，成本按整镜计。
8. 批量顺序按 `script.md` §7.1：先做 S01/S10/S13 三条「决定成败」的镜，立不住就整集重设计，不铺量。

### 7.3 状态机（与 R10 对齐）

```
draft → brief_locked → shots_locked → cost_approved → generating → qc → accepted → archived
                                     ↘ generation_failed → (人审后) generating
qc 驳回 → shots_locked（改提示词）
```

---

## 8. 产物命名与归档

### 8.1 目录

```
projects/ep01/
├── generation-runbook.md
├── script.md / prompts.md / prompts.json    # 分镜与提示词（只读基准）
├── ep01_manifest.csv                        # 生成台账（见 §8.4）
├── assets/
│   ├── characters/         # 墨团 / 阿纸：IMG01–IMG05（三视图 + 表情 + 手部）
│   ├── scenes/             # IMG06–IMG10：堂屋、走廊、门槛门牌、纸箱内、巷子
│   └── overlays/           # 门牌、红纸、角标等后期贴图
├── 04_keyframe/            # S<NN>_first_v1.png / S<NN>_last_v1.png（1080×1920）
├── clips/S01/ … S16/       # 每镜一个子目录
├── audio/{vo,sfx,music}/
├── subs/ep01.ass
├── output/
├── logs/
└── manifest.jsonl          # 完整字段版，每 take 一行
```

### 8.2 命名

| 类型 | 规则 | 示例 |
|---|---|---|
| 首帧图 | `S<NN>_first_v1.png` | `04_keyframe/S09_first_v1.png` |
| 尾帧图 | `S<NN>_last_v1.png` | `04_keyframe/S13_last_v1.png` |
| 草稿视频 | `ep01_S<NN>_t<NN>_k45p_480p_9x16_<dur>s_<taskid>.mp4` | `ep01_S01_t01_k45p_480p_9x16_4s_9599369.mp4` |
| 成片镜头 | `ep01_S<NN>_t<NN>_k45p_1080p_9x16_<dur>s_<taskid>.mp4` | `ep01_S01_t02_k45p_1080p_9x16_4s_9599370.mp4` |
| 混音 | `ep01_mix_v<NN>.wav` | `ep01_mix_v01.wav` |
| 母版 | `纸扎巷7号_01_我的室友只吃硬币_1080x1920_v<NN>.mp4` | — |

禁止：空格、中文括号、`(1)`、`副本`、`final_final`。

### 8.3 manifest.jsonl 字段（每 take 一行，完整版）

`project_id` `shot_id` `take` `prompt_id` `prompt_pack_version` `model` `mode` `duration_s` `resolution` `aspect` `first_frame_sha256` `last_frame_sha256` `external_task_id` `task_id` `status` `submitted_at` `finished_at` `usage_output_duration` `credits` `billing[]` `error_code` `request_id` `asset_path` `asset_sha256` `reviewer` `verdict` `note`

### 8.4 ep01_manifest.csv（提交前台账，人读版）

- 文件：`projects/ep01/ep01_manifest.csv`，UTF-8，逗号分隔，首行表头。
- 列（固定 9 列）：`镜号,文件名,模式,生成时长,分辨率,首帧,尾帧,提示词ID,状态`
- `文件名` 是**计划名**（未提交时无 `taskid`），提交后由脚本把 `taskid` 回填。
- `状态` 取值：`待生成` / `草稿中` / `草稿通过` / `已转正` / `失败` / `作废`。
- 提交前必须 16 行齐全；每镜的每次 take 在 jsonl 里记，CSV 只保留当前采用的那条。

---

## 9. 合成流程（ffmpeg，15 步 → 5 条命令）

### 9.1 单镜归一化（1080×1920 / 30fps / yuv420p / 去音轨）

```bash
ffmpeg -y -i clips/S01/raw.mp4 \
  -vf "scale=1080:1920:force_original_aspect_ratio=decrease,\
pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0xF1E8D8,setsar=1,fps=30,format=yuv420p" \
  -c:v libx264 -crf 16 -preset slow -an \
  clips/S01/norm.mp4
```

- 1080p 实际像素官方未公布，**必须 ffprobe 校验后再决定是否需要 scale/pad**；不要假设一定是 1080×1920。
- 补边色用宣纸底色 `#F1E8D8`，禁止黑边（规范硬规则：禁止 16:9 加黑边）。

### 9.2 硬切拼接

```bash
: > /tmp/concat.txt
for f in clips/S*/norm.mp4; do echo "file '$PWD/$f'" >> /tmp/concat.txt; done
ffmpeg -y -f concat -safe 0 -i /tmp/concat.txt -c copy output/ep01_cut.mp4
```

- 只做硬切；同场景可用 0.3s 墨点晕开（需另做过渡素材，默认不做）。
- 不用叠化、翻页、闪光。

### 9.3 角标 + 字幕 + AI 标识

```bash
ffmpeg -y -i output/ep01_cut.mp4 \
  -vf "drawtext=font='Noto Serif CJK SC\:bold':text='纸扎巷7号':\
fontcolor=0x1C1C1C@0.30:fontsize=30:x=w-90-tw:y=140,\
ass=subs/ep01.ass" \
  -c:v libx264 -crf 16 -preset slow -pix_fmt yuv420p -an \
  output/ep01_gfx.mp4
```

ASS 头部固定值（已实测可渲染，包围盒落在安全区内）：

```
PlayResX: 1080
PlayResY: 1920
Style: Default,Noto Serif CJK SC,50,&H00D8E8F1,&H00D8E8F1,&H001C1C1C,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,2,90,90,360,1
Style: Label,Noto Serif CJK SC,34,&H00D8E8F1,&H00D8E8F1,&H001C1C1C,&H00000000,0,0,0,0,100,100,0,0,1,1,0,2,90,90,560,1
```

- 颜色是 ASS 的 `&HBBGGRR`：纸白 `#F1E8D8` → `&H00D8E8F1`；墨黑 → `&H001C1C1C`；朱砂 `#B23A2E` → `&H002E3AB2`。
- `MarginV=360` → 字幕底边 1560，实测文本落 1519–1554。
- `Label` 行用于片尾「本片由 AI 生成」，实测 y 1333–1355。

### 9.4 混音 + 响度归一（两遍 loudnorm）

```bash
TARGET_I=-16      # 见 §11 口径说明；若确认改回规范值，只改这一处
TARGET_TP=-1.0

# 第一遍：测量
ffmpeg -hide_banner -i audio/ep01_mix_v01.wav \
  -af "loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=11:print_format=json" -f null - 2>&1 | tail -20

# 第二遍：把第一遍的 measured_* 实测值代入（下列数值来自空跑测试音轨，仅示范格式，必须替换）
ffmpeg -y -i audio/ep01_mix_v01.wav -af \
"loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=11:measured_I=-21.8:measured_TP=-16.1:\
measured_LRA=0.1:measured_thresh=-31.8:offset=-0.01:linear=true" \
  -ar 48000 -ac 2 audio/ep01_mix_norm.wav
```

### 9.5 合流 + 元数据

```bash
ffmpeg -y -i output/ep01_gfx.mp4 -i audio/ep01_mix_norm.wav \
  -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ar 48000 \
  -metadata title="纸扎巷7号 01｜我的室友只吃硬币" \
  -metadata comment="AI-generated; model=kling-4.5-preview; 9:16 1080x1920" \
  -movflags +faststart \
  "output/纸扎巷7号_01_我的室友只吃硬币_1080x1920_v01.mp4"
```

- 不删除、不篡改生成元数据；只增写 `comment`。
- 不使用任何「去 AI 标识」工具。

### 9.6 终检

```bash
ffprobe -v error -show_entries \
format=duration,size:stream=codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,channels \
-of default=nw=1 "output/纸扎巷7号_01_我的室友只吃硬币_1080x1920_v01.mp4"
```

必须满足：1080×1920、30fps、h264/yuv420p、aac 48kHz 双声道、时长 **38.0s（允许 ±0.3s）**、整体 **-16 LUFS ±1**、真峰值 ≤ **-1.0 dBTP**（与 `qc-checklist.md` §0/§7 的验收阈值一致；`script.md` §7.3 给的是 ±0.3s）。

---

## 10. 9:16 安全区与字幕

1080×1920 像素坐标（硬规则来自创作规范 §1.5 / §1.8）：

| 区域 | 范围 | 用途 |
|---|---|---|
| 顶部安全区 | y 0–120 | 不放任何内容（状态栏/标题） |
| 角标 | 右上内侧，x 收于 990，y 140–200 | 「纸扎巷7号」30% 透明，全片常驻 |
| 主体 | 眼睛落在 y≈640（上 1/3 线） | 人物占画面 ≥1/3 |
| 字幕区 | y **1380–1560**，x 90–990 | 单行 ≤12 字，≤2 行 |
| 抖音 UI 区 | y >1600 | **不放字** |
| 右侧互动列（经验值，发布前真机复核） | x ≥940，y 1000–1700 | 不放关键信息 |

字幕样式：Noto Serif CJK（规范要求思源宋体 SemiBold，**本环境只有 Bold/Regular**，暂用 Bold，上线前需装 SemiBold 或由设计侧提供字体）；字号 50px、行距 1.4、纸白 `#F1E8D8`、2px 墨黑描边、无阴影无发光；关键词朱砂每集 ≤2 处；不用句号。

**画面内文字一律后期贴**：钩子字幕、门牌、纸条、任何屏幕内容。

---

## 11. 音频与响度

| 层 | 目标电平 | 来源 |
|---|---|---|
| 人声 | -6 dB | 外部配音（当前无 TTS，需人工录制或设计侧提供） |
| 环境 | -30 dB | 素材库 |
| 拟音 | -12 dB | 素材库（本集至少 6 个：咬碎、硬币、纸摩擦、布鞋、墨点、撕纸） |
| 配乐 | -18 dB | 木琴/拨弦/口哨，65–80 BPM |
| 整体 | **-16 LUFS ±1** | 两遍 loudnorm，True Peak ≤ -1.0 dBTP |

Kling 原生音频可用于节奏参考，但**不进终混**（规范给了分层电平，原生音轨不可控）。

> **口径冲突（Q-01，未关闭）**：本次任务书与本目录 `qc-checklist.md` 要求 **-16 LUFS ±1**；《创作规范》v1.0 §1.6／§6 与 `script.md` §7.3 仍写 **-14 LUFS**。本手册**按委派要求以 -16 为准**，与验收口径保持一致；交付时需在报告首页标注"与创作规范 −14 LUFS 不一致"，并由主创回写统一。两套标准不得混用，`loudnorm=I` 只允许一个取值。

---

## 12. AI 标识与合规

| # | 要求 | 落地 |
|---|---|---|
| 1 | 平台声明 | 发布页「添加自主声明」勾选「内容由 AI 生成」 |
| 2 | 片内标识 | S16 片尾 2.0s 内一行小字「本片由 AI 生成」（34px，纸白，60% 透明，y≈1340） |
| 3 | 元数据 | 保留生成元数据，不二次转码抹除；只增写 `comment` |
| 4 | 禁用 | 不用任何去标识工具/教程 |
| 5 | 平台补标 | 不隐藏、不申诉 |
| 6 | 水印 | 四角检查无 LibTV/模型水印；无水印权益档导出 |
| 7 | 片尾时长方案 | 由 S16 的 2.0s 承担片尾（门牌＋下集钩子＋AI 小字），**总长 38.0s**；不追加独立尾卡 |

- 片尾结构：门牌特写 + 一句下集预告 + 「关注追更」，不做 logo 动画、二维码、版权长页。
- 不做传统片头，0–1s 直接上钩子。

---

## 13. 成本预算（文档价，账号内未确认）

单价依据 R02 §7（中文定价页 2026-12-17）：480p **0.4 积分/秒**（限时 0.3）；1080p **1.5 积分/秒**（限时 1.2）；草稿转正按 1080p 计；两步分别计费。
计费秒数以 §5 的**生成时长 53s** 为准（不是成片 38.0s）。

| 镜 | 生成 | 480p 草稿 | 1080p 直出 | 草稿+转正 |
|---|---|---|---|---|
| S01 | 4s | 1.6 | 6.0 | 7.6 |
| S02 | 3s | 1.2 | 4.5 | 5.7 |
| S03 | 3s | 1.2 | 4.5 | 5.7 |
| S04 | 3s | 1.2 | 4.5 | 5.7 |
| S05 | 3s | 1.2 | 4.5 | 5.7 |
| S06 | 4s | 1.6 | 6.0 | 7.6 |
| S07 | 3s | 1.2 | 4.5 | 5.7 |
| S08 | 3s | 1.2 | 4.5 | 5.7 |
| S09 | 3s | 1.2 | 4.5 | 5.7 |
| S10 | 4s | 1.6 | 6.0 | 7.6 |
| S11 | 3s | 1.2 | 4.5 | 5.7 |
| S12 | 3s | 1.2 | 4.5 | 5.7 |
| S13 | 4s | 1.6 | 6.0 | 7.6 |
| S14 | 3s | 1.2 | 4.5 | 5.7 |
| S15 | 4s | 1.6 | 6.0 | 7.6 |
| S16 | 3s | 1.2 | 4.5 | 5.7 |
| **合计（标准价）** | **53s** | **21.2** | **79.5** | **100.7** |
| 限时价（0.3 / 1.2） | — | 15.9 | 63.6 | 79.5 |

**策略选择（按首镜通过率 p 估算，3s/4s 同一阈值）**

- 直出 1080p 期望成本：`4.5/p`（3s）或 `6.0/p`（4s）。
- 草稿 + 一次转正：`1.2/p + 4.5` 或 `1.6/p + 6.0`。
- 两者相等时 **p ≈ 0.73**。首镜通过率低于 73% 时草稿先行更省；高于 73% 时直出更省。
- 草稿本身不是省钱模式（1 条通过比直出贵约 25%），只有在草稿阶段就淘汰候选时才省。

**预算建议（以 `script.md` §7.2 为准）**

| 方案 | 积分 | 说明 |
|---|---|---|
| 精确下限·全直出 | 79.5（限时 63.6） | 16 镜 1080p 直出、零返工 |
| 精确下限·草稿+转正 | 100.7（限时 79.5） | 全镜草稿、全镜转正、零返工 |
| **`script.md` 预算上限** | **98.4** | 16 条基本量 + 35 条候选共 116s 生成量（限时价） |
| 标准价同口径 | 125.9 | 480p 0.4 + 1080p 1.5，用于非限时价核算 |
| 单集硬上限 | 98.4（限时）/ 125.9（标准） | 超阈值停线，重新走 A3，不得自动继续 |

**口径说明**

1. **生成秒 ≠ 成片秒**：本版 16 镜按 3–4s 生成、成片裁到 2–3s，生成 53s、成片 38.0s。裁切不额外计费，但也不退费，所以**不要为余量生成 5s**。
2. **积分 ≠ 美元**：本文只用官方积分；Runware 等第三方美元价是另一套账本，不得互相换算。
3. **`budget.md` 已过期**：该文件仍是 10 镜 / 36s 版本（成片 36s、计费 50s、基线 110 积分），与 `script.md` v1.0 不一致。**A3 报批前必须由成本控制 Agent 按 16 镜 / 53s 重算**，本手册暂以 `script.md` §7.2 的 79.5 / 98.4 / 125.9 为准。
4. 图片生成（5 张角色卡 + 5 张场景 + 10 张 KF，共 20 条提示词）价格官方未给，**不计入上述积分**，单独待核。

**必须承认的缺口**：积分 → 人民币的换算单价、账号余额、资源包档位与并发均「待核实」，且当前无登录态。「单集成本 <80 元」**目前无法校验**。

**漏传时长的代价**：任何一镜漏传 `duration`，默认 30 秒。3s 镜从 4.5 积分变 45 积分（10 倍），4s 镜从 6.0 变 45（7.5 倍）。这是本手册唯一要求写进代码的强制校验。

---

## 14. 缺失清单（明确报告，不含推测）

### 14.1 阻塞项（不补齐就无法开工）

1. **Kling API Key**：`KLING_API_KEY` 不存在；`KLING_ACCESS_KEY`/`KLING_SECRET_KEY` 即使有也无效（实测 1002）。
2. **账号额度与余额**：无登录态，无法确认积分余量、资源包档位、并发数。
3. **积分单价与人民币换算**：官方英文页未列 4.5 美元价，积分→元未知，80 元/集上限无法校验。
4. **LibTV 登录态**：浏览器无 Cookie，未登录，无法走人工路径。
5. **角色卡**：IMG01–IMG05（墨团三视图/表情与尾巴、阿纸三视图/表情表/手部），**0 张**。
6. **场景定场图**：IMG06–IMG10（堂屋、走廊、门槛与门牌、纸箱内、门外青石板巷），**0 张**。
7. **首帧图 16 张**：10 张 KF（S01/S02/S03/S06/S07/S08/S09/S10/S13/S15）＋ 6 张派生（S04/S05/S11/S12/S14/S16），**0 张**。
8. **尾帧图**：5 张同批（S01/S06/S08/S10/S13）＋ 3 张可选（S09/S15/S16），**0 张**。
9. **配音**：环境无 TTS，无配音文件；墨团、阿纸两条声线均缺。
10. **拟音与 BGM**：本集至少 6 个拟音 + 1 条 65–80 BPM 配乐，**0 个**。
11. **后期贴图**：门牌「纸扎巷7号」、红纸「房租」、S04 计数、S16 集数，**0 张**。

### 14.2 非阻塞但需补齐

12. **字体**：缺思源宋体 SemiBold，当前用 Noto Serif CJK Bold 替代。
13. **ffmpeg 报告的实际像素/帧率/码率**：Kling 1080p 输出规格官方未公布，首次下载后必须 ffprobe 记录。
14. **Base64 传图格式**：是否需要 `data:image/png;base64,` 前缀，官方未写死，首次联调验证。
15. **失败是否计费**：官方未明确，首次失败后以 `billing[]` 实测为准。
16. **MCP/CLI 是否支持 4.5**：官方 Skills 页面未列 4.5，`who_am_i` 未实测；本环境也未安装。
17. **-14 vs -16 LUFS 口径**：本手册与 `qc-checklist.md` 按 -16 执行，创作规范与 `script.md` 仍写 -14，待主创统一后回写。
18. **`budget.md` 需重算**：该文件仍按 10 镜 / 36s 编制，与本版 16 镜 / 53s 不一致。

### 14.3 本环境明确没有的东西

- 没有 Kling MCP、没有 `kling` CLI、没有 `libtv` CLI。
- 没有视频生成相关的 Python/npm 包。
- 没有账号密码、没有 Cookie、没有可复用的登录会话。
- **没有、也不会用占位视频或他人成片冒充本集结果。**

---

## 15. 执行前检查清单（Go / No-Go）

提交第一个任务前逐项打勾，任何一项为否即 No-Go：

- [ ] A1 已过：16 镜、台词、成片 38.0s / 生成 53s 签字确认
- [ ] A2 已过：16 张首帧（10 KF＋6 派生）1080×1920 就位，P01–P16 版本锁定
- [ ] A2 已过：S09 尾帧「启用/不启用」已决定（默认不启用）
- [ ] A3 已过：`KLING_API_KEY` 已注入服务端环境（不进仓库、不进前端）
- [ ] A3 已过：账号额度 ≥ 本轮预算，价目表版本已记录
- [ ] A3 已过：本集积分上限已书面授权（`script.md` §7.2：98.4 限时 / 125.9 标准）
- [ ] 每镜 `duration`（3 或 4）、`resolution`、`aspect` 显式传值，无默认值
- [ ] `external_task_id` 幂等键规则已实现
- [ ] 轮询与转存已就绪（结果 30 天内必须落盘）
- [ ] `ep01_manifest.csv` 16 行齐全、`manifest.jsonl` 字段齐全
- [ ] 字幕/角标/AI 标识/loudnorm 已用 `/tmp/pipetest` 同款命令验证
- [ ] 明确不做：自动重试、自动高清、批量抽卡、去水印、去 AI 标识

---

## 16. 一句话交接

**手册已就绪（v1.1：16 镜 / 38.0s 成片 / 53s 生成），环境未就绪**：托管的 Key、额度、素材、配音四项全缺，LibTV 也未登录，`ep01_manifest.csv` 16 行全部停在「待生成」。补齐 A1–A3 后，按 §3（有 Key）或 §4（只有 LibTV 权益）二选一执行；首镜建议选 S01（4s，首尾帧），先做一次 480p 并记录 `usage.output_duration` 与 `billing[]`，确认费用口径后再铺其余 15 镜。
