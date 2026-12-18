# GitHub 同类项目调研报告

> 对应文档：《AI Video Production Agent Team 项目规划书》v1.0（项目代号 AI Video Studio）
> 调研日期：2026-12-17
> 调研方式：GitHub 仓库搜索（repositories 搜索接口）+ 仓库主页与 commits 订阅源（atom）逐条核对 + README 原文阅读
> 数据口径：star / fork / 最近提交 / 许可协议均为调研当日读取仓库页面所得；"最近提交"取自默认分支 `commits/<branch>.atom` 的最新条目，与页面 `pushed_at` 可能相差数小时到一天。

---

## 0. 核查与免责说明

1. **本报告所有链接均为调研当日可访问的真实仓库地址**，未使用推测或拼接的地址。
2. star 数为整数快照，会持续变化；本报告按"量级"描述（千级 / 万级），并保留读取当日的精确值。
3. **未逐行审计代码**。项目的核心能力描述来自 README 自述，属于"项目方主张"，不等同于独立验证结果。凡未读源码即下判断的地方，本报告均已标注。
4. 检索过程中发现**若干 star 与 fork 严重不匹配、创建后一天内完成提交、README 主体为联盟推广链接**的仓库（详见 §6），已标记为"疑似推广仓库"，未计入推荐。
5. 检索时使用了以下查询词，便于复核：`kling api`、`klingai`、`kling mcp`、`kling prompt`、`kling sdk python`、`kling 4.5`、`ai video generation workflow`、`storyboard ai`、`ai short film agent`、`video prompt engineering`、`comfyui`、`可灵`、`视频 分镜 agent`、`ai video 工作流 平台`、`multi agent video generation`、`open source ai video studio`、`video generation task queue`、`video generation api gateway`、`litellm`。

---

## 1. 结论速览

**没有任何一个项目与计划书 1:1 对口。** 计划书的组合是"Kling 优先 + 公开案例逆向研究 + 证据分级知识库 + 自建 Skills 治理 + 成本审批门禁 + 独立 Web 平台"，GitHub 上的项目基本只覆盖其中 2–3 项。

**但有三条可直接落地的复用路径：**

| 复用路径 | 首选项目 | 理由 |
|---|---|---|
| 后端骨架（异步队列 + 多 Provider + 成本计量） | `myccarl/ai-shortVideo-pipeline`（MIT） | 已经做了 FastAPI 编排 + Redis 队列 + worker + 多模型故障转移 + Kling 2.5/3.0/4.0 + 按租户计量限流，与阶段四技术架构高度同构 |
| 工作台前端骨架（分镜画布 + 素材库 + MCP） | `Forget-C/Jellyfish`（Apache-2.0） | React + FastAPI，剧本拆场 → 分镜画布 → 图生视频 → 画布 MCP，许可最宽松 |
| Skills 层设计范式 | `zenstory-ai/drama-skills`（MIT）、`wangzai-double-milk/Vibefilming`（MIT） | 前者 12 个技能覆盖剧本→分镜→提示词→生成前确认→审片；后者 9 个 Skills 动态发现 + 审片重拍闭环，与 §8 的 Skill 规范几乎同构 |

**最明显的空白（也是我们的机会）：**
- **Kling 官方开源 SDK / MCP 在 GitHub 上不存在**（仅有官方研究组织 `KlingAIResearch` 下的一个 ComfyUI 节点仓库，且未标注许可证）。接入层需要自研。
- **Kling 4.5 专项工具几乎为零**：检索到的 4.5 相关仓库均创建于 2026-12-11 之后、star = 1，属占位/抢先命名，无可复用代码。
- **"证据分级 + 公开案例知识库 + 知识回流"没有任何项目实现**。所有项目都做"生成流水线"，没人做"创作方法论沉淀"。这正是计划书 R09 的独占价值。

---

## 2. 相关度最高的项目清单

按与计划书的贴合度分五组。★ 为调研当日精确值。

### 2.1 A 组：AI 视频生产平台 / 工作台（对应计划书 §10 Web 平台）

