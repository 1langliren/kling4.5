# 「可灵·疯狂动漫挑战赛」（LibTV）抓取汇总

采集时间：2026-12-18　站点：<https://www.libtv.com>　采集态：无登录、只读公开接口、1.2 s/请求

## 1. 赛事确认

| 项 | 内容 |
| --- | --- |
| 官方活动页 | <https://www.libtv.com/activity/82>（公开可访问，无需登录） |
| 名称 | LibTV × Kling AI 4.5 Preview｜疯狂动漫创作挑战赛 |
| 活动时间 | 投稿 2026.12.16–12.20，评选 12.21–12.23，公示 12.24–12.30（页面原文） |
| 标签 | **tagId 9006 / code `t9006` / tagType 5 / activityId 82**，来自 `POST /api/community/tag/list`（`groupCode=web_tvshow_tag`），与截图中的 tab 完全对应 |
| 站内入口 | `/show` → 分类 tab「可灵·疯狂动漫挑战赛」；每个作品 `https://www.libtv.com/detail/<uuid>`、只读画布 `/creation/process?id=<uuid>` |
| 数据为何公开 | 活动规则明确要求参赛者「勾选公开画布，保留完整提示词及必要参数，确保画布清晰、具备复用价值」，所以该标签下的画布天然带 prompt 与参数 |

补充：站点 `sitemap.xml` 里的 `/events/anime-contest`、`/events/director-challenge`、`/community` 三个入口现在都是 **404**（sitemap 过期），活动页实际路由是 `/activity` 与 `/activity/82`。

## 2. 抓取结果

命令：

```bash
python3 collect_libtv_show.py --tag-id 9006 --pages 3 --page-size 50 --limit 130 \
  --out ./data/challenge_9006 --delay 1.2
```

分页实测：`pageSize=50` 时 page1=50、page2=49、page3=20，`hasMore=false`，去重后 **119 条**（该标签当前全量）；119 次详情请求 + 3 次翻页，按 1.2 s 间隔约 5 分钟完成。

| 指标 | 数值 |
| --- | --- |
| 作品数 | **119**（全量，含早期样本中的 5 条） |
| 作者数 | **104** |
| 视频节点总数 | 1079 |
| `kling-v4-5` 节点 | **585**（其中带提示词 **486**，占 83%；另有 99 个是「正片 1080P」类收尾/放大节点，无提示词） |
| 带提示词的视频节点（全模型） | 780 |
| 提示词长度（kling-v4-5） | 中位 2675 字符，均值 3398，最长 15856，最短 15 |
| 含「kling4.5 + 提示词」的作品 | 112 / 119 |
| 参数分布（kling-v4-5） | 模式：frames2video 384 / text2video 110 / 无模式 91；分辨率：480p 325 / 1080p 260；比例：多数未记录（首尾帧继承画面），16:9 98、21:9 8、9:16 3、3:4 1 |
| 时长分布 | 45 s 249 个（最常见）、30 s 47、8 s 25、15 s 23、10 s 20……最短 3 s；提示词里常直接写「45 秒、20 个分镜」 |
| 互动合计 | 播放 5846、赞 239、被复制 495；55 条作品点赞为 0；播放中位数仅 19 |
| 发布时间 | 2026-12-15 15:43 ~ 2026-12-18 09:53（全部在活动期内） |
| 原始存档 | `data/challenge_9006/raw/` 共 123 个文件、14.5 MB（119 条详情 + 3 页 feed + tags） |

注：feed 是推荐排序，同一 tag 两次请求的首页顺序并不完全一致（实测两次 page1 首条不同）。因此 119 是**本次翻页窗口内的去重结果**，不是站点意义上的严格总数；要继续扩大样本，可多轮翻页取并集（脚本已按 uuid 去重）。

