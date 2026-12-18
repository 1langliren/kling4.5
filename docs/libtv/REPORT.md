# LibTV `/show` 调研报告：能否作为「AI 视频生成过程」资料源

调研时间：2026-12-18　目标站点：<https://www.libtv.com/show>　采集环境：无登录态、公网直连

## 0. 结论速览

| 问题 | 结论 |
| --- | --- |
| 站点定位 | Liblib AI 旗下视频产品 **LibTV** 的作品广场（「创作精选」），展示社区作品成片 + **可交互的只读创作画布**，不是教程站 |
| 内容形态 | 成片视频卡片 → 点「查看创作过程」→ 进入 `/creation/process?id=<uuid>` 只读节点画布：分镜首尾帧、视频生成节点、图片/音频节点及连线 |
| 是否需登录/付费 | 浏览列表、进只读画布**匿名可用**（实测）；「复制项目」（remix）、点赞等需登录；生成消耗积分/会员 |
| 渲染方式 | 纯 CSR。`/show`、`/detail/<uuid>` 的 HTML 都是 Next.js App Router 的空壳（`<title>LibTV - 专业视频创作工具</title>`，无作品内容/OG 卡），数据全部来自 `api.liblib.tv` 的 JSON 接口 |
| 关键接口 | 作品流 `POST /api/community/project/template/feed/stream`；详情 `GET /api/community/project/template/detail?projectTemplateUuid=<uuid>`；标签 `POST /api/community/tag/list` |
| 最有价值的发现 | 详情接口直接返回 `snapshotData`——**整张画布 JSON**，逐节点含 `prompt`、`model`、`settings(duration/resolution/ratio)`、参考素材节点、产出 mp4 地址。等于把「提示词 + 参数 + 成片」一次性给全 |
| Kling 4.5 覆盖 | 有真实案例。`model = kling-v4-5`，`model_name = 可灵 4.5`，标签 9006「可灵·疯狂动漫挑战赛」下密集出现 |
| 合规边界 | `www.libtv.com/robots.txt` 含 `Disallow: /api/`；作品版权属作者。接口无签名/无 Cookie，但**不代表允许批量抓取**。建议小样本、低速率、仅内部方法研究，规模化前先取得授权 |

## 1. 站点定位与页面结构

![show 列表页](./assets/show_list.png)

- 顶部为促销横幅（Kling 4.5 首发 ¥0.07/秒起、HappyWan、SD 2.5 Flash 报价），说明 LibTV 是**聚合多家视频模型**的商业创作平台，而非单一模型官网。
- 左侧导航：创作 / 项目 / 资产 / 3D-BOX / 插件 / 社区 / 学院（名导亲授）/ 创作精选 / 创作者挑战赛 / 模型竞技场。
- 分类 tab（来自 `tag/list`，`groupCode=web_tvshow_tag`）：全部、🔥全网爆款(1900)、可灵·疯狂动漫挑战赛(9006)、精选画布(1000)、商业广告(1100)、教学教程(1950)、专业影视(1200)、动漫游戏(1300)、教育生活(1500)、海南电影节独家AI单元(3067)、首届手机AI黑客松(8264)。
- 卡片：封面图 + 标题 + 作者 + 点赞数 + 「查看创作过程」按钮（DOM 里同时挂了 `preload="none"` 的 video，用于悬停预览）；无卡片级简介（简介在详情接口里）。
- 「查看创作过程」实测跳转 `/creation/process?id=<templateUuid>`，页面明确写 **「只读模式，如需创建请点击 复制项目」**；点击「复制项目」弹出登录框（微信/手机号/团队邮箱），未登录无法复制。

![Kling 作品只读画布](./assets/process_kling.png)

画布按语义分列：`首帧 / 尾帧 / 视频` 三列 + 配乐与海报设计分组，节点之间用连线表达「首帧 → 视频」「尾帧 → 视频」的依赖关系。这与我们要的「生成过程记录」几乎是同构的。

## 2. 数据来源与接口

### 2.1 架构判定

- HTML 只有壳：首屏 954 KB 里没有任何作品标题/卡片 DOM，仅 `self.__next_f.push` 的框架 payload。用 headless Chrome 跑完 JS 后 DOM 才出现作品（`--dump-dom` 结果 74 行可见文本）。
- 抓包确认全部数据来自 `api.liblib.tv`（另有 `api2.liblib.art` 的会员/活动等，与作品无关）。

### 2.2 公开接口清单