| 项目 | 链接 | star | 最近提交 | 许可 | 核心能力（一句话） |
|---|---|---|---|---|---|
| Toonflow | https://github.com/HBAI-Ltd/Toonflow-app | ★24,687（fork 4,527） | 2026-12-08 | MIT | 无限画布写剧本分镜 + 3D 白模预演排机位 + 按镜头生成视频，支持 MCP/A2A 与自选供应商（含 ComfyUI、本地模型） |
| HyperFrames | https://github.com/heygen-com/hyperframes | ★109,158（fork 10,172） | 2026-12-17 | Apache-2.0 | 开源 AI 视频编辑器，用 Claude Code / Codex 编辑或重制视频（偏剪辑与成片环节，非生成编排） |
| ArcReel | https://github.com/ArcReel/ArcReel | ★7,629（fork 1,499） | 2026-12-17 | **AGPL-3.0**（商用需另授权） | 自托管视频工作台：小说/剧本 → 角色场景道具资产 → 分镜 → 视频，跨镜一致性、多供应商、生成前费用预估与调用后用量 |
| Jellyfish | https://github.com/Forget-C/Jellyfish | ★7,694（fork 1,306） | 2026-12-15 | Apache-2.0 | React + FastAPI 短剧工作室：章节拆场 → 分镜画布 → 参考图生图 → 图生视频 → 画布 MCP 外部调用 |
| Pixelle-Video | https://github.com/ATH-MaaS/Pixelle-Video | ★30,956（fork 4,472） | **2026-06-14（近半年未更新）** | Apache-2.0 | 全自动短视频引擎：ComfyUI/RunningHub 工作流 + 直连 DashScope/ARK/**Kling** 等供应商 API |
| AICON（ai-moive-studio） | https://github.com/869413421/ai-moive-studio | ★1,691（fork 257） | 2026-12-14 | Apache-2.0 | 自然语言驱动的无限画布工作流 Agent：剧本拆解 → 分镜 → 素材生成 → 合成，后端用 PostgreSQL/Redis/MinIO |
| LocalMiniDrama | https://github.com/xuanyustudio/LocalMiniDrama | ★2,694（fork 624） | 2026-12-15 | MIT | 本地部署短剧工具：剧本→角色/场景→分镜→视频合成，画布流水线，多服务商含**可灵 Kling（含 Omni）** |
| ComfyUI | https://github.com/Comfy-Org/ComfyUI | ★151,684（fork 18,252） | 2026-12-17 | GPL-3.0 | 节点式扩散模型工作流引擎，事实上是本地/自托管视频生成的通用执行底座 |

### 2.2 B 组：Kling / 可灵 接入层（对应计划书 §3.2、R02）

| 项目 | 链接 | star | 最近提交 | 许可 | 核心能力（一句话） |
|---|---|---|---|---|---|
| ComfyUI-KLingAI-API（官方研究组织） | https://github.com/KlingAIResearch/ComfyUI-KLingAI-API | ★180（fork 24） | 2025-10-24 | **无许可证文件** | Kling 官方 AI 研究组织 `KlingAIResearch` 名下的 ComfyUI 节点，把 Kling 生成接入 ComfyUI 图 |
| VibeFrame | https://github.com/vericontext/vibeframe | ★186（fork 34） | 2026-12-13 | MIT | CLI + MCP：用自有 API Key 调 Seedance/Runway/Veo/**Kling**，前置报价、硬性成本上限、每次调用留台账 |
| genmedia-mcp | https://github.com/Hikhakk/genmedia-mcp | ★109（fork 27） | 2026-12-06 | MIT | Higgsfield API 的本地优先 MCP server，85 个类型化图像/视频模型（含 Kling 3.0） |
| klingCreator | https://github.com/yihong0618/klingCreator | ★227（fork 59） | 2025-07-25 | GPL-3.0 | **逆向** klingai 网页接口的调用库（非官方 API，存在风控与合规风险） |
| TechWithTy/kling | https://github.com/TechWithTy/kling | ★15（fork 5） | 2026-01-26 | **无许可证** | 非官方 Kling Python SDK（类型安全客户端），规模小、无许可 |
| Kling 4.5 相关 | 见 §6.2 | ★1 | 2026-12-15 | MIT | 三个创建于 2026-12-11 之后的占位仓库，无可复用实现 |