数据缺口如实记录：1 条作品是纯图片画布（2 个 image 节点、无视频节点，图片也没写提示词），1 条作品仅 1 个无提示词的视频节点，因此「无提示词作品」2 条；与全站一致，`nodeHistory` 只保留最终版本，没有 seed/负向提示词/耗时。

## 3. 代表性样本

按「被复制次数 / 播放量 / 结构完整度」挑选：

| 作品 | 作者 | kling-v4-5 节点（带提示词） | 时长 | 赞 / 播放 / 复制 | 只读画布 |
| --- | --- | --- | --- | --- | --- |
| Kling4.5战斗动漫测试 | Simon | 18（18） | 18 s | 24 / 381 / **76** | [打开](https://www.libtv.com/creation/process?id=c6208d951ad2444286d9c857c85d9d49) |
| 请勿换台 | 叁叁贰 | 15（13） | 88 s | 15 / **853** / 22 | [打开](https://www.libtv.com/creation/process?id=d0e5de6cceda488699fda966480090fe) |
| 全勤奖 | Walli | 11（11） | 68 s | 8 / 118 / 22 | [打开](https://www.libtv.com/creation/process?id=a7d8ae85b5d241088338263dff68c09d) |
| Cold Blood MV | 木子Henry | 29（21） | 270 s | 9 / 152 / 9 | [打开](https://www.libtv.com/creation/process?id=679e0f194acf4b5eade9bd5dc2e5d985) |
| 影子英雄的一天 | 迈克的AiGC世界 | 5（5） | 90 s | 23 / 349 / 15 | [打开](https://www.libtv.com/creation/process?id=64a24b30f259454387de0dbbd33473cb) |
| 《别打喷嚏！》DON'T SNEEZE! | Bon | 12（11） | 87 s | 12 / 181 / 8 | [打开](https://www.libtv.com/creation/process?id=6d139e5da2df40e99e689bb929d95006) |

注：互动列取 `like` / `play` / `copy_canvas`（被复制画布次数），与 `view_creation_process`（查看创作过程次数）不同，后者通常更高（如「Kling4.5战斗动漫测试」查看过程 347 次）。

这些样本的共同结构：`首帧/尾帧 → 视频` 的 frames2video 链 + 统一美术/摄影描述 + 时间轴分镜 + 「必须避免」清单，可直接作为方法论文档的模板。

## 4. 卡点与公开入口

- **不需要登录**：列表、活动页、每条作品的只读画布都能匿名打开；本轮 119 条全部成功取到 `snapshotData`，无一条要求登录。
- **需要登录**：画布右上「复制项目」（remix）、点赞/收藏；**未绕过**，也未触碰任何付费/积分内容。
- **公开入口**（按可用性排序）：① 活动页 <https://www.libtv.com/activity/82>；② 作品广场 <https://www.libtv.com/show> 选「可灵·疯狂动漫挑战赛」tab；③ 单作品 <https://www.libtv.com/detail/><uuid>；④ 只读画布 `/creation/process?id=<uuid>`。
- **合规提醒**：`robots.txt` 仍为 `Disallow: /api/`；活动规则只授权 LibTV 展示与宣传，未授权第三方转载。这批数据建议仅内部分析，引用需署名作者并附原链接。

## 5. 交付物

- 数据：[records.jsonl](computer:///workspace/libtv_research/data/challenge_9006/records.jsonl)（119 行，字段结构完全沿用主 `records.jsonl`）
- 原始响应：[raw/](computer:///workspace/libtv_research/data/challenge_9006/raw)（123 个 JSON，14.5 MB；含 3 页 feed 与 tags，便于核对分页与去重）
- 活动页截图：[challenge_detail.png](computer:///workspace/libtv_research/assets/challenge_detail.png)、[挑战赛 tab 列表](computer:///workspace/libtv_research/assets/challenge_9006_tab.png)
- 采集脚本（本次未改抓取逻辑，仅补 uuid 去重）：[collect_libtv_show.py](file:///workspace/libtv_research/collect_libtv_show.py)