| 用途 | 方法与 URL | 请求体/参数 | 返回 |
| --- | --- | --- | --- |
| 作品流 | `POST https://api.liblib.tv/api/community/project/template/feed/stream` | `{"page":1,"pageSize":20,"tagId":9006}`（`tagId` 可选，`requestId` 可选，实测不传也行；`pageSize` 实测 100 可用） | `{code,msg,trace_id,data:{list:[...],total,hasMore}}`，`total` 是**本页条数**不是总量，翻页用 `hasMore` 判断 |
| 作品详情 | `GET https://api.liblib.tv/api/community/project/template/detail?projectTemplateUuid=<uuid>` | 无 | `{code,msg,trace_id,data:{detail:{...snapshotData...},recommendList:[]}}`，单条 0.2–1.7 MB |
| 标签 | `POST https://api.liblib.tv/api/community/tag/list` | `{"groupCode":"web_tvshow_tag"}` | 分类树 |

可直接复现：

```bash
curl -sS -X POST -H 'Content-Type: application/json' \
  -d '{"page":1,"pageSize":20,"tagId":9006}' \
  https://api.liblib.tv/api/community/project/template/feed/stream

curl -sS 'https://api.liblib.tv/api/community/project/template/detail?projectTemplateUuid=64a24b30f259454387de0dbbd33473cb'
```

### 2.3 反爬与限制（实测）

- 无签名、无时间戳、无 Cookie：去掉 `Origin`/`Referer` 仍返回 200。
- 响应头无 `Access-Control-Allow-Origin`（带外部 Origin 请求也不回），即**浏览器跨域直接调不通**，只能用服务端/脚本抓。
- 12 次连发请求全部 200，未触发 429/验证码；`Retry-After` 未出现。**但这只说明当前阈值宽松，不等于允许高频采集。**
- `robots.txt` 明确 `Disallow: /api/`、`/admin/`、`/login`、`/register`；`sitemap.xml` 收录 `/detail/<uuid>` 等（SEO 页，但仍是 SPA 壳，无 SSR 内容）。
- 媒体直链 `libtv-res.liblib.art` 匿名 200（例：3.7 MB mp4，`content-type: video/mp4`），无 referer 校验。
- 官方另有 Remote MCP `https://mcp.liblib.tv/mcp` 与 CLI（`libtv login`），定位是**帮你生成**，需账号授权，不提供作品过程检索。

## 3. 可用字段

### 3.1 作品流（feed）单条

`templateUuid`、`projectUuid`、`name`、`description`、`coverUrl`、`appCoverUrl`、`finalOutput`(mp4)、`mediaWidth`/`mediaHeight`、`durationMs`、`snapshotId`、`nickname`、`ownerUuid`、`avatar`、`followCount`、`authorVerified`、`likeCount`、`shareCount`、`favoriteCount`、`playCount`(仅详情)、`socialMediaUrl`/`socialLinks`、`tags[]`、`createAt`/`publishAt`/`updateAt`（中文字符串，如 `2026年12月16日 10:16`）、`isTop`、`score`、`contentType`、`recommendOtherRes.utLogMap`（站内推荐埋点，含 7 日点击/点赞）。

### 3.2 详情（detail）增量字段

`snapshotData`（画布 JSON 字符串，核心）、`snapshotId`、`playCount`、`viewCreationProcessCount`（查看创作过程次数）、`copyCanvasCount`（被复制次数）、`favoriteCount`、`socialLinks`、`auditStatus`、`creationSource`。

### 3.3 `snapshotData` 结构

```
{ "nodes":[{id,type,data,position,width,height,createdAtMs}], "edges":[{source,target,sourceHandle,targetHandle}], "savedAt": <ms> }
```

节点类型实测：`video`、`image`、`audio`、`group`、`script-v2`、`text`。

`video` 节点的 `data`：

| 字段 | 含义 / 实测值 |
| --- | --- |
| `params.prompt` | 完整提示词原文（中文长文本，含 `{{Mixed 1}}` 这类参考占位、时间轴分镜、负向约束） |
| `params.model` | 模型 id：`kling-v4-5`、`star-video2.5`、`star-video2.5-draft`、`happywan`、`magi-2`、`nebula-ultra`、`volcano-video-upscaler` |
| `params.modeType` | `frames2video`(首尾帧) / `text2video` / `mixed2video`(全能参考) |
| `params.settings` | `{duration: 5~45, resolution: "480p"/"1080p", ratio: "16:9", enableSound}` |
| `params.advancedSettings` | 多为 `{}`，偶有 `search_enabled`/`autoCompliance`；**未见 seed / negative_prompt / cfg** |
| `params.imageList/videoList/audioList` | 参考素材节点（含 `nodeId`、OSS url），配合 `imageListOrder`/`mixedListOrder` 还原 `{{Mixed n}}` 顺序 |
| `taskInfo.tracking.commonParams` | `model_name`（中文展示名，如「可灵 4.5」「Seedance 2.5（样片模式）」）、`function_name`（如「首尾帧」「全能参考」）、`resolution`、`node_uuid`、`project_uuid`、`billing_mode`、队列信息 |
| `taskInfo.taskId / submittedAtMs / status` | 任务号与提交时间；**无耗时、无失败原因、无重试历史** |
| `url` / `poster` | 该节点产出的 mp4 / 封面 |