> **官方 SDK/MCP 结论**：计划书 §13 列的 `kling.ai/dev`、`kling.ai/app/mcp/guide` 是官方文档入口；**在 GitHub 上未检索到 Kling 官方开源的 API SDK 或 MCP server 仓库**。此项属于"文档形态能力"，需以官方文档为准，本报告不下断言其不存在于其他渠道。

### 2.3 C 组：提示词工程 / 分镜镜头语言 / 模板库（对应 R03、R04、§8 Skills）

| 项目 | 链接 | star | 最近提交 | 许可 | 核心能力（一句话） |
|---|---|---|---|---|---|
| drama-skills | https://github.com/zenstory-ai/drama-skills | ★5,889（fork 931） | 2026-12-16 | MIT | **12 个 Agent Skill** 覆盖原著分析→分集剧本→视觉设定→分镜→图/视频提示词→批量生成→剪辑→审查，含"连戏锁"与跨文档一致性检查脚本 |
| awesome-short-drama-skills | https://github.com/UnderleveledBuilder/awesome-short-drama-skills | ★3,528（fork 414） | 2026-12-14 | CC0-1.0 | 短剧/漫剧 Agent Skill 索引（按剧本/分镜/视觉资产与提示词分组收录，数量级为数十到上百个） |
| awesome-image-video-prompts | https://github.com/ai-boost/awesome-image-video-prompts | ★3,712（fork 268） | 2026-12-15 | GPL-3.0 | 可直接复制的图像/视频提示词库，每条附真实输出与来源 |
| Seedance2-Storyboard-Generator | https://github.com/liangdabiao/Seedance2-Storyboard-Generator | ★3,087（fork 407） | 2026-12-12 | **无许可证** | 剧本→素材编号(C/S/P)→分镜→时间轴格式提示词的工作流 Skill，含运镜关键词表与风格一致性做法 |
| awesome-seedance | https://github.com/ZeroLu/awesome-seedance | ★2,923（fork 324） | 2026-12-17 | MIT | Seedance 提示词与资源合集 |
| visual-skills | https://github.com/smixs/visual-skills | ★942（fork 116） | 2026-12-14 | CC-BY-4.0 | "AI 电影导演"技能：戏剧学优先、14 字段分镜表、按模型分文件（含 `video/references/kling.md`） |
| higgsfield-ai-prompt-skill | https://github.com/OSideMedia/higgsfield-ai-prompt-skill | ★974（fork 188） | 2026-11-18 | MIT | 32 个子技能的电影感提示词体系（**已停止维护**） |
| muse-video-prompt-skill | https://github.com/masonmosen/muse-video-prompt-skill | ★878（fork 147） | 2026-12-02 | MIT | 六段式提示词模板 + 生成后抽帧核验 + 案例卡库 |
| muse-video-skill | https://github.com/LuoJiangYong/muse-video-skill | ★494（fork 89） | 2026-12-09 | MIT | "虚拟剧组引擎"：创意→剧本/分镜/美术/提示词→**通用 IR × 7 模型适配器**编译，38 案例技法库 |
| bang-film | https://github.com/bangtutorial/bang-film | ★55（fork 15） | 2026-12-11 | MIT | 把"竖屏微短剧/短片/单场景"设计成结构化方案的 Agent Skill |

### 2.4 D 组：多 Agent 协作完成视频生产（对应 §4 Agent Team、R07）

