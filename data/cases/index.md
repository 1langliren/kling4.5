# R09 案例索引（Case Index）

> 统计口径：共 32 条案例，全部经 WebFetch 打开原页面核实元数据；`accessed_at` 统一为 2026-12-17。

> 字段定义见 `docs/R09-public-case-research.md` 第 2 节；完整记录见 `knowledge-base/cases/cases.jsonl`。

> `research_themes` 是本次为满足「按主题分类」而增加的扩展字段，不属于计划书 7.1 的原始字段。


## 1. 全部案例

| case_id | 标题 | 来源平台 | 发布时间 | 模型版本 | 证据 | 主题 | 主要 Skill |
|---|---|---|---|---|---|---|---|
| [C01](https://kling.ai/document-api/guides/capability-map/video.md) | Kling 视频能力对照表（Video Capability Map，官方 API 文档） | Kling 官方 | 2026-10-20（页面标注 Updated At） | Kling 4.5 Preview / 4.0 / 4.0 Flash / 3.0 / 3.0 Turbo / 3.0 Omni / O1 / 2.6 / 2.5 Turbo | A | 文生视频与图生视频；首帧/尾帧与参考素材；主体与场景一致性 | kling-parameter-optimizer、video-requirements-analysis |
| [C02](https://kling.ai/document-api/api/usage-guide/kling-4-0-prompt-guide.md) | Kling 4.0 Video Prompt Guide（官方提示词示例集） | Kling 官方 | unknown（文档页未标注发布日期，随 4.0 文档发布） | Kling 4.0 | A | 提示词结构和精简方法；多镜头分镜和时间线；专业运镜和镜头移动；首帧/尾帧与参考素材 | kling-prompt-engineering、video-storyboard-planning |
| [C03](https://kling.ai/document-api/api/video/4-5-preview/draft-to-video.md) | Kling 4.5 Preview Draft to Video（官方草稿转正式片 API） | Kling 官方 | unknown（随 4.5 Preview 文档发布，页面未标注日期） | Kling 4.5 Preview | A | 草稿筛选、高清升级和后期修复 | video-cost-optimizer、kling-parameter-optimizer |
| [C04](https://kling.ai/document-api/api/video/4-0/elements.md) | Kling 4.0 Element Management（元素/主体管理 API） | Kling 官方 | unknown（页面未标注日期） | Kling 4.0（同页另有 4.0 Flash、3.0 Omni、O1 版本） | A | 主体与场景一致性；首帧/尾帧与参考素材 | kling-prompt-engineering、video-quality-audit |
| [C05](https://kling.ai/document-api/api/video/motion-control.md) | Kling Motion Control 3.0（动作参考迁移 API） | Kling 官方 | unknown（页面未标注日期） | Kling 3.0 / 3.0 Omni（同页含 2.6 版本） | A | 专业运镜和镜头移动；主体与场景一致性；文生视频与图生视频 | video-storyboard-planning、kling-parameter-optimizer |
| [C06](https://kling.ai/blog/kling-ai-prompt-guide) | Kling AI Prompt Guide: The Secret to Cinematic Video Prompts（官方博客） | Kling 官方 | 2026-08-07 | Kling VIDEO 3.0（文中另涉及 3.0 Omni、Elements 3.0） | A | 提示词结构和精简方法；多镜头分镜和时间线；专业运镜和镜头移动；主体与场景一致性 | kling-prompt-engineering、video-quality-audit |
| [C07](https://kling.ai/blog/kling45preview-is-now-live-subscribers-get-early-access) | Kling 4.5 Preview is Now Live!（官方发布公告） | Kling 官方 | 2026-12-14 | Kling 4.5 Preview | A | 多镜头分镜和时间线；提示词结构和精简方法；草稿筛选、高清升级和后期修复 | kling-prompt-engineering、kling-parameter-optimizer |
| [C08](https://kling.ai/blog/kling-3-subject-binding-character-consistency) | Kling 3.0 Subject Binding: Lock Character Features Across Shots（官方博客） | Kling 官方 | 2026-06-26 | Kling 3.0 / 3.0 Omni（Elements 3.0） | A | 主体与场景一致性；多镜头分镜和时间线 | kling-prompt-engineering、video-quality-audit |
| [C09](https://www.bilibili.com/opus/1018145963480449045) | 可灵AI万能生成进阶指南：运动笔刷功能（官方账号图文） | B站（可灵AI 官方账号） | 2025-01-03（编辑于） | unknown（文中未标注版本，按发布时间对应 1.6 时期） | A | 文生视频与图生视频；专业运镜和镜头移动；常见失败模式与解决办法 | kling-prompt-engineering、video-storyboard-planning |
| [C10](https://www.bilibili.com/opus/1014471687650934786) | 可灵AI视频延长万能提示词公式（官方账号图文） | B站（可灵AI 官方账号） | 2024-12-24（编辑于） | unknown（按发布时间对应 1.6 时期） | A | 多镜头分镜和时间线；提示词结构和精简方法 | video-storyboard-planning、kling-prompt-engineering |
| [C11](https://www.bilibili.com/video/BV1boySBYEbX/) | 用可灵AI复刻子弹时间效果（官方账号示例） | B站（可灵AI 官方账号） | 2025-10-29 | Kling 2.1 | A | 首帧/尾帧与参考素材；专业运镜和镜头移动 | video-storyboard-planning、kling-parameter-optimizer |
| [C12](https://www.bilibili.com/video/BV13VBiYsEyt/) | 掌握运镜控制及运动笔刷：首尾帧与提示词（官方账号教程） | B站（可灵AI 官方账号） | 2024-11-22 | unknown（按发布时间对应 1.5/1.6 时期） | A | 首帧/尾帧与参考素材；专业运镜和镜头移动 | video-storyboard-planning、kling-prompt-engineering |
| [C13](https://www.bilibili.com/video/BV1qXQfYAEph/) | 顶级AI电影运镜美学鉴赏：空间运镜（创作者作品） | B站 | 2025-03-19 | unknown（作者仅称可灵，未标版本） | C | 专业运镜和镜头移动；文生视频与图生视频 | video-storyboard-planning、video-quality-audit |
| [C14](https://www.bilibili.com/video/BV1vwR5YgEsG/) | 高端运镜：AI的「时空操控之术」（创作者作品） | B站 | 2025-03-10 | unknown（作者称可灵，未标版本） | C | 专业运镜和镜头移动；多镜头分镜和时间线；草稿筛选、高清升级和后期修复 | video-storyboard-planning、video-cost-optimizer |
| [C15](https://www.bilibili.com/video/BV1QXGmzvEcH/) | 可灵AI 2.0和大师级别电影运镜怎么用（创作者教程） | B站 | 2025-04-29 | Kling 2.0 | C | 专业运镜和镜头移动；主体与场景一致性 | video-storyboard-planning、kling-prompt-engineering |
| [C16](https://www.bilibili.com/video/BV1AJBKBEEnp/) | AI视频生成干货：只需这7种提示词（创作者整理） | B站 | 2025-12-23 | unknown（作者称适用于 Sora、Runway、Kling 等多模型） | C | 提示词结构和精简方法；多镜头分镜和时间线；专业运镜和镜头移动 | kling-prompt-engineering、video-storyboard-planning |
| [C17](https://www.bilibili.com/video/BV1zm43e9E8P/) | 手把手教程：如何制作连贯运动AI视频（首尾帧） | B站 | 2024-10-03 | unknown（2024 年 10 月，可灵 1.5 之前） | C | 首帧/尾帧与参考素材；文生视频与图生视频 | video-storyboard-planning、kling-prompt-engineering |
| [C18](https://www.bilibili.com/video/BV1DgcXzJE8s/) | 三款 AI 工具，帮你制作爆款转场视频（创作者教程） | B站 | 2026-03-10 | Kling 2.6（Motion Control）与 Kling 3.0（首尾帧） | C | 首帧/尾帧与参考素材；多镜头分镜和时间线；专业运镜和镜头移动 | video-storyboard-planning、kling-prompt-engineering |
| [C19](https://www.bilibili.com/video/BV1GSiXB4EAo/) | 如何制作一部高品质 AI 电影预告片（Lionel 工作流拆解） | B站 | 2026-01-08 | Kling 2.6（经 Higgsfield 调用） | C | 多镜头分镜和时间线；提示词结构和精简方法；草稿筛选、高清升级和后期修复 | video-storyboard-planning、video-cost-optimizer |
| [C20](https://www.bilibili.com/video/BV1gBcczgEyn/) | 如何使用才能发挥可灵 3.0 的巨大潜能（ADIL 实测拆解） | B站 | 2026-02-08 | Kling 3.0（经 Higgsfield 调用） | C | 提示词结构和精简方法；多镜头分镜和时间线；主体与场景一致性；专业运镜和镜头移动 | kling-prompt-engineering、video-storyboard-planning |
| [C21](https://www.bilibili.com/video/BV16fXLBkECv/) | 一个人也能拍电影？可灵 3.0 极简教程（FILM CRUX 实测） | B站 | 2026-03-28 | Kling 3.0 | C | 主体与场景一致性；多镜头分镜和时间线；提示词结构和精简方法 | video-storyboard-planning、kling-prompt-engineering |
| [C22](https://www.bilibili.com/video/BV1M1mUzXEbZ/) | Kling 4.5 独家上线 Higgsfield：45 秒＋首尾帧动画打斗实测 | B站 | 2026-12-16 | Kling 4.5 Preview | C | 草稿筛选、高清升级和后期修复；首帧/尾帧与参考素材；多镜头分镜和时间线 | video-storyboard-planning、video-cost-optimizer |
| [C23](https://www.bilibili.com/video/BV1cTBaBpErn/) | 次元壁炸裂：蕾塞但是极乐净土（动作控制跨风格测试） | B站 | 2025-12-26 | unknown（作者称「可灵新版」，未标版本号） | C | 主体与场景一致性；常见失败模式与解决办法；文生视频与图生视频 | video-storyboard-planning、video-quality-audit |
| [C24](https://www.bilibili.com/video/BV1YLhAzZEqD/) | 万相 2.2 和可灵 2.1 大动态对比：结论是抽卡 | B站 | 2025-07-30 | Kling 2.1（对比万相 2.2） | C | 常见失败模式与解决办法；文生视频与图生视频 | video-cost-optimizer、video-quality-audit |
| [C25](https://www.bilibili.com/video/BV1mNK3zgEGC/) | 告别塑料感：Kling 2.1＋Flux 实测教学（角色一致性） | B站 | 2025-06-24 | Kling 2.1 | C | 主体与场景一致性；文生视频与图生视频；常见失败模式与解决办法 | kling-prompt-engineering、video-quality-audit |
| [C26](https://www.bilibili.com/video/BV123FaeRE4g/) | 超级大黑塔（赛博COSER）：多模型＋后期修复流水线 | B站 | 2025-01-29 | unknown（可灵与即梦，未标版本） | C | 草稿筛选、高清升级和后期修复；常见失败模式与解决办法 | video-cost-optimizer、video-quality-audit |
| [C27](https://www.bilibili.com/opus/1198406784568524802) | 零基础用 DeepSeek＋可灵＋剪映做 AI 短剧（保姆级教程） | B站 | 2026-05-04 | unknown（仅称可灵 AI，未标版本） | C | 提示词结构和精简方法；主体与场景一致性；草稿筛选、高清升级和后期修复 | video-requirements-analysis、kling-prompt-engineering |
| [C28](https://www.bilibili.com/video/BV1K7fjYkEA8/) | 可灵多图参考功能初体验（创作者测试） | B站 | 2025-01-24 | unknown（2025 年 1 月，可灵多图参考功能初期） | C | 主体与场景一致性；首帧/尾帧与参考素材 | kling-parameter-optimizer、video-quality-audit |
| [C29](https://www.bilibili.com/video/BV1EThSe3E24/) | 可灵网页版画面测试（早期文生/图生差异实测） | B站 | 2024-07-07 | unknown（2024 年 7 月可灵网页版早期版本） | C | 文生视频与图生视频；常见失败模式与解决办法 | kling-parameter-optimizer、video-requirements-analysis |
| [C30](https://higgsfield.ai/creator-hub/help-center/ai-models/how-do-i-use-kling) | How do I use Kling?（Higgsfield 官方帮助中心） | 第三方平台（Higgsfield） | 2026-08-02 | Kling 3.0 / 3.0 Turbo / 3.0 Motion Control / 3.0 Omni / 2.6 / O1 / 2.1 等 | A | 多镜头分镜和时间线；首帧/尾帧与参考素材；主体与场景一致性；常见失败模式与解决办法 | video-storyboard-planning、kling-parameter-optimizer |
| [C31](https://pixeldojo.ai/guides/kling-4-5-preview-prompting-guide) | Kling 4.5 Preview Prompting Guide（PixelDojo 第三方 Playground 指南） | 第三方平台（PixelDojo） | 2026-12-14（页面标注 Updated） | Kling 4.5 Preview | C | 提示词结构和精简方法；多镜头分镜和时间线；草稿筛选、高清升级和后期修复 | kling-prompt-engineering、kling-parameter-optimizer |
| [C32](https://habr.com/en/companies/study_ai/articles/1070608/) | Как пользоваться Kling AI в 2026 году（Habr 平台实操长文） | 第三方社区（Habr） | 2026-08-14 | unknown（文中泛称 Kling，涉及多个版本） | C | 提示词结构和精简方法；常见失败模式与解决办法 | kling-prompt-engineering、video-quality-audit |

## 2. 按研究主题分组

1. **提示词结构和精简方法**（11 条）：C02、C06、C07、C10、C16、C19、C20、C21、C27、C31、C32
2. **专业运镜和镜头移动**（12 条）：C02、C05、C06、C09、C11、C12、C13、C14、C15、C16、C18、C20
3. **多镜头分镜和时间线**（14 条）：C02、C06、C07、C08、C10、C14、C16、C18、C19、C20、C21、C22、C30、C31
4. **文生视频与图生视频**（9 条）：C01、C05、C09、C13、C17、C23、C24、C25、C29
5. **首帧/尾帧与参考素材**（10 条）：C01、C02、C04、C11、C12、C17、C18、C22、C28、C30
6. **主体与场景一致性**（13 条）：C01、C04、C05、C06、C08、C15、C20、C21、C23、C25、C27、C28、C30
7. **草稿筛选、高清升级和后期修复**（8 条）：C03、C07、C14、C19、C22、C26、C27、C31
8. **常见失败模式与解决办法**（8 条）：C09、C23、C24、C25、C26、C29、C30、C32

## 3. 按模型版本分组

- **Kling 4.5 Preview**（5 条）：C01、C03、C07、C22、C31
- **Kling 4.0 / 4.0 Flash**（2 条）：C02、C04
- **Kling 3.0 / 3.0 Omni**（7 条）：C05、C06、C08、C18、C20、C21、C30
- **unknown（未标注版本）**（13 条）：C09、C10、C12、C13、C14、C16、C17、C23、C26、C27、C28、C29、C32
- **Kling 2.1 / 2.0**（4 条）：C11、C15、C24、C25
- **Kling 2.6 / 2.5**（1 条）：C19