`image` 节点同构（`prompt`、`model`：`doubao-seedream-5-5`/`mj-v8.2`/`lib-image-2`/`nebula-3`/`aurora-3-prime`，`settings` 含尺寸）；`audio` 节点含 `prompt`（台词 + 音色描述）、`model`（`seed-audio-1.5`/`ace-music`/`mureka-8`）；`script-v2` 节点的 `params.prompt` 是**完整剧本正文**（场次、台词、旁白）。

真实片段（`kling-v4-5`，节选自《别打喷嚏！》）：

```json
{
  "model": "kling-v4-5", "modeType": "frames2video", "count": 1,
  "settings": {"duration": 8, "resolution": "480p"},
  "advancedSettings": {},
  "prompt": "The first frame is a visual reference board only. Hold it still for 1 second. ... 1.0–2.0s Frontal tight shot of the oil portrait ..."
}
```

`taskInfo.tracking.commonParams.model_name` = `"可灵 4.5"`，`function_name` = `"首尾帧"`。

## 4. 样本采集结果

已采 **8 条**作品（7 位作者，含 5 条可灵挑战赛 + 3 条商业广告），原始响应 11 个文件 / 1.9 MB，共 **81 个视频节点、59 个带提示词**（提示词长度中位数 1218 字符，最长 15856），其中 **31 个 `kling-v4-5` 节点**。

| 作品 | 作者 | 节点数 | 视频节点 | 模型（含节点数） | 时长 |
| --- | --- | --- | --- | --- | --- |
| 影子英雄的一天 | 迈克的AiGC世界 | 22 | 5 | kling-v4-5×5, mj-v8.2×10, seedream-5.5×2 | 90.1 s |
| 《合格品 Q.C. PASS》 | Marvensh | 25 | 7 | kling-v4-5×6, seedream-5.5×11, mj-v8.2×7, star-video2.5×1 | 64.0 s |
| 《别打喷嚏！》DON'T SNEEZE! | Bon | 36 | 14 | kling-v4-5×12, ace-music×2, upscaler×1 | 87.1 s |
| 草稿本 | Bon | 23 | 5 | kling-v4-5×4, seedream-5.5×4 | 45.4 s |
| 《脱胎》｜泥胎之躯，也敢撼神。 | 酒馆不打烊 | 52 | 2 | kling-v4-5×2, seedream-5.5×18, nebula-3×11 | 45.0 s |
| 《那个夏天，还差半张》 | 萌面虾仁 | 27 | 8 | seedream-5.5×11, happywan×8, mj-v8.2×4 | 132.0 s |
| 《听见自己的节奏》蓝牙耳机 TVC | 甲方快乐师 | 138 | 37 | nebula-ultra×39, seedream-5.5×26, magi-2×17 | 151.5 s |
| 《THE RACING MIND》 | 环屿AI | 27 | 3 | kling-v4-5×2, aurora-3-prime×1, happywan×1 | 60.0 s |

`kling-v4-5` 节点的参数分布：`frames2video` 25 / `text2video` 2 / 无模式 4（这 4 个是「正片 1080P」类的收尾/放大节点，无提示词）；分辨率 1080p 17、480p 14；时长 5–45 s，其中 24 s×5、8 s×4、13 s×3 最常见。

## 5. 采集脚本