| 项目 | 链接 | star | 最近提交 | 许可 | 核心能力（一句话） |
|---|---|---|---|---|---|
| Open-AI-Micro-Drama-Generator | https://github.com/Anil-matcha/Open-AI-Micro-Drama-Generator | ★617（fork 128） | 2026-11-30 | **无许可证** | 编剧/分镜/帧生成/制片四个 Agent 串成管线，视频环节用 `kling-v2.1-standard-i2v`，提供 job 提交 + SSE 进度 + 结果查询 API |
| Vibefilming | https://github.com/wangzai-double-milk/Vibefilming | ★143（fork 19） | 2026-10-27 | MIT | 9 个独立 Skill 动态发现（拆镜/剧本/编导/故事板/提示词/审片等），一个句子→分镜→拍摄→审片→重拍→交付 |
| StateWeaver | https://github.com/ghost233lism/StateWeaver | ★165（fork 18） | 2026-12-07 | NOASSERTION（论文代码） | 多 Agent 协调"故事状态转移"以支撑长视频生成（研究代码，非产品） |
| ARIS-Movie-Director | https://github.com/wanshuiyin/ARIS-Movie-Director | ★84（fork 6） | 2026-12-01 | MIT | 模糊故事→跨模型交叉审计→图像化影片的长链路 Agent 编排 |
| cinecode | https://github.com/sarpstar/cinecode | ★3,506（fork 572） | 2026-12-08 | MIT | "用代码做影片"：AI 编码 agent 写脚本并构建成片，可作为视频模型路线之外的对照方案（**未读源码，路线细节未核实**） |

### 2.5 E 组：异步任务队列 + 多 Provider 适配层（对应 §10.2 模型适配层、R05）

| 项目 | 链接 | star | 最近提交 | 许可 | 核心能力（一句话） |
|---|---|---|---|---|---|
| ai-shortVideo-pipeline | https://github.com/myccarl/ai-shortVideo-pipeline | ★871（fork 182） | 2026-12-17 | MIT | FastAPI 编排 + Redis 队列 + worker + Java 网关多模型故障转移（Resilience4j 熔断）+ **Kling 2.5/3.0/4.0** + 按租户成本计量与限流 + 可插拔视觉后端与有序降级 + 统一安全下载 |
| LiteLLM | https://github.com/BerriAI/litellm | ★65,183（fork 14,153） | 2026-12-17 | NOASSERTION（核心为 MIT，需以仓库 LICENSE 为准） | LLM 侧"统一网关 + 成本追踪 + 预算 + 路由/降级"的成熟范式，是 Provider Adapter 设计的最佳参照（视频侧能力需自行确认） |
| jimeng-gateway | https://github.com/fran0220/jimeng-gateway | ★4 | 2026-04-24 | 无 | 即梦/Seedance 网关：会话池 + 异步任务队列 + 进度追踪（规模过小，仅作参考） |
| open-video-proxy | https://github.com/yutianxiao6/open-video-proxy | ★2 | 2026-07-24 | MIT | 自托管、可插拔的视频生成 Provider 网关 + 可视化控制台（雏形） |

---

## 3. 与计划书模块的对应关系

