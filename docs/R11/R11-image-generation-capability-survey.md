# R11 · 生图能力盘点与推荐栈

- 盘点时间：2026-12-22 11:31–11:58 (CST)（第一轮 11:31–11:45；第二轮续测 11:52–11:58）
- 执行人：调研员（kling4.5 团队）
- 目标：为《纸扎巷 7 号》第 01 话的角色三视图（G1/G2）、场景定场图（G3）、道具图（G4）、首/尾帧（G5/G6）、封面（G9）选定可执行的生图渠道
- 方式：平台内置工具**真实出图 6 张**（2 张交付图 + 1 张延时基线 + 3 张能力探针，另有 1 次尺寸请求被 400 拒绝）；Pollinations **2 张**；其余外部渠道**仅只读探测**（无付费调用、无充值、无代授权、无登录代操作）
- 证据等级：`A` 官方文档/本人实测｜`B` 多源一致｜`C` 单例｜`D` 推论
- 环境基线：出网强制经正向代理 `http://127.0.0.1:18080`，出口 IP 属火山引擎北京机房（沿用 `docs/ops/素材采集访问卡点排查报告.md` 结论）

---

## 0. 结论先行

| 问题 | 结论 |
|---|---|
| **免凭据**就能出图的渠道 | 全表 13 项里只有 **2 条**：平台内置 `GenerateImage` 与 Pollinations classic 端点。智谱 CogView-3-Flash、硅基流动 Kolors 虽「标价免费」，但**都要注册并拿 API Key**（实测无 key 直接 401），不属于「免登录可用」 |
| `GenerateImage` 后端是谁 | **火山方舟图片生成接口**。用非法尺寸触发报错，回显 `[callArkImageGeneration] GenerateImages failed: Error code: 400 ... image size must be at least 3686400 pixels` → 已从「未披露」变为「后端可定位」，型号仍未回传 |
| `GenerateImage` 能否图生图/参考图 | **不能**。额外传 `image` 参数被**静默丢弃**（不报错、不生效）：给它茶杯图 + 「按参考图改画成线描」，出来一张与茶杯无关的自行车线描 |
| 为什么不能直接当主力 | 实测 6 张（3 组场景），角色锁 3 项全部失守：**断角**（画成整根锥体/带环纹）、**墨点眼**（画成白圈/白点，不是墨点）、**毛笔尖尾**（画成扇状手指）；且同提示词两次结果不同（剪影 IoU 0.839）、无 seed 参数 → **锁不住角色** |
| 真正适合本项目的 | **火山方舟 doubao-seedream-4.5**：唯一同时给「多图参考 ≤14 张 + 组图 ≤15 张 + 4K」的渠道，正好对应「三视图锁形 → 多参考图锁角色 → 首帧套色调」；¥0.25/张，新账号 200 张免费额度足够覆盖本集 49 张物料 + 返工 |
| 卡点 | 方舟需**实名 + API Key**（本人操作）；即梦 CLI 需**OAuth 设备码登录**（本人操作）；LibTV 需登录且 robots 禁 `/api/`，只能人工。三者都不能由我代办 |
| 本报告的实测产物 | [墨团三视图 v1](computer:///workspace/kling4.5-kgmgvif2/projects/ep01/01_character/墨团_三视图_v1.jpg)｜[S01 首帧 v1](computer:///workspace/kling4.5-kgmgvif2/projects/ep01/04_keyframe/S01_first_v1.jpg)｜探针证据图 5 张在 `docs/R11/evidence/`（含[图生图探针](computer:///workspace/kling4.5-kgmgvif2/docs/R11/evidence/genimage_img2img_probe.jpg)、[复现性 A](computer:///workspace/kling4.5-kgmgvif2/docs/R11/evidence/genimage_repeat_A.jpg)/[B](computer:///workspace/kling4.5-kgmgvif2/docs/R11/evidence/genimage_repeat_B.jpg)） |

---

## 1. 总对比表

> 「沙箱可达」一栏为本次实测的 HTTP 结果；`401/400/404` 均代表**网络通、只差凭据或参数**，不是不可达。

| # | 名称 / 类型 | 模型 | 能力边界（文生图 / 图生图 / 参考图 / 重绘 / 放大 / 批量 / 比例分辨率） | 免费额度与单价 | 鉴权 | 沙箱可达 | 许可 | 实测结果 | 等级 | 推荐用途 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **平台内置 `GenerateImage`** / 内置工具 | **后端 = 火山方舟图片接口**（报错回显 `callArkImageGeneration`）；型号未回传（XMP 只有 TC260 AIGC 标签） | 文生图 ✅；**图生图 ❌（实测：`image` 参数被静默丢弃）**；参考图 ❌；局部重绘 ❌；放大 ❌；批量 ❌（1 次 1 张）；比例：5 档预设 + 自定义 px（总像素 3,686,400–16,777,216，宽高比 1:16–16:1）；**无 seed / 无负面词 / 无 cfg 参数** | 未见任何额度/计费提示（**未披露**）；因后端为 Ark，实际应在 Ark 账单侧计费（`D`） | **✅ 免凭据**（平台内建，无需 key） | ✅ 已出 6 张 | 平台条款；输出自带 AIGC 标签（合规友好） | ① 三视图 ~60s / 2240×1680；② S01 ~96s（并发）/ 1440×2560；③ 延时基线 44.3s / 1920×1920；④ **1080×1920 被拒**：`400 ... image size must be at least 3686400 pixels` → 9:16 最小只能到 1440×2560；⑤ **可重复性探针**：同提示词两次 → 剪影 IoU 0.839、4.86% 像素差 >16（断角角度、眼睛画法都变） | **A** | 气氛参考、构图草稿、**不可**作角色卡 |
| 2 | **即梦 Dreamina CLI** / 官方 CLI | 由子命令决定（CLI 不硬编码模型，需 `dreamina text2image -h` 查） | 文生图 ✅ `text2image`；图生图/改图 ✅ `image2image`；放大 ✅ `image_upscale`；批量 ⚠️ 逐条异步任务；比例分辨率由子命令参数决定 | 消耗账号积分；即梦官网写明「每日登录赠送积分」，具体张数未在文档量化 [C] | **OAuth 设备码**（`dreamina login`，`verification_uri = https://jimeng.jianying.com/ai-tool/cli-auth`） | ⚠️ **二进制未安装**；下载源 HEAD 200（`last-modified 2026-10-29`）可装 | 官方 CLI 包（含官方 `SKILL.md`）；商用按即梦用户协议 | 未出图：`/workspace/bin/dreamina` **不存在**；`~/.dreamina_cli/` 只有 `logs/` + `version.json 1.4.22`；`~/.local/share/dreamina/byted_cli_user_token.json` 存在但 `token_expires_at=0001-01-01`、`login_expires_at=2026-12-22T10:54` → **未登录（授权已过期）** | **A**（访问方式与命令面） | 备选主力：`image2image` 修角色、`image_upscale` 补 1080×1920 |
| 3 | **火山方舟 Ark** / 官方 API | `doubao-seedream-4.0` / `4.5` / `5.0-lite` / `5.0-flash` / `5.0-pro` / `5.5`（Agent Plan 文档）；`doubao-seedream-3.0-t2i`；`doubao-seededit-3.0-i2i` | 文生图 ✅；图生图 ✅（`seededit-3.0-i2i`）；**多图参考 ✅ 2–14 张**；组图 ✅ ≤15 张；局部重绘 ⚠️ 只能整图重生成；放大 ❌ 无独立接口；批量 ✅ 组图/并发；尺寸 1K/2K/4K 或显式 px（总像素 921,600–16,777,216，比例 1/16–16），9:16 推荐 1440×2560 | **4.0 200 张 / 4.5 200 张 / 5.0-lite 50 张**（官方免费额度表）；单价：4.0 ¥0.20、4.5 ¥0.25、5.0-flash ¥0.12、5.0-lite ¥0.22、5.0-pro ¥0.30（≤261 万像素）/¥0.60（>261 万）；**输入图免费**；审核失败不计费 | **实名认证 + API Key**（控制台开通） | ✅ `POST /api/v3/images/generations` → `401 AuthenticationError`（仅缺 key） | 火山引擎服务条款；需落实 AIGC 标识 | 未出图（无 key，未调用付费接口） | **A**（文档与价格）/ **B**（免费额度） | **主力**：三视图、角色卡、首/尾帧、封面 |
| 4 | **豆包网页** / 网页端 | Seedream 5.5（团队已验证） | 文生图 ✅；图生图 ✅（上传参考）；批量 ❌（人工逐次）；比例分辨率由网页设置 | 免费额度未明 [D] | 网页账号登录（人工） | ✅ `www.doubao.com` 200（382 KB） | 豆包用户协议 | 未复测（需人工登录）；本环境无法自动化出图 | **C** | 人工补单张、救急 |
| 5 | **LibTV**（Kling 4.5 视频平台）/ 在线平台 | image 节点：`doubao-seedream-5-5` / `mj-v8.2` / `lib-image-2` / `nebula-3` / `aurora-3-prime`；另有 Kling Image 4.0 | 文生图 ✅；图生图/参考 ✅（画布节点可连参考）；放大 ⚠️ 待验证；批量 ⚠️ 逐节点；比例分辨率在节点 `settings` 内 | 声称 1–24 积分/张 [D]（`/pricing`、`/vip` 均 404，未取得官方价目） | 账号登录 + 积分（人工） | ✅ 站点 200；`robots.txt` 明文 `Disallow: /api/` → **不得自动化** | 平台条款；不得抓取 `/api/` | 未出图（需登录与积分，未消耗） | **B**（模型清单）/ **D**（单价） | 已在 LibTV 出片时的顺手补图，只做人工 |
| 6 | **Pollinations** / 公共免费 API | `sana`（`/models` 仅返回这一个） | 文生图 ✅；其余全 ❌；**尺寸上限 768×768 面积**（按比例裁剪）；仅 `seed` 可控，无参考图 | 完全免费、免 key；**每 IP 45 秒 1 张**，超限 402 | **✅ classic 端点免凭据**；`gen.pollinations.ai` 需 key（实测 401「A valid API key is required」） | ✅ 200（4.85 s / 6.93 s），一次 9:16 请求遇 503 | 需遵守 ToS；**输出 JPEG 角落带 pollinations.ai 水印** | 1024×1024 请求 → 实得 **768×768**；1080×1920 请求 → 实得 **576×1024**；画面风格与「宣纸线描」差距大 | **A** | 仅气氛参考；成片不可用（水印 + 分辨率） |
| 7 | **智谱 BigModel** / 官方 API | `CogView-3-Flash`（免费）、`CogView-4`、`GLM-Image` | 文生图 ✅；多分辨率；图生图/参考/重绘/放大 ❌（该线未提供） | **CogView-3-Flash 完全免费**；CogView-4 ¥0.06/次；GLM-Image ¥0.1/次 | **❌ 不免登录**：需注册 + API Key（手机/邮箱）；官方 FAQ 明确「调用 API 并不强制要求实名认证」 | ✅ `POST /api/paas/v4/images/generations` 无 key → **401 `{"code":"1001","message":"Header中未收到Authorization参数"}`** | 智谱开放平台条款 | 未出图（无 key）；免费额度与「免凭据」已分别确认：免费 ✅、免凭据 ❌ | **A**（价格 + 实名政策 + 401） | 兜底：唯一「免费且免实名」的 Key 渠道，适合铺气氛图 |
| 8 | **硅基流动 SiliconFlow** / 官方 API | `Kwai-Kolors/Kolors`（免费）、`Qwen/Qwen-Image`、`Qwen-Image-Edit(-2509)` | 文生图 ✅（Kolors/Qwen-Image）；**图生图/编辑 ✅（Qwen-Image-Edit）**；参考图 ⚠️ 单图；放大 ❌；批量 ⚠️ 并发 | **Kolors 免费/张**；Qwen-Image 及 Edit ¥0.30/张；新用户注册赠额度 | **❌ 不免登录**：短信/邮箱注册 + API Key，且**须实名认证**（官方 FAQ 引《网络安全法》） | ✅ `POST /v1/images/generations` 无 key → **401 `{"code":30014,"message":"Token is invalid."}`** | 平台条款 | 未出图（无 key） | **A**（价格 + 实名政策 + 401） | 备选：免费文生图 + ¥0.3 改图（需先实名） |
| 9 | **阿里百炼 DashScope** / 官方 API | `qwen-image-2.0` 等 | 文生图 ✅；编辑/参考 ✅（同系模型）；放大 ❌ | ¥0.2/张（官方帮助页）；新用户免费额度 [待验证] | API Key + 实名 | ✅ `dashscope.aliyuncs.com` 401（缺 key） | 阿里云条款 | 未出图 | **B** | 备选（生态重，本项目无必要） |
| 10 | **魔搭 ModelScope** / 社区 API-Inference | Qwen-Image 等开源权重 | 视模型而定 | 每日免费推理额度 [待验证] | **❌ 不免登录**：账号 + Token | ✅ `POST api-inference.modelscope.cn/v1/images/generations` 无 token → **401 `Authentication failed, please make sure that a valid ModelScope token is supplied`** | 模型许可各异（Qwen 系 Apache-2.0 为主） | 未出图（无 token）；推理端点已确认可达 | **A**（401 实测） | 待验证额度，不列入当前栈 |
| 11 | HuggingFace Inference / 公共 API | — | — | — | Token | ❌ `api-inference.huggingface.co` **000 超时 5 s** | — | 网络层被断，与凭据无关 | **C** | 不可用 |
| 12 | 能力市场（IDE 插件市场「技能」页签）/ 平台市场 | — | — | — | — | 本沙箱**无市场检索接口** | — | 已安装 9 个 Skill 中无生图项；已授权 MCP 仅 `computer-use`。详见 §3 | **A**（现状）/ **D**（可安装项） | 需本人在 IDE 市场按关键词搜，判定标准见 §3 |
| 13 | **即梦AI 官方 API**（火山视觉智能）/ 官方 API | 即梦图像生成（与即梦 App 同源） | 文生图 ✅；图生图 ✅；按 Action 组合（详见控制台文档） | 新账号**体验额度 200 次**、并发 1（官方计费说明）；付费按次 | AK/SK 签名 + **实名** | ✅ `visual.volcengineapi.com` → `400 MissingParameter`（仅缺 `Action`，链路通） | 火山引擎条款 | 未出图（无 AK/SK） | **A**（官方计费页）/ **C**（能力细节） | 与方舟二选一，不重复开通 |

---

## 2. 平台内置 `GenerateImage` 实测明细

### 2.1 参数与产物

| 项 | 三视图 | S01 首帧 | 延时基线 |
|---|---|---|---|
| 工具名 | `GenerateImage` | `GenerateImage` | `GenerateImage` |
| 请求尺寸 | `landscape_4_3` | `portrait_16_9` | `square` |
| **实得尺寸** | **2240×1680** | **1440×2560** | **1920×1920** |
| 格式 / 体积 | JPEG / 337 KB | JPEG / 353 KB | JPEG |
| 耗时 | 约 60 s（11:31:41 起 → 11:32:43 落盘） | 与上一条并发，批次内 96 s 出两图 | **44.3 s**（11:33:33 → 11:34:18） |
| 后端模型 | **未披露** | 未披露 | 未披露 |
| 元数据 | 仅 TC260 AIGC 标签（`Label:1`、`ContentProducer` 统一社会信用代码、`ProduceID` UUID） | 同左 | 同左 |
| 计费信息 | 调用全程未见任何额度/单价/消耗提示 | 同左 | 同左 |

**尺寸链提醒**：没有 1080×1920 预设。9:16 只能拿到 1440×2560，需下采样 0.75 得 1080×1920；`portrait_4_3` 为 1680×2240（仍是竖版，不是横版三视图）。

### 2.2 结构遵循度逐项核对（对着 `script.md` §3.1 墨团锁）

| 锁定项 | 要求 | 三视图 | S01 首帧 | 判定 |
|---|---|---|---|---|
| 三视图布局 | 正/侧/背等距同比例 | ✅ 三视图齐、同一地线、同尺度 | — | 通过 |
| 画幅与留白 | 9:16，上部 40% 留白 | — | ✅ 留白干净、无线块侵入 | 通过 |
| 背景 | 宣纸底 `#F1E8D8`，报纸只用横线块、无可读字 | ✅ 纸纤维可见 | ✅ 报纸线块、零可读文字 | 通过 |
| 断角 | 单角，**断口 45° 斜切**，断口内 2 圈年轮线 | ❌ 整根角被画成带 3–4 道横纹的锥体，看不出「断」 | ❌ 角完整、尖端锋利，无断口 | **失守** |
| 墨点眼 | 两点实心墨点，无眼白、无高光 | ❌ 画成细白线圈（读作「有眼白」） | ❌ 同为空心白圈 | **失守** |
| 毛笔尖尾 | 末端 3–5 根墨须，**无手指** | ❌ 画成 6–9 根放射直线，像手掌/扇子 | 未入画 | **失守** |
| 平涂无渐变 | 无渐变、无高光、无 3D | ✅ 墨团本体平涂 | ❌ 两半硬币有灰色柔光渐变 | 部分失守 |
| 线宽 | 4–6 px 墨线 | ❌ 约 1–2 px（在 2240 px 宽下） | ❌ 同样偏细 | 失守 |
| 硬币裂两半 + 金属屑 | 裂成两半，屑向右下放射 | — | ✅ 两半清晰、屑向右下 | 通过 |

**结论（`A`，本人实测）**：`GenerateImage` 对**构图、画幅、留白、道具状态**这类「可描述的空间关系」遵循度不错；对**造型锁**（断角年轮、实心墨点眼、毛笔尾）几乎不响应——提示词已逐条写明并加了负面项，仍被模型改写为「更常见的样子」。所以它只能当**气氛参考/构图草稿**，不能出角色卡。

> 附：画风服从度是「有条件」的。茶杯测试写「flat minimalist illustration」仍出柔光写实产品图；而重复性探针写「1980s Chinese single-line ink drawing, flat fill」时**确实出了平涂线描**（见 `evidence/genimage_repeat_A.jpg`）。结论修正为：**画风可用强风格词拉过去，造型锁拉不过去**。

### 2.3 图生图 / 参考图能力探针（本轮新增，全部免凭据可复现）

| 探针 | 做法 | 结果 | 判定 | 等级 |
|---|---|---|---|---|
| P1 隐式图生图 | 调 `GenerateImage` 时额外传 `image: "/tmp/timed_probe_1.jpg"`，提示词写「按参考图把茶杯改画成线描，保持构图」 | 调用**不报错**，但输出是一张**与茶杯无关的自行车线描**（`evidence/genimage_img2img_probe.jpg`），1920×1920 | ❌ **不支持图生图**；未知参数被静默丢弃，输出只由文本决定 | A |
| P2 参考图 / 角色锁 | 同一提示词连出 2 张（`evidence/genimage_repeat_A.jpg` / `_B.jpg`） | 剪影 **IoU 0.839**、**4.86%** 像素差 >16；断角角度（A 垂直 / B 右倾 30°）、眼睛画法（A 白环+黑心 / B 纯白点）都变 | ❌ **无 seed / 无参考** → 同一段描述不能复现同一角色 | A |
| P3 尺寸闸门 | 请求 `1080x1920`（2,073,600 px） | `400 ... image size must be at least 3686400 pixels`，请求被拒 | ❌ 9:16 **最小只能 1440×2560**（=3,686,400 px，正好踩线）；1080×1920 必须后期下采样 | A |
| P4 后端定位 | 由 P3 的报错回显 | `[callArkImageGeneration] GenerateImages failed` | ✅ 后端为**火山方舟**图片接口；像素闸门 3,686,400–16,777,216 与 Ark 文档中「仅 2K/4K + 显式 px」那一档一致，型号未回传 | A（后端）/ D（型号） |

**对项目的直接含义**：首帧要 1080×1920，`GenerateImage` 只能给 1440×2560 再缩 0.75；角色一致性只能靠「一张张挑」而不能靠 seed 复现。这两条都指向同一个结论——**角色卡必须走有参考图能力的渠道（方舟）**。

---

## 3. 能力市场现状（Skill / 插件 / MCP）

| 项 | 实测结果 | 等级 |
|---|---|---|
| 已安装 Skill（`/data/user/builtin/baseline/global/skills`） | 磁盘上共 9 个：`digital-avatar-creator`、`dynamic-ui`、`run`、`run-skill-generator`、`skill-creator`、`TRAE-browseruse`、`TRAE-browseruse-external`、`TRAE-code-mode-orchestrator`、`TRAE-doctor`；本会话实际对我开放 2 个（`TRAE-browseruse`、`skill-creator`）。**无任何生图/文生图 Skill** | A |
| 已授权 MCP | 仅 `builtin::mcp.config.ext.computer-use`（`mcp_harness_discovery` 的授权清单里只有它）。**无生图 MCP** | A |
| 插件 | `/app/pre/plugin-binaries` 只有 `dws`、`wecom-cli`（企业协同），与生图无关 | A |
| 市场检索 | 本沙箱**没有市场检索 API**；官方文档说明市场在 IDE「设置 → 插件市场 → 技能」里人工搜索安装。因此「可安装项清单」我**无法**给出，只能给搜索词与判定标准 | A（限制）/ D（可安装项） |
| 最接近「可安装生图能力」的东西 | 即梦 CLI 官方包自带 `SKILL.md`（安装脚本会落到 `~/.dreamina_cli/dreamina/SKILL.md`），装完即成为 agent 可用的生图技能。**它不是市场项，是官方 CLI 的一部分**，装完还需 OAuth | A |

**给本人在 IDE 市场检索的关键词与判定标准**（我不代替安装）：

- 关键词：`image generation`、`生图`、`文生图`、`Seedream`、`Flux`、`Nano Banana`、`即梦`、`Dreamina`、`koukoutu`（抠图）
- 装前必看三条：① 是否要 API Key（要 key 的等于把费用转移给某个第三方）；② 是否只封装了文生图（本项目缺的是**图生图/参考图**）；③ 是否声明可商用与输出尺寸上限

---

## 4. 官方渠道接入方式（只记录，不代为授权）

### 4.1 即梦 Dreamina CLI

```bash
# 官方安装（本次未执行，仅记录；脚本已下载审阅，未 pipe 到 bash）
curl -fsSL https://jimeng.jianying.com/cli | bash
# 装到 ~/.local/bin/dreamina，并把官方 SKILL.md 放到 ~/.dreamina_cli/dreamina/SKILL.md
dreamina -h                 # 看命令面
dreamina user_credit        # 看积分（未登录会失败）
dreamina login              # OAuth Device Flow，会打印 verification_uri + user_code
```

- 授权入口：`https://jimeng.jianying.com/ai-tool/cli-auth`（本人浏览器完成，**不要**把 `user_code`/`device_code` 贴到任何公开位置）
- 生图相关子命令：`text2image`（文生图）、`image2image`（图生图/改图）、`image_upscale`（放大）
- 当前状态：**未安装 + 未登录**，`token_expires_at = 0001-01-01`（等价于从未拿到 token）
- 计费：走账号积分，`user_credit` 可查；贴 `--poll=N` 可等结果，超一小时按异步任务处理

### 4.2 火山方舟 Ark（推荐作为主力）

```bash
# 只读验证：无权时必然 401，不会产生费用
curl -s -o /dev/null -w '%{http_code}\n' \
  -X POST https://ark.cn-beijing.volces.com/api/v3/images/generations \
  -H "Authorization: Bearer $ARK_API_KEY" -H 'Content-Type: application/json' \
  -d '{"model":"doubao-seedream-4.5","prompt":"ping","size":"1K","response_format":"url"}'
# 期望：无 key → 401 AuthenticationError；有 key → 200 且返回 data[0].url
```

- 开通顺序（本人操作）：火山引擎注册 → **实名认证** → 方舟控制台开通模型服务 → 创建 API Key → 在「开通管理」领 200 张免费额度
- 模型与尺寸：`doubao-seedream-4.5`，9:16 用 `1440x2560`（官方推荐值），也可 `size:"2K"/"4K"` 让模型自判
- 参考图：`image` 字段传数组，最多 14 张（4.0/4.5 专用），配 `sequential_image_generation:"auto"` + `max_images` 出组图（≤15 张）

### 4.3 豆包网页 / LibTV

- 豆包：`www.doubao.com` 可访问，需人工登录；已验证 Seedream 5.5 可用（团队记录，`C`），**免费额度与商用条款未确认**，不作为生产链路
- LibTV：`robots.txt` 明文 `Disallow: /api/`，**不做任何接口采集**；只能在已有账号下人工点选 image 节点补图

---

## 5. 推荐栈

### 主力：火山方舟 `doubao-seedream-4.5`（¥0.25/张，200 张免费）

**为什么是它**

1. **唯一能解「角色锁」的渠道**：多图参考 2–14 张 + 组图 ≤15 张，正好对上 `script.md` §4.1 的 G1/G2 → G5/G6 链路（先出三视图，再用三视图当参考出 16 张首帧），这是 `GenerateImage` 和 Pollinations 都做不到的
2. **免费额度覆盖全片**：本集物料 49 张（G1 8 + G2 9 + G3 5 + G4 4 + G5 16 + G6 6 + G9 1），按 2.5 轮返工算 ≈123 张 < 200 张 → **首集图片成本 0 元**
3. **额度用完也可控**：49 张全付费仅 ¥12.25；对比视频侧 98.4 积分，图片侧不再是成本盲区（补上 `script.md` §8 的 U5）
4. **合规友好**：审核失败不计费；`seededit-3.0-i2i` 可做整图改（不需要局部重绘精度）
5. 沙箱实测 401 而非超时 → 网络链路无卡点，只差 key

**落地要求**：需本人完成实名 + 建 key。在此之前此栈处于「待授权」状态。

### 备选：即梦 CLI（`image2image` + `image_upscale`）

- 用途：① 方舟额度用尽/排队时的替换；② **放大补足**——`GenerateImage` 与方舟都只给 1440×2560，`image_upscale` 可把 1440×2560 → 1080×1920 之外的更高档，或修 S01 的硬币渐变
- 优势：每日登录送积分（官网明示），单张边际成本 0；官方 CLI，命令面清晰
- 代价：需 OAuth；`image2image` 的模型与比例要在 `-h` 里逐个确认，不能照抄

### 兜底（两层）

**兜底 A：平台内置 `GenerateImage`（免凭据，随时可用）**

- 用途：**构图与气氛参考**、开会时快速对齐「这镜长什么样」、给提示词研究专家做视觉锚点；也可作为「首帧拼贴」的底图（后期重绘线条）
- 明确不用它做：角色三视图、需要锁造型的最终首帧
- 优势：零配置、零成本、零授权，任何时候都能出图
- 已知短板（本轮新增实测）：**不支持图生图/参考图**（`image` 参数被静默丢弃）、**无 seed 不可复现**、**不能直出 1080×1920**、无计费透明度

**兜底 B：智谱 `CogView-3-Flash`（免费 + 免实名，只需注册拿 Key）**

- 为什么提到兜底：全表里唯一「单价 0 且不要求实名」的 Key 渠道（官方 FAQ 原文「调用 API 并不强制要求实名认证」），申请成本最低
- 用途：批量铺气氛图/试构图/给提示词做视觉对照，不用于角色卡（无参考图能力）
- 代价：仍需注册 + 拿 Key（无 key 实测 401 `code 1001`）；画风与角色锁同样不可控

### 不推荐但可留档

| 渠道 | 为什么只留档 |
|---|---|
| Pollinations | 水印 + 576×1024 上限 + 45 s/张，成片不可用；做气氛参考也要先裁水印。注意 `gen.pollinations.ai` 已改为**必须带 key**（实测 401），只有 classic `image.pollinations.ai` 才免 key |
| 硅基流动 Kolors（免费）/ Qwen-Image-Edit（¥0.3） | Kolors 免费，但**注册后须实名**（官方 FAQ 引《网络安全法》）→ 门槛高于智谱；Qwen-Image-Edit 能做改图，但单图参考弱于方舟的 14 张 |
| 即梦AI 官方 API（火山视觉） | 体验 200 次听起来好，但与方舟同属火山账号体系、同样要实名 + AK/SK，本项目没有理由同时开两套 |
| 阿里百炼 / 魔搭 / HF Inference | 百炼与魔搭各多一套账号；HF 本环境 000 超时不可用 |

**推荐栈一句话**：方舟出「准」（角色卡 + 首帧），即梦 CLI 修「形」（改图 + 放大），`GenerateImage` 出「快」（免凭据草稿），智谱 Flash 出「多」（免费铺量）；主线 49 张物料在 0–12 元区间落地，且不依赖任何付费承诺。

---

## 6. 最小验证步骤（按顺序，每步都有通过标准）

| 步 | 动作 | 通过标准 | 谁做 |
|---|---|---|---|
| 1 | 本人完成火山方舟实名 + 建 Key + 领免费额度 | 控制台显示 `doubao-seedream-4.5` 剩余 200 张 | 本人 |
| 2 | 用 §4.2 的 curl 打一次 `1K` 单图 | HTTP 200，返回 `data[0].url`，下载图能打开 | 我（拿到 key 后） |
| 3 | 同一提示词换 `1440x2560` 出 S01 首帧 | 尺寸 = 1440×2560；断角、墨点眼、毛笔尾三项目视通过 | 我 + 质量审核 |
| 4 | 用三视图当参考图（`image` 数组 3 张）+ `sequential_image_generation:auto, max_images:3` 出三张候选 | 三张之间角色一致；单张排查列出的 3 项全过 | 我 |
| 5 | 记录 `submit_id`/耗时/实际张数/扣费 | 账单张数 = 成功张数；无失败计费 | 我 + 成本专员 |
| 6 | 若第 3–4 步不达标 → 装即梦 CLI，`text2image` 出同样两图做 A/B | 两渠道并排，角色锁通过率更高者为主力 | 我（待本人 OAuth） |

---

## 7. 未验证项（勿当结论）

| # | 项 | 现状 | 如何补 |
|---|---|---|---|
| V1 | `GenerateImage` 后端模型名 | **后端已定位为火山方舟**（报错回显 `callArkImageGeneration`，`A`）；具体型号仍未回传 | 平台方文档；或对比 4.5/5.x 的像素闸门差异 |
| V2 | `GenerateImage` 是否计费 | 全程无提示；因后端是 Ark，**推断**消耗平台侧 Ark 额度（`D`） | 平台账单/用量页 |
| V3 | 豆包网页 Seedream 5.5 的免费额度与商用条款 | 仅团队单例（`C`） | 本人登录后看额度页 |
| V4 | LibTV 图片节点 1–24 积分/张 | `/pricing`、`/vip` 均 404 | 登录后看充值页实价 |
| V5 | 即梦 CLI 每日免费积分对应几张图 | 官网只说「每日登录赠送」 | 登录后 `dreamina user_credit` + 出 1 张对比 |
| V6 | `doubao-seedream-5.5` 单价与免费额度 | 价格表只到 5.0-pro | 方舟控制台开通管理页 |
| V7 | Kling 4.5 首帧接受的分辨率 | 沿用 `script.md` U4 | 首帧喂进 LibTV 时实测 |
| ~~V8~~ | 智谱/硅基流动是否需实名 | **已结**：智谱**不强制实名**（官方 FAQ）；硅基流动**须实名**（官方 FAQ 引《网络安全法》）— 均 `A` | — |
| ~~V9~~ | 魔搭 ModelScope 推理端点 | **已结**：`api-inference.modelscope.cn` 无 token → 401（`A`）；免费额度仍未验 | 有 token 后测额度 |

---

## 8. 合规边界（本次遵守情况）

- ✅ 未调用任何付费接口、未充值、未领券、未消耗积分
- ✅ 本轮能力探针全部是**平台内置工具**的普通调用，探针用图是本轮自己生成的茶杯图，未上传任何用户素材
- ✅ 未代替用户完成登录/人机验证；即梦 OAuth 只记录入口，不发起 `dreamina login`
- ✅ 未输出任何 token / cookie / device_code / user_code（本地状态文件只读取了字段名与过期时间）
- ✅ 未采集 `api.liblib.tv` 的 `/api/`（robots 明文禁止），LibTV 单价标 `D`
- ✅ 安装脚本只下载审阅，未 `| bash` 执行
- ✅ 未做任何绕过风控/鉴权/水印的尝试；Pollinations 水印如实记录为「成片不可用」

---

## 9. 能力清单：已验证 / 待验证 / 不可用

> 口径：**已验证**＝我本轮亲自跑通或有 A 级官方文档双重支撑；**待验证**＝只确认了可达性/价格，未真正出图；**不可用**＝实测明确失败或政策禁止。阻塞项单独标注。

### 9.1 已验证（可放心依赖）

| 项 | 已验证到什么程度 | 证据 |
|---|---|---|
| `GenerateImage` 文生图 | 6 张实图；3 种尺寸；延时 44–96 s；JPEG | §2.1 + `projects/ep01/` 两张交付图 |
| `GenerateImage` **无图生图/参考图** | `image` 参数静默丢弃，输出与输入无关 | §2.3 P1 + `evidence/genimage_img2img_probe.jpg` |
| `GenerateImage` **无 seed、不可复现** | 同提示词两次：IoU 0.839、4.86% 像素差 | §2.3 P2 + `evidence/genimage_repeat_A/B.jpg` |
| `GenerateImage` **不能直出 1080×1920** | 400 明确拒绝，闸门 3,686,400 px | §2.3 P3 |
| `GenerateImage` **后端 = 火山方舟** | 报错回显 `callArkImageGeneration` | §2.3 P4 |
| Pollinations classic 免 key 出图 | 2 张实图；1024²→768²、1080×1920→576×1024；带水印 | §1 第 6 行 + `evidence/pollinations_*.jpg` |
| ARK/pollinations 之外的**免凭据性** | 智谱 401 `1001`、硅基 401 `30014`、魔搭 401「token required」、`gen.pollinations.ai` 401「API key required」 | §1 第 7/8/10 行 + §9.3 |
| 方舟价格与免费额度 | 官方价格表 + 官方产品页免费额度表 | §1 第 3 行 |
| 即梦 CLI 命令面与登录方式 | 官方 install 脚本 + 官方 `SKILL.md` 全文；本地状态显示未登录 | §1 第 2 行、§4.1 |

### 9.2 待验证（🔒 = 阻塞在凭据）

| 项 | 缺什么 | 阻塞标记 |
|---|---|---|
| 方舟 `doubao-seedream-4.5` 出图质量（角色锁通过率） | 🔒 实名 + API Key | **阻塞：方舟 Key** |
| 方舟多图参考（3 张三视图 → 首帧）一致性 | 🔒 实名 + API Key | **阻塞：方舟 Key** |
| 方舟免费额度是否真到账 200 张 | 🔒 控制台账号 | **阻塞：方舟 Key** |
| 即梦 CLI `text2image` / `image2image` / `image_upscale` 实效果 | 🔒 OAuth 设备码 | **阻塞：即梦 OAuth** |
| 即梦每日免费积分折几张图 | 🔒 OAuth | **阻塞：即梦 OAuth** |
| 智谱 CogView-3-Flash 实出图质量与非实名可用性 | 🔒 智谱 Key（注册即得，免实名） | **阻塞：智谱 Key**（最低门槛） |
| 硅基流动 Kolors 实出图质量 | 🔒 实名 + Key | **阻塞：硅基 Key** |
| 豆包网页 Seedream 5.5 额度/条款 | 🔒 网页登录 | **阻塞：豆包登录** |
| LibTV 图片节点实际单价 | 🔒 登录 + 积分 | **阻塞：LibTV 登录** |
| 魔搭推理免费额度 | 🔒 Token | **阻塞：魔搭 Token** |

### 9.3 不可用（本轮判死或政策禁止）

| 项 | 判定依据 | 等级 |
|---|---|---|
| HuggingFace Inference | `api-inference.huggingface.co` 000 超时 5 s（网络层阻断） | A |
| `gen.pollinations.ai` | 401「A valid API key is required」→ 已非免费匿名端点 | A |
| Pollinations 用于成片 | 水印 + 576×1024 + 45 s/张 | A |
| LibTV 接口自动化 | `robots.txt` 明文 `Disallow: /api/` | A |
| 抖音 `aweme/detail` 类签名接口 | 需 `a_bogus`，本项目不做绕过 | 沿用 ops 报告 |

---

**上游依据**：`projects/ep01/script.md`（§3.1 墨团锁、§4.1 物料清单、§8 不确定项）｜`docs/ops/素材采集访问卡点排查报告.md`（出网与出口 IP 基线）｜`docs/libtv/REPORT.md`（LibTV image 节点模型清单）

**下游交接**：提示词研究专家 —— 方舟版提示词需按「主体 + 造型锁 + 参考图角色说明」重写，不要把 `GenerateImage` 的句式直接搬过去；成本控制专员 —— 图片侧单价与免费额度已补（§1 第 3 行），可回填 `script.md` §7.2 与 U5。