脚本：[collect_libtv_show.py](file:///workspace/libtv_research/collect_libtv_show.py)（仅标准库，无第三方依赖）

```bash
# 按标签采 5 条可灵挑战赛作品
python3 collect_libtv_show.py --tag-id 9006 --page-size 20 --limit 5 --out ./data

# 直接采指定作品
python3 collect_libtv_show.py --template-uuid 64a24b30f259454387de0dbbd33473cb --out ./data
```

- 默认 1.5 s/请求（`--delay` 可调）、指数退避重试、`--skip-existing` 断点续采。
- 输出：`data/raw/` 保存**原始响应**（feed 页、每个 detail、tags），`data/records.jsonl` 保存归一化记录（作品元信息 + 作者 + 时间 + 媒体 + 互动 + 标签 + 模型汇总 + 逐节点 `video_nodes/image_nodes/audio_nodes/script_nodes` + 连线 `graph.edges`）。
- 只读公开接口，不带 Cookie、不模拟登录、不触碰付费与 remix 流程。

## 6. 与「生成过程记录」需求的匹配度

| 需求 | 可得性 | 说明 |
| --- | --- | --- |
| 提示词原文 | ★★★★★ | 逐节点原文，含参考占位符与时间轴，可直接做方法抽样 |
| 模型与版本 | ★★★★★ | `model` id + `model_name` 中文名双轨，可精确到 `kling-v4-5` |
| 关键参数（时长/分辨率/比例/模式） | ★★★★☆ | `settings` + `modeType` 齐全 |
| 参考素材与依赖关系 | ★★★★★ | `imageList/videoList/audioList` + `edges`，能还原「首尾帧 → 视频」链路 |
| 成片 | ★★★★★ | 每节点 mp4 直链 + 作品级 `finalOutput` + 分辨率/时长 |
| 发布时间与互动 | ★★★☆☆ | 时间只有中文字符串（需解析），互动为公开计数（播放/赞/收藏/转发/查看过程/被复制） |
| 生成耗时 / 失败与重试 | ★☆☆☆☆ | `taskInfo` 只有 `taskId`、`submittedAtMs`、`status`，无耗时、无失败原因 |
| 迭代历史（同一节点多版本） | ★☆☆☆☆ | `nodeHistory` 只保留 `currentVersionId` 与 `count=1`，历史版本被裁掉——**只能看到作者最终采用的那一版**，看不到试错轨迹 |
| 随机种子 / 负向提示词 | ★☆☆☆☆ | 未见 `seed`/`negative_prompt`/`cfg` 字段 |

结论：**它给的是「成功样本的完整输入-输出对」，不是「完整生成过程日志」**。对「凝练提示词方法」价值极高（真实、有参数、有成片可核对）；对「分析失败与调参路径」帮助有限。建议定位为「高质量成功案例库」，而不是「过程遥测」。

另有两个注意点：一是 24 s / 45 s 这类时长是画布上记录的参数值，我未核对平台/官方 API 的真实单次上限（提示词本身写了「24 秒多镜头」），暂按「平台可能内部拼接」存疑；二是同一 `kling-v4-5` id 也会出现在「正片 1080P」类收尾节点上（无提示词），做统计时需要按 `modeType/prompt` 过滤。

## 7. 接入素材中控的建议

1. **分层落库**
   - 原始层：`raw/detail_<uuid>.json` 原样保存（含 `snapshotData` 全量），按 `snapshot_id` 版本化，便于回放与追溯；
   - 规范层：`records.jsonl` 一条作品一行，`template_uuid + snapshot_id` 作幂等键，`snapshot_saved_at_ms` 判定是否有更新；
   - 特征层：把 `video_nodes` 展开成「镜头级样本表」（一行一个生成节点），字段：`prompt`、`model_family/model_id/model_version`、`mode_type`、`duration`、`resolution`、`ratio`、`ref_count`、`output_url`、`author`、`publish_at`、`like/play`。
2. **增量策略**：按 `tagId` 拉（9006 可灵挑战赛优先，其次 1000 精选画布、1200 专业影视），每日 1–2 页，`--skip-existing` 去重；不追全量。
3. **筛选优先序**：`copyCanvasCount`（被同行复制的次数）> `viewCreationProcessCount` > 点赞/播放——前两者更能反映「方法值得学」。
4. **提示词结构化**：这套提示词普遍是「参考素材职责 + 统一摄影/声音 + 时间轴分镜 + 必须避免」的四段式，可直接切成方法论文档的模板骨架；`{{Mixed n}}` 与 `mixedListOrder` 一一对应，可还原「哪张参考图负责哪个角色」。
5. **合规**：仅内部研究，不二次分发作品视频；对外引用需署名作者与原链接；`robots.txt` 禁 `/api/`，请把采集频率压到最低，并在正式规模化前联系 LibTV 商务/走官方合作（官方 MCP 目前只覆盖「生成」，不覆盖「过程检索」）。

## 8. 未验证 / 存疑项

- 未登录状态下画布可读，但**登录后是否可见额外字段**（如历史版本、seed）未验证。
- 24 s / 45 s 时长是否为平台多段拼接，未核对官方模型能力上限。
- 未做长期稳定性与风控测试（仅 12 次连发 + 8 条详情），不同出口 IP/地域的限流阈值未知。
- `/detail/<uuid>` SEO 页无 SSR 内容，搜索引擎可索引性依赖 JS 渲染，本项目未验证其索引状态。

## 交付物

- 报告：[REPORT.md](computer:///workspace/libtv_research/REPORT.md)
- 采集脚本：[collect_libtv_show.py](file:///workspace/libtv_research/collect_libtv_show.py)
- 归一化样本：[records.jsonl](computer:///workspace/libtv_research/data/records.jsonl)
- 原始响应（8 条详情 + 2 页 feed + 标签）：[tags.json](computer:///workspace/libtv_research/data/raw/tags.json) 等同目录 `data/raw/`
- 截图：[列表页](computer:///workspace/libtv_research/assets/show_list.png)、[可灵作品只读画布](computer:///workspace/libtv_research/assets/process_kling.png)