| 计划书模块 | 对应项目 | 可借鉴 / 可复用 |
|---|---|---|
| §3.2 Kling 官方 API / MCP 接入（R02） | ComfyUI-KLingAI-API、VibeFrame、genmedia-mcp | 借鉴"鉴权 + 异步任务 + 轮询/回调 + 失败重试"的接口封装形态；VibeFrame 的"Kling 任务台账"字段可直接抄作业。**无现成官方 SDK，需自研 Adapter** |
| §4 Agent Team 组织与协作（R07） | Vibefilming、drama-skills、Open-AI-Micro-Drama-Generator | Vibefilming 的"9 Skill + 总控 Skill + 阶段编排/恢复"是最贴近的职责划分样本；Micro-Drama 的四 Agent 串联 + job API 是最贴近的交付形态。**但两者都不含"成本审批 Agent"和"知识库管理员"** |
| §5 标准工作流（需求→分镜→提示词→预算→生成→质检→归档） | ArcReel、ai-shortVideo-pipeline、drama-skills | ArcReel 的"生成前费用预估 + 生成后实际用量"直接对应 §5 的预算环节；drama-skills 的"整批预览清单 + 明确确认后再批量调用"对应付费门禁 |
| §6 提示词结构（Subject/Environment/Action/Camera/Style/Consistency/Audio/Constraints） | visual-skills、muse-video-prompt-skill、muse-video-skill | 三家都有成熟的多段式模板与"字段缺失即报错"的门禁实现，可作为 R03 的交叉比对样本（注意：均为 C 级证据，属创作者经验） |
| §6.2 精简原则、参数与提示词分离 | drama-skills、muse-video-skill | drama-skills 明确"密钥/参数不写进文档、平台不绑定"；muse-video-skill 做"通用 IR × 模型适配器"编译，避免在提示词里堆参数 |
| §7 R09 公开案例库（结构化记录 + 证据分级） | 无直接对应 | **只有 muse-video-skill 的"案例卡"和 muse-video-prompt-skill 的 `references/cases/` 有雏形**，但都没有 evidence_level、source_url 校验、`creator_claims` 与 `observed_result` 分离。这是计划书的原创空间 |
| §8 Skills 规范（SKILL.md + references/templates/scripts/tests） | drama-skills、Vibefilming、visual-skills、bang-film | 四者均采用"SKILL.md + references + scripts"结构；drama-skills 配有 CI 与跨文档检查脚本（是否含完整 `tests/` 目录未逐一核实），可作为 R08 的行业基线 |
| §9 质量维度与审核 | drama-skills（`short-drama-review`、跨文档检查）、Vibefilming（`skill_review`）、visual-skills（六点出稿检查） | 可提取"缺陷分类 → 根因 → 最小修复"的三段式审核模板；均未做"成片自动质量评分" |
| §9.2/9.3 成本控制与审批 | VibeFrame（硬成本上限 + 调用台账）、ai-shortVideo-pipeline（AOP 计量 + 租户限额）、ArcReel（预估/实际） | 三者的成本模型可组合成 R05 的实现基线：报价 → 上限 → 记账 → 归因 |
| §10.2 技术架构（Provider Adapter / 异步任务 / 存储） | ai-shortVideo-pipeline（FastAPI + Redis + Java 网关）、AICON（PG/Redis/MinIO）、Jellyfish（React + FastAPI） | ai-shortVideo-pipeline 的"可插拔视觉后端 + 有序降级 + 统一 safe_download"几乎就是我们要的适配层；AICON 的存储组合可直接照搬 |
| §10.2 前端工作台（创作中心/提示词工作室/分镜工作室/素材库） | Jellyfish（分镜画布）、Toonflow（无限画布 + 编辑器）、ArcReel（全流程工作台） | Jellyfish 的画布交互与 MCP 暴露方式是最省事的起点；Toonflow 的 3D 白模预演属超出 MVP 范围的能力 |
| §11 阶段五（多模型、失败诊断、策略推荐） | muse-video-skill（多模型编译矩阵）、LiteLLM（路由/降级范式）、ai-shortVideo-pipeline（熔断降级） | 多模型切换"不改业务流程"的写法已有成熟样本 |

---

## 4. 明确结论：能否直接作为基础二次开发？

### 4.1 结论

**没有可以"直接拿来改个名字就上线"的项目，但存在可以"作为技术骨架二次开发"的项目。** 差别在于：所有候选项目都是"从剧本/想法到成片"的生成流水线，而计划书的核心资产是**研究与方法论沉淀层**（案例库、证据分级、Skill 治理、成本审批），这一层在开源世界里是空白。

按"可作基础"的推荐顺序：

1. **`myccarl/ai-shortVideo-pipeline`（MIT，★871）— 后端首选**
   与 §10.2 架构同构度最高：FastAPI 编排 + Redis 队列 + worker + 多模型故障转移/熔断 + Kling 2.5/3.0/4.0 + 按租户计量限流 + 可插拔视觉后端。MIT 许可允许闭源商用改造。
   *差距*：无案例知识库、无 Skill 体系、无证据分级；前端是 Vue 工作台而非分镜工作室；偏"批量生成"而非"研究驱动"。

2. **`Forget-C/Jellyfish`（Apache-2.0，★7,694）— 前端/工作台首选**
   React + FastAPI，剧本拆场 → 分镜画布 → 候选帧对比 → 图生视频，且把画布能力通过 MCP 暴露给外部 Agent。许可宽松、结构清晰。
   *差距*：以"帧/图"为中心，视频生成能力较薄；无成本模块；无知识库。

3. **`ArcReel/ArcReel`（AGPL-3.0，★7,629）— 功能最贴近，但许可受限**
   角色/场景/道具资产、跨镜一致性、多供应商按项目配置、生成前费用预估与调用后用量、剪映草稿导出——几乎是计划书阶段四的成品。
   *硬约束*：AGPL-3.0 + NOTICE 附加条款，闭源商用/白标需联系作者另行授权。**若坚持自建闭源 Web 平台，只能读代码学设计，不能直接改。**
   *差距*：无案例研究/知识库；无 Skill 治理。

4. **`HBAI-Ltd/Toonflow-app`（MIT，★24,687）— 社区最大，但耦合最重**
   MIT 许可最友好、迭代最活跃，含 3D 白模预演、插件市场、MCP/A2A。但它是"短剧工业化生产"导向的重型桌面+Docker 应用，3D 预演等能力远超 MVP 需要，剥离成本高。
   *差距*：无 Kling 专项适配说明（README 只提"在线供应商/第三方 API/ComfyUI"）；无研究层。

5. **`zenstory-ai/drama-skills` / `wangzai-double-milk/Vibefilming`（MIT）— 不作平台基础，作 Skill 层蓝本**
   这两者不是"平台"，但它们的 Skill 划分、门禁设计（生成前确认）、跨文档一致性检查脚本，是 R08 与阶段三最值得逐条对照的样本。可直接借鉴结构，按 §2.4 要求重写内容（避免照搬创作者原创长提示词）。

### 4.2 主要差距清单（我们必须在自研部分补齐）

| 差距 | 说明 | 归属 |
|---|---|---|
| Kling 官方 API 适配层 | 无官方开源 SDK；现有均为 ComfyUI 节点或逆向/第三方封装 | 阶段四 |
| Kling 4.5 专项目标能力 | 公开项目多覆盖 2.5–4.0；4.5 仅占位仓库 | R02 / 阶段一 |
| 证据分级案例库 | 所有项目均无 `evidence_level`、来源核验、`creator_claims` 与观察结果分离 | R09（核心壁垒） |
| 知识回流与 Skill 版本化 | 无项目把"研究结论 → Skill 更新 → 任务可复现"打通 | 阶段三/五 |
| 付费审批门禁 | 只有"成本上限"和"批量预览确认"，没有"预算审批 + 自动重试默认关闭"的制度化实现 | 阶段四 |
| 中文研究语料与 B 站/抖音/Reddit 来源管理 | 无 | R09 |

---

## 5. 可借鉴的具体做法（按模块摘录）

1. **需求结构化的落地样本**：`muse-video-skill` 把"创意"编译成"通用 IR + 模型适配器"，本质就是 §5.3 的 `video_requirement` 字段再往下编一层；`drama-skills` 用五份 Markdown（剧本/视觉设定/分镜/图片提示词/视频提示词）+ 一份剪辑单承载全部状态，比数据库更轻，适合阶段一的 TRAE 环境。
2. **一致性控制**：`drama-skills` 的"连戏锁 + 锁定词"（把跨镜不变的造型写成可原样贴入的固定短语）与 `LocalMiniDrama` 的"角色管理页 + 四宫格角色参考"，是两种不同成本的一致性方案，可分别对应 R03 的 Consistency 模块与 §6.3 第 6 项。
3. **镜头语言**：`visual-skills` 的 14 字段分镜表（景别/构图/机位/运动理由/视线/时长/切点/声音/光线…）与 `Seedance2-Storyboard-Generator` 的运镜关键词表、时间轴提示词格式，可直接作为 R04 的术语库骨架。
4. **生成后核验**：`muse-video-prompt-skill` 的"每次生成后自动抽帧，逐条比对命中与漂移"，是 §9.1 质量维度里最容易自动化的一环（帧级证据，而非主观打分）。
5. **成本台账**：`VibeFrame` 记录"提示词、按哈希的文件、Provider 任务号、花费及其来源"，正好满足 §10.3"任务、提示词、参数、素材和费用可追溯关联"的要求。
6. **Provider 降级**：`ai-shortVideo-pipeline` 的"按配置选图像/视频后端 + 有序 fallback + 熔断"，是 §10.3"多模型切换不需重写业务流程"的现成实现。

---

## 6. 数据质量提示（重要）

### 6.1 疑似推广 / star 异常仓库，不建议作为技术依赖

| 项目 | 现象 |
|---|---|
| https://github.com/fujc683/ai-video-api-gateway | ★431 但 **fork = 0**；创建与最后提交同为 2026-11-16（单日）；许可 NOASSERTION；README 顶部为 APIMart 联盟链接，正文以"一个端点调用所有视频模型"的营销文案为主 |
| https://github.com/fujc683/seedance-2-5-flash-alternatives | ★442、fork 0、2026-11-16 单日提交、NOASSERTION，同一作者同一模式 |
| https://github.com/apimartw8778rlcn/kling-v3-api-sdk-python | ★63、fork 0，实为"一个 Key 调 307 个模型"的中转站推广页，非 SDK |

> 判断依据：star 与 fork 比值异常、创建即峰值、README 主体为推广/价格表、无实质代码目录。此类仓库的 star 数不能作为"社区认可"的证据。

### 6.2 Kling 4.5 专项仓库现状

| 项目 | star | 创建 | 许可 | 说明 |
|---|---|---|---|---|
| https://github.com/Anil-matcha/Kling-4.5-API | ★1 | 2026-12-11 | MIT | README 自述"Kling 4.5 处于早期访问"的 Python 客户端与示例 |
| https://github.com/Anil-matcha/kling-4.5-comfyui | ★1 | 2026-12-11 | MIT | ComfyUI 节点，自述"目前实际跑的是 Kling 4.0" |
| https://github.com/kling-4-5/kling-4-5-free-ai-desktop | ★1 | 2026-12-15 | MIT | 自述为 4.5 Preview 的镜头规划器与提示词校验器 |

三者均为近期占位性质，**未验证其代码可用性与是否真正调用 4.5 接口**。结论：Kling 4.5 的公开工程实践尚未形成，计划书以 4.5 为研究对象属于"提前布局"，首阶段只能依赖官方文档与创作者案例，无法依赖开源实现。

### 6.3 无许可证（All rights reserved）项目，法律上不可复用

以下项目功能相关但**未声明任何许可**，只能阅读学习，不能复制代码：
`Anil-matcha/Open-AI-Micro-Drama-Generator`、`liangdabiao/Seedance2-Storyboard-Generator`、`TechWithTy/kling`、`KlingAIResearch/ComfyUI-KLingAI-API`、`shiz81463/your-best-AIGC-end-to-end-Director`。

### 6.4 许可选择对产品形态的影响

- **MIT / Apache-2.0**（Toonflow、Jellyfish、ai-shortVideo-pipeline、Pixelle-Video、AICON、LocalMiniDrama、drama-skills、Vibefilming）：可闭源商用。
- **AGPL-3.0**（ArcReel）：若以网络服务形式提供，需向使用者提供修改后的源码；闭源商用/白标需另行授权。
- **GPL-3.0**（ComfyUI、awesome-image-video-prompts、klingCreator）：衍生作品需 GPL 化。若把 ComfyUI 作为**独立进程/服务**通过 API 调用而非链接其代码，通常可规避传染，但需法务确认。
- **CC-BY / CC0**（visual-skills、awesome-short-drama-skills）：适合借鉴文案与结构，需署名（CC-BY）。

---

## 7. 建议的下一步（最小成本验证路径）

1. **不急于选型，先做 3 天对照阅读**：`drama-skills`（Skill 粒度与门禁）→ `Vibefilming`（总控 + 9 Skill 编排）→ `muse-video-skill`（IR × 模型适配器）。这三者决定了我们 §8 的 Skill 规范长什么样，且都是 MIT，可安全借鉴结构。
2. **架构评审用 `ai-shortVideo-pipeline` 做基线对照**：只读，不 fork。把它的"Provider 接口 + 队列状态机 + 计量点"三处画成图，与 §10.2 逐项比对，产出 R10 的架构决策记录（ADR）。
3. **明确排除**：ArcReel 若不能接受 AGPL，只作为功能清单来源；Toonflow 只作为交互参考；所有 §6.1 仓库不进入候选池。
4. **在 R09 里补一节"同类项目对照"**：把本报告的 §3 映射表作为 R09 的方法论输入之一，并标注证据等级为 **B（多来源一致的工程实践）** 或 **C（单项目自述）**，避免把 README 主张当成已验证结论。
5. **Kling 4.5 的能力边界**以官方文档为唯一 A 级来源；开源仓库中的 4.5 说法一律按 C/D 级处理。

---

## 8. 未核实 / 需人工确认项

| 项 | 状态 |
|---|---|
| Kling 官方是否在 GitHub 之外发布 SDK/MCP | **未核实**。GitHub 未检索到官方仓库；需查 kling.ai/dev 与 kling.ai/app/mcp/guide 原文 |
| `KlingAIResearch` 是否为 Kling 官方组织 | **未核实**（该账号下有 ATR、AvatarForcing、DecMem、DeScore 等研究仓库，命名与发布节奏符合官方研究团队特征，但无官方声明可证） |
| 各项目是否真正支持 Kling 4.5（而非 4.0/3.0） | **未核实**。README 提及的版本多为 2.5/3.0/4.0 Flash |
| `hyperframes`、`Pixelle-Video` 的内部架构 | **未读源码**，仅据 README 与仓库元信息描述 |
| star 数 | 2026-12-17 快照，会变动 |
| `Anil-matcha` 系列仓库是否为同一主体的矩阵化推广 | **可疑但未确证**（多个仓库共享同一命名风格与 API 中转推广链接） |

---

## 附录：本报告引用的全部仓库链接

平台/工作台：https://github.com/HBAI-Ltd/Toonflow-app · https://github.com/heygen-com/hyperframes · https://github.com/ArcReel/ArcReel · https://github.com/Forget-C/Jellyfish · https://github.com/ATH-MaaS/Pixelle-Video · https://github.com/869413421/ai-moive-studio · https://github.com/xuanyustudio/LocalMiniDrama · https://github.com/Comfy-Org/ComfyUI

Kling 接入：https://github.com/KlingAIResearch/ComfyUI-KLingAI-API · https://github.com/vericontext/vibeframe · https://github.com/Hikhakk/genmedia-mcp · https://github.com/yihong0618/klingCreator · https://github.com/TechWithTy/kling

提示词/分镜：https://github.com/zenstory-ai/drama-skills · https://github.com/UnderleveledBuilder/awesome-short-drama-skills · https://github.com/ai-boost/awesome-image-video-prompts · https://github.com/liangdabiao/Seedance2-Storyboard-Generator · https://github.com/ZeroLu/awesome-seedance · https://github.com/smixs/visual-skills · https://github.com/OSideMedia/higgsfield-ai-prompt-skill · https://github.com/masonmosen/muse-video-prompt-skill · https://github.com/LuoJiangYong/muse-video-skill · https://github.com/bangtutorial/bang-film

多 Agent：https://github.com/Anil-matcha/Open-AI-Micro-Drama-Generator · https://github.com/wangzai-double-milk/Vibefilming · https://github.com/ghost233lism/StateWeaver · https://github.com/wanshuiyin/ARIS-Movie-Director · https://github.com/sarpstar/cinecode

队列/Provider：https://github.com/myccarl/ai-shortVideo-pipeline · https://github.com/BerriAI/litellm · https://github.com/fran0220/jimeng-gateway · https://github.com/yutianxiao6/open-video-proxy

排除项：https://github.com/fujc683/ai-video-api-gateway · https://github.com/fujc683/seedance-2-5-flash-alternatives · https://github.com/apimartw8778rlcn/kling-v3-api-sdk-python
