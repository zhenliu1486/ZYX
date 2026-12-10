## 1.27.0 — R16 新增目的地周边拍摄地拓展（nearby-scouting）

把「给一个地名，系统拓展周边值得拍的地方并供选择」沉淀为 R16 的标准模块；输入目的地或多日出行计划时，同时收集天气窗口与周边拍摄资源。

### 加
- `references/nearby-scouting.md`：三种拓展关系（同天气带就近替代 / 顺路串联 / 专程换窗口）、按地貌与题材的候选扫描、14 项采集字段、「合规安全 → 本次天气匹配 → 可达性强度 → 题材差异与顺路」筛选排序、三档输出模板、数据时效要求，以及太子尖周边真实范例（牵牛岗、大明山、浙西大峡谷、天目山/龙王山、十门峡、清凉峰核心区禁入）。
- `SKILL.md`：工作流五步 → 六步（插入「周边拓展」），输出结构新增「周边备选拍摄点」，description 与适用/不适用边界同步。
- `deps/manifest.json` R16 的 route/card/keywords 加入周边选点、沿途机位、出行拍摄计划；`references/routing-table.md` 加触发词、边界与「旅游攻略 vs 拍摄选点」裁决；主 `SKILL.md` 技能表与高频信号同步。
- 评测 E59–E62（周边有什么山、多日沿途、坏天气就近替代、按索道/雾凇选点）与对抗 A33（无拍摄目的的美食/住宿预订弃权）。

### 修复
- `route.py` 领域外闸门补「美食/好吃的/餐厅/饭馆/农家乐」；句中含「拍/摄影/出片」等目的词时经 `IN_SCOPE_HINT` 豁免，不被美食词直接拦截，最终归属仍由语义打分决定。

### 结果
- 基础集 53 条、对抗集 33 条 Hit@1=100%，probe 9/9，禁用命中 0。

## 1.26.0 — R12–R16 转为随仓内置，一键安装开箱即用

此前 R12–R16 只存在于作者本机 `local/` 覆盖层，clone 仓库或跑一键安装的人拿不到。本版把它们全部提升为 monorepo 顶层 `skills/<dir>`（`source=bundled`），`bootstrap.sh` / `install.sh` 会自动复制到所有宿主，无需手动拷贝。

### 变更
- R12 `tragedy-collision`、R13 `visual-abstraction-rebuild`、R14 `agent-cast`、R15 `jiaweisiji-video-bgm`、R16 `photo-weather-scout`：`source: local → bundled`，安装说明改为随仓路径；`references/routing-table.md` 与 `SKILL.md` 的路径口径从 `local/...` 改为 `skills/...`（安装后与 `zyx/` 同级）。
- R11 `douyin-ops` 改为 `source=local`：它是需抖音开放平台凭证与授权的可选技能、未包含在公开仓库；此前标 bundled 会让安装器因 `skills/douyin-ops` 缺失而整体报错。
- `install.sh` 容错：除核心 `zyx` 外，清单中的可选技能若缺目录或缺 `SKILL.md`，改为警告跳过并保留已装旧版，不再因一个可选技能中断整轮安装。

### 合规与隐私
- `agent-cast` 补上游 MIT LICENSE（Copyright (c) 2026 数字生命卡兹克，源自 KKKKhazix/khazix-skills）；R12/R13/R16 补 MIT（Copyright (c) 2026 ZYX）；R15 沿用 Warrickchenxin MIT。
- 含本机绝对路径与个人仓库信息的 `f22-site` 等项目档案继续留在私有 `local/`，不随公开仓发布。

### 验证
- 全新 `install.sh --dir <临时目录>` 干跑：R12–R16 与其余内置技能全部落位、无 FAILED；安装后路由回归基础/对抗集保持 100%（详见本次提交说明）。

## 1.25.0 — 新增 R16 摄影天气参谋（photo-weather-scout）

把「为出片负责的山地气象 + 天文决策」沉淀为私有覆盖层技能：多源天气、海拔与降水相态修正、云海/霞光/雾凇/星空判据，输出 Go/可赌/No-Go、分时段到达与撤离窗口、备选日期和安全红线。

### 加
- `local/photo-weather-scout/`：`SKILL.md` + `references/field-guide.md`（判据阈值、数据源、决策卡模板、太子尖实战范例）。
- `deps/manifest.json` 注册 R16（source=local，含 card/keywords/produces/consumes）；`references/routing-table.md` 加判定行、路径行与四条边界裁决（纯天气 / 导航 / 影视分镜 / 机位收藏）；`SKILL.md` 技能表、高频信号与领域闸门同步；评测加 E55–E58、对抗 A31–A32。

### 修复
- `route.py` 领域外闸门新增「无拍摄目的的交通导航」（自驾/高速/车程/地铁/换乘等），`IN_SCOPE_HINT` 增加摄影目的词豁免；「自驾去拍日出」这类混合意图仍走 R16，纯路线查询正确弃权（A32）。

### 结果
- 基础集 49 条、对抗集 32 条 Hit@1=100%，probe 9/9，禁用命中 0。

## 1.24.0 — 接入 R15 视频配乐（jiaweisiji-video-bgm）

把第三方配乐 Skill `jiaweisiji-video-bgm`（MIT，Warrickchenxin）纳入私有覆盖层与路由：给已剪好的视频配原创 BGM，看画面定曲风、按剪辑点定速度、渲染后逐个校验误差。

### 加
- `local/jiaweisiji-video-bgm/`：完整拷入上游（SKILL.md、11 份曲风配方 `genres/`、逐曲风样例 `examples/`、9 个脚本、安装与写谱速查）。只改一处：`genres/voice-bed.md` 里的脚本相对路径写成 `../scripts/voice_duck.py`，让仓库自身的完整性检查按「相对当前文件」解析不再误报。
- 注册：`deps/manifest.json` 新增 `R15`（source=local，安进 `local/` 私有覆盖层，安装器不覆盖、更新器不触碰；含 card/keywords/produces/consumes）；`references/routing-table.md` 加判定行、路径行与三条冲突裁决（配乐 vs 内容生产 / 抖音运营与产物迭代 / 影像 Look）；`deps/utterances.json` 补 6 条问法原型；`evals/routing-cases.jsonl` 补 E52–E54。
- `SKILL.md` 技能清单与高频信号加入 R15；版本 1.23.0 → 1.24.0，`manifest.zyx_version` 同步对齐（原本停在 1.20.1）。

### 路由口径
- 素材已剪好、只缺音乐 → R15；要改分镜、重排镜头节奏 → R5。画面与音乐对不上时给「重剪 or 换速度」两个选项，不擅自改片。
- 曲风与配乐表都要用户确认后才渲染；这是上游的硬规则，本层不代确认。

### 结果
- 路由：5 条新问法全部 Hit@1（86 / 86 / 89 / 88 / 88）；边界用例「这条片子的分镜怎么排」仍回 R5，「调成胶片色」仍回 R9。
- 回归：基础集 45 条 100%，对抗集 30 条 100%，probe 9/9，禁用命中 0。
- 完整性：`check-integrity.py local/jiaweisiji-video-bgm` 通过（15 个 md，无悬空引用）。

## 1.20.1 — 新增 R12 悲情对撞（小说虐点与结局编排）

从一段「最X的得到最反X的结局」的写作经验，蒸馏成一个可执行的小说/长文方法 Skill，并挂进 ZYX 路由。

### 加
- `local/tragedy-collision/SKILL.md`：核心公式「痛感 = 锚点 × 剥夺 × 贴脸 × 未结算」，五道工序、十五种对撞配方、三档剂量、10 条反模式、12 问质检、输出模板。
  - `references/recipes.md`：十五条配方的锚点写法、剥夺落点与「写坏的样子」。
  - `evals/pressure-cases.md`：5 条 Darwin 式可判定压测。
- 注册：`deps/manifest.json` 新增 `R12`（source=local，安进 `local/` 私有覆盖层，安装与更新都不覆盖）；`references/routing-table.md` 加判定行、路径行与三条冲突裁决；`deps/utterances.json` 补 6 条问法原型；`evals/routing-cases.jsonl` 补 E42–E45。
- `SKILL.md` 结构总览、Step 1c 分流、Step 3 转发说明同步加入 R12。

### 结果
- 路由：4 条新问法全部 Hit@1（96 / 84 / 92 / 84）；边界用例「机位怎么摆」仍回 `director-camera-composition`，「三秒抓人」仍回 `short-drama-screenwriter`。
- 回归：基础集 36 条 100%，对抗集 30 条 100%，probe 9/9，禁用命中 0。
- 完整性：`check-integrity.py local/tragedy-collision` 通过（3 个 md，无悬空引用）。

## 1.20.0 — 用真实场景反查：四个真 bug + probe 守卫

不再盲目调参，改为**拿真实使用的话去撞**，撞出来的问题才修。

### 修
1. **量词碎片污染**：`个镜`/`条视`/`部片` 这类跨词边界 bigram 在查询侧丢弃（文档侧保留，避免误伤"条件/组织"）。
   - 修前："帮我调一下这个镜头的景别" → manju-production-pipeline 8.50 抢走 ai-camera-shots 8.43（只赢一个碎片词）。
   - 修后：ai-camera-shots 第一，置信度 61 可直接执行。
2. **douyin-ops 认不出"同行"**：最常用的竞品场景原来**完全无候选**。补 keywords（同行/对标/拆解/标题/播放/诊断/复盘/私信/回评）+ 卡片正文 + 别名。
3. **数据诊断错位**："昨天那条视频播得不好是不是标题问题" 原来落到 micro-expression-video。补词后回 douyin-ops，置信度 87。
4. **疑问虚词**：`为什`/`么不`/`别人`/`咋` 不参与打分。"别人的号一条能爆几十万，我这为什么不行" 从 director-camera-composition 回到 douyin-ops。

### 加
- `evals/routing-probe.jsonl`：9 条真实探测（先失败、后修、留作守卫）。`route-eval.py --suite probe` 永远返回 0——只报告退化，不参与达标，理由写在 SKILL.md 5e。
- `verify-all.sh` 扩到 12 项。

### 结果
- probe 9/9；基础集 100%；对抗集 100%；分差中位数 0.711 → 0.745（词表更干净，区分度反而略升）。
- 无召回退化、无禁用命中、校准与稳定性不变。

### 运维
工作副本从 `/tmp/ZYX` 迁到项目目录 `ZYX/`：`/tmp` 会被清理，之前每轮都要从安装副本重建一次仓库、重打 11 项体检脚本。这不是代码问题，是"工作放在会被删的地方"。

## 1.19.0 — 路由遥测默认开启

v1.18 之后最该解决的问题不是再调一次参，而是**没有真实数据**：`route-log.jsonl` 一直是空的，所有评测都在我自己出的题上自转（D 组就是这么被我调成第二个自己的）。

### 加
- `route.py` 默认写 `state/route-log.jsonl`；新增 `--no-log`、`--src`、环境变量 `ZYX_ROUTE_LOG=0/1`。
- 日志字段补齐：`top1`（之前 route-mine 读它但没人写，一直是 None）、`candidates` 前 3、`semantic_top`、`ms`、`src`、`v`。
- 轮转：单文件超 5MB 自动改名 `.1`，不会无限长。
- 批量脚本（route-eval / route-stability / route-calibrate）内部一律加 `--no-log`，评测题不会污染真实数据。
- `route.sh` 调用时自动打 `src=skill`，区分"技能触发"与"人手敲"。
- `scripts/route-log.py`：概览（条数/跨度/低置信占比/无候选占比/来源/去向分布/置信度分布），`--top N` 列最常被追问的原话，`--clear` 备份后清空；发现 `src=eval` 直接告警说明有脚本漏了 `--no-log`。

### 隐私边界
只记 query、候选、置信度、去向、耗时。不记上下文、文件、身份。`--no-log` 或环境变量可整机关闭。

### 为什么这是重要的一版
前面所有版本都在改进"路由器本身"；这一版开始积累"路由器面对的真实世界"。

## 1.18.0 — 语义卡：用"问法原型"替换整卡向量

v1.17 的向量层打不满，问题不在模型，在**喂给模型的文本**：整张技能卡是说明书口吻（"用于……的场景"），用户的问法不是那个味道。这一版改成给每个技能写问法。

### 加
- `deps/utterances.json`：22 个技能 × 5–8 条真实问法（写的时候不参考任何评测集）。
- `route-rerank.py`：`vector_scores` 优先用「该技能问法向量平均 = 原型」，无原型才退回整卡；缓存键加 `u:`/`c:` 前缀区分；`ZYX_NO_UTTER=1` 可强制退回整卡做对照。
- `scripts/route-proto-eval.py`：纯语义检索评测（不掺 BM25、不掺追问），`--mode proto|card` 直接对比。
- `route.py --semantic`：低置信时从"给一个建议"改为**给语义 top3 候选**（因为 hit@3 有 91%，让人挑一句比猜一条靠谱）；全库重排（`--force`），JSON 增 `semantic_top`。
- `route-selftest.py`：新增"语义卡覆盖"检查，索引里任何技能问法 <5 条即失败。

### 实测（纯语义检索，第一次跑就是这个数）
| 组 | 整卡 hit@1 / @3 | 原型 hit@1 / @3 |
|---|---|---|
| D（18，已调参） | 55.6% / 94.4% | 55.6% / 88.9% |
| E（11，全新） | 27.3% / 63.6% | **54.5% / 90.9%** |

- E 组 hit@1 翻倍（27.3% → 54.5%），hit@3 63.6% → 90.9%。
- D 组持平，说明提升不是"认识题目"带来的。
- 试过原型中心化（减去全库均值，alpha 0.2–0.8）压共性：**没用**，D 反而掉，已放弃。

### 边界
top1 停在 54%，剩下的错集中在近似技能对（ai-camera-shots vs director-camera-composition、"洗盘 vs 真跌"该给 technical 却给了 capital-flow）。这些不是向量能分的，是定义粒度问题——继续调参只会把 E 组调成第二个 D 组。所以到此为止，用 top3 交给人。

## 1.17.0 — 第二层语义重排（实验性，附实测边界）

目标是突破 BM25 的 50–60% 天花板。结论先说：**部分突破，但没有想象中多。**

### 加
- `deps/concepts.json` + `route-rerank.py --backend lexical`：概念层重排（概念覆盖 0.55 + 卡片覆盖 0.25 + 字符 3-gram 0.20，与 BM25 绝对归一后按 0.45/0.55 融合）。零依赖。
- `semantic.py` + `route-rerank.py --backend vector`：本地 bge-small-zh-v1.5 量化 ONNX（23MB，onnxruntime + tokenizers，无 torch），技能卡向量缓存到 `state/embed-cache.json`。模型放 `~/.zyx-models/`，不进仓库。
- `route.py --semantic`：只在置信度 <70 时触发第二层，输出"语义层建议"，不自动改判。
- 新增两组验收集：`routing-vector-holdout.jsonl`（D，20 条）、`routing-rerank-holdout.jsonl`（E，12 条，写完后首次运行）。
- 评测口径修正：无 expect 的用例必须"真的没有候选"才算弃权正确，`conf<60 但有候选` 判错（之前这条一直在虚增分数）。

### 实测
| 组 | BM25 | 概念层 | 向量层 |
|---|---|---|---|
| D（20，概念表按它写） | 60% | 95% | 80% |
| E（12，写完才建） | 42% | — | 50% |

- **D 的 95% 不算泛化**：概念表是照着 D 写的。
- **E 的 50% 才是真相**：换了说法，概念层与向量层都没能明显超过 BM25。
- 三个不利条件叠加：22 个技能的极小库、23MB 量化小模型、80–120 字短卡片。
- 因此 `--semantic` 默认关闭，仅作低置信时的参考。

### 下一步（写在前面，避免又走回加词表）
把技能卡扩成"语义卡"：每个技能 5–8 条**真实用户问法**，向量取平均作为该技能的原型。问法从 `route-log.jsonl` 积累，不从评测集抄。
## 1.16.0 — 防腐烂与可观测（不提升精度）

本版不加能力、不调词表，只做三件事：让卡片不过期、让调参可追踪、把"泛化天花板"测出来。

### 加
- `card-drift.py` + `deps/cards.lock.json`：卡片指纹（上游 name+description 哈希 + 卡片哈希）。
  上游描述变更报 `upstream`，卡片改过没更新基线报 `card`；`--update` 重建基线。已接入 `verify-all`。
- `case-expand.py`：把用例扩成口语变体（前后缀 + 同义替换），产出 `candidates-*.jsonl`，
  默认 `status=candidate`，人工确认语义后才进正式评测集。本次生成 498 条候选。
- `deps/router-config.json` + `route.py --show-config`：分档阈值（80/60）、让位系数（0.60）、
  `min_score`/`dropoff`/`overlap` 全部可配，不再散落在常量里。

### 评测结论（重要）
- 新增第三组全新留出集 `routing-holdout-3.jsonl`（12 条，从未参与调参），首次运行 **6/12**。
  其中 1 条（"我手上那点钱，这两天进还是等"）弃权是对的——太模糊，该追问。
- 把几组数字并排看：对抗集（调过参）100%、两组旧留出集 83–100%、全新留出集 50%。
  **结论：这套 BM25 路由的真实泛化水平约 50–60%，与怎么调词表无关。**
  技能卡能补一部分（旧留出集从 58% 提到 83–100%），但补不了"整句没有一个标准词"的表达。
- 因此 v1.17 的语义重排从"可选优化"升级为"必要项"；在此之前，50–60% 的模糊请求应走追问档，
  而不是假装能路由。
## 1.15.0 — 路由可信度工程（对抗集 / 稳定性 / 校准 / 技能卡）

这一版不加新技能，只解决一个问题：**原来的 100% 命中是假的**。基础集饱和后，任何改动都保持 100%，
等于失去了判断"改好还是改坏"的能力。本版把评测拆成两套并补三项指标，再用技能卡把泛化补回来。

### 修
- `updater.sh` 的 ahead 判定：浅克隆下 `rev-list origin/branch..HEAD` 会把基线提交算成"本地领先"
  （实测误判 2 个），导致装完就永不更新。改为先 `fetch --unshallow`，再用
  `rev-list --count HEAD --not --remotes`。两种场景实测：有本地定制 → 跳过；干净镜像 → 正常快进。
- `route.py` 虚词表漏了"只有/没有/有没/多少/为什么/明天"等功能词，导致 matched 凑数、精度闸门失效
  （H2 曾被 theme 以"有没/没有"抢走）。

### 加
- **对抗集** `evals/routing-adversarial.jsonl`（30 条近似技能对）+ 两组**留出集**
  （`routing-holdout-adversarial.jsonl` 12 条、`routing-holdout-2.jsonl` 12 条）。
  `route-eval.py` 支持 `--suite`，并输出"可分辨度"（top1/top2 相对分差）与低分差计数。
- **变体稳定性** `route-stability.py`：口语化、同义替换、加噪声三种扰动，测 top1 不变率。
- **置信度校准** `route-calibrate.py`：分桶命中率 + ECE；无候选按"弃权"单列，不混进 0 分桶。
- **技能卡**：manifest 每个技能 80–120 字 `card`，权重×2 参与打分；聚合层只用卡片当索引面。
  效果：对抗集分差中位数 0.65 → 0.83，低分差 5 → 0；留出集 58% → 100% / 83%。
- **黑话表** `deps/aliases.json` + `route-mine.py`：从 route-log 挖低置信原话，人工确认后录入；
  打分前只追加不替换，保留原字面信号。
- **产物交接** `scripts/handoff.py` + manifest `produces`/`consumes`：多技能协作的最小契约。
- **聚合层让位** `hub_yield()`：子技能分数达到 hub 的 60% 且命中 ≥2 个词时置顶子技能；
  问"整体/统筹/仓位"时豁免。
- **领域外闸门**：翻译/写代码/天气/订票/OCR 等直接弃权，不再硬塞一个影视技能。
- **依赖锁**：`state/deps-lock.json` 记录每个 git 依赖的实际 HEAD；manifest 支持 `pin` 并对偏差提示。
- **`local/` 默认进索引**：私有技能不再需要额外参数。
- **`conflict-lint --all-hosts`**：只读扫描宿主全部 81 个技能，只报涉及 ZYX 的冲突，并给裁决建议。

### 文档
- SKILL.md 新增「5b. 评测口径」：四套用例各回答什么问题、读数三个注意点（基础集饱和、留出集只能测一次、卡片优于堆词）。
# Changelog

本文件记录 zyx 总调度台的版本变更。版本号遵循 SemVer（MAJOR.MINOR.PATCH）。

## 1.14.0 — 2026-12-06

主题：把「路由说明书」改成「能打分、能回归、能被评测」的路由层。

### 新增 · 语义路由打分器 `scripts/route.py`
- BM25（name×3 + description + SKILL.md 正文，k1=1.4/b=0.72）+ 专精度加权 + 最小集收敛（`minScore`/`dropoff`/`maxSkills`/重叠去重）。
- 中文按字 bigram、英文按词；虚词与口语填充词过滤；单命中词 + 低分的候选直接丢弃（"今天天气怎么样"不再被硬塞进场景库）。
- 10 条规则先验：书名号、`某人的视角`、`人名+视角`、`扮演/模仿`、抖音平台词、A 股交易词、影视制作词、影像色彩词、知识库、网站收藏、蒸馏成技能、拆书、行业打法。
- 置信度 0–100（绝对强度 0.6 + 与第二名差距 0.4），分档 ≥80 直接走 / 60–79 告知后走 / <60 追问；没有可用候选时置信度封顶 40。
- 聚合层（R5/R8）加权 1.25，并把子技能正文并入自己的路由面；`--include-missing` 用清单 route/keywords/notes 为未安装的外部蒸馏器建占位候选（评测与"该装哪个"用）。
- `route.sh` 保留原 14 个类别快通道，新增 `--auto "<原话>"` 与打分 flag 透传。

### 新增 · 可执行的路由回归 `scripts/route-eval.py` + `evals/routing-cases.jsonl`
- 41 条真实原话用例（含 5 条留出集），实际调用 route.py，输出 Hit@1 / Hit@3 / 禁用命中，默认阈值 85% / 90%，不达标退出码 1。
- 目标技能未安装时跳过并计数（不把"装了什么"混进路由质量）。
- 当前结果：本机已装技能 27/27 Hit@1；含未安装技能全量 41/41；未参与调参的 5 条留出集 5/5 Hit@1。

### 新增 · 冲突体检 `scripts/conflict-lint.py`
- 描述 TF-IDF 余弦 ≥ 0.55 报警；同一段 ≥3 字触发语出现在两个技能里也报警（当前抓到 `镜头语言`、`这场戏怎么拍` 在 R5 聚合层与子技能间重复）。

### 变更 · 更新器不再丢本地提交（重要）
- `updater.sh` 新增"本地领先远端"前置拦截：`origin/branch..HEAD` 有提交就跳过并记日志，`reset --hard` 只保留给"干净 + 无本地提交 + 浅克隆"的镜像式安装。
- 起因：1.13 及以前，用户把本地定制 commit 上去后工作区变干净，一旦上游分叉，周检会 `reset --hard` 抹掉该 commit，只留一个 HEAD SHA。

### 变更 · 安装档位与 doctor
- `deps/manifest.json` 新增 `profiles`（minimal/content/invest/all）与 `default_profile: minimal`；`required` 改为 `required_in` 列表；新增 `R10 library` 登记（`source: internal`）与 `overlay` 说明。
- `doctor.sh --profile <名>`：只有当前档位要求的依赖缺失才判 ❌，其余为 ℹ；只装薄壳不再被判"未就绪"。新增第 14 节（路由回归 + 冲突体检）与第 15 节（私有覆盖层）。
- `deps.py` 新增 `profiles` / `default-profile` 子命令，依赖行第 4 字段改为 required_in。

### 变更 · 入口描述重写
- `SKILL.md` 的 description 从"十几类触发词堆在句尾"改为"第一句说何时使用 + 触发词前置 + 结尾说边界"，长度 638 → 约 420 字符（宿主描述预算有限，截断先砍句尾）。
- Step 1 拆成 1a 打分 / 1b 置信度分档 / 1c 分流；新增 `local/` 私有覆盖层与路由遥测 `state/route-log.jsonl`。

## 1.13.0 — 2026-12-06

### 新增 · R11 `douyin-ops` 抖音账号运营路由
起因：抖音官方 CLI 在 12-03 上线后一天内把评论、搜索、投稿、观看历史、AI 分身等能力砍掉（47 条命令降到 9 条），并同步收窄了服务端授权范围。要让 agent 继续做评论运营、竞品分析和分身托管，只能走开放平台的官方 OpenAPI 按能力申请，而不是复刻被下线的命令。

- 新增 `skills/douyin-ops/`：`SKILL.md` + `references/`（auth / content / comment / analytics / avatar / compliance / endpoints）+ `scripts/dyclient.py`（鉴权、token 自动刷新、持久化令牌桶频控、审计）+ `scripts/dy.py`（8 组命令）+ `templates/`。仅依赖 Python 3.8+ 标准库。
- 写操作三层保护：默认 dry-run（`--yes` 才发）、评论查重 + 敏感话题转人工 + 每日配额、`ops freeze` 熔断开关；每次调用写 `~/.douyin-ops/audit/<日期>.jsonl`。
- 竞品与选题走本地样本库（`comp import/analyze`），不批量抓取；播放/完播走创作者中心导出（`analytics import`），不伪造成接口能力。
- `zyx` 路由：新增 R11 判定信号与边界；`references/routing-table.md` 新增 R11 行、路径解析与 `$DOUYIN_OPS_DIR`；`deps/manifest.json` 登记 R11（bundled，可选）。
- `README.md` 路由一览与目录树补 R11；`evals/routing-cases.md` 新增 E17（正常评论运营）、E18（批量/跨账号请求的降级与拒绝）。
- 红线：不逆向官方 CLI、不绕过频控与能力审批、不批量评论他人作品、不抓取他人全量评论；返回 `28001018` 只给申请指引。

## 1.12.2 — 2026-11-30

### 增强 · R8 补上「本金约束」与两次判例的教训
起因：11-27 用四维给一位本金 1 万的新手出方案，算出 S=82.7（阶梯对应「主攻 70%」），但情绪闸门命中必须 0 仓位；而 70% 换算成金额是 7000 元、单票 20% 是 2000 元，往返费用占比 1.05%——分数与本金两条线都告诉他"这单不能做"。这套判断此前只存在于对话里，没进 Skill。

- 新增 `ashare-four-dim-decision/references/capital-survival.md`：三笔账（费用表、整手约束、单笔风险）、复利数学（1000 倍 = 72.5 个 10cm 板 / 37.9 个 20cm 板 / 等价连续 3 年每年 10 倍）、回撤不对称与连亏剩余表、按本金分阶段、1 万本金首月清单、五条禁令。
- 新增 `ashare-four-dim-decision/references/buyability-and-matching.md`：位置与可买性两套坐标系、集合竞价与连续竞价流程、散户排不到一字板的三个结构性原因、可买性判定阈值、能买到的三种真实情形、四种常见自欺。
- `SKILL.md` 新增「资金规模适配（先秤本金，再给仓位）」五条校验（单笔 ≥3000 元 / 单笔风险 ≤2% / 整手约束 / 打法匹配 / 预期校准），流程第 5 步前置该节。
- 红线 +3：情绪 ≥85 的四维共振按顶部信号处理（R-07）；闸门命中结论卡首行必须写「本轮无价位，仅观察」（R-09）；单笔 <3000 元不开仓、本金 <2 万禁打板（R-08）。
- 结论卡新增「本轮是否含价位」「本金 / 单笔金额 / 预计费用」字段；候选标的表要求金额与费用，只写百分比视为不合格。
- `failure-cases.md` 追加 FC-002（11-27 高潮日 82.7 分但 0 仓位）：五条判例价值 + R-07~R-09 + T+1/T+3/T+5/T+10 待回填表。
- `zyx` 路由：R8 触发词补「我是新手只有一万块」「小资金怎么滚」「为什么一字板买不到」；R8 说明补资金规模适配与「闸门命中只出观察清单」。
- `score.py` 新增 `--overheated`（闸门 2：情绪 >88 且连板高位 → 仓位强制 0、结论文案改为「只观察，不给价位」），并对「四维全 ≥60 且情绪 ≥85」标注「顶部共振，不得据此加仓」，规则从文档变为可执行。

## 1.12.1 — 2026-11-30

### 修复 · 安装态误报「读不到版本」
起因：在安装副本里跑 `doctor.sh`，第 13 节固定去 `<repo>/skills/zyx/SKILL.md` 找版本，而安装态没有仓库层（`REPO` 变成了 skills 目录本身），于是三处一致性全部报错，实际版本是齐的。

- `check-versions.py` 增加回退：仓库里取 `skills/zyx/SKILL.md`，找不到就用技能目录自己的 `SKILL.md`。
- 输出里的「事实源」改为打印实际读取的绝对路径，安装态不再显示不存在的仓库路径。

## 1.12.0 — 2026-11-30

### 加固 · 交付一致性：清单是唯一事实源，漂移自动暴露
起因是同一批交付里同时出现四种漂移：仓库 1.9.1 / 远端 1.9.1 / 安装副本 1.9.2 / 七个宿主停在更早版本；旧目录 `persona-hub` 复活与 `zhenliu` 抢触发词；书库已扩到 30 本但路由表仍写「人物库」。

- **安装器改为清单驱动**：装哪些由 `deps/manifest.json` 的 bundled 清单决定，不再扫 `skills/*/` 猜技能。清单登记的目录缺失或缺 `SKILL.md` 才报错，且记账后继续装其余技能，不再一条坏目录中断整轮（此前 `look-preset-lab` 缺入口导致排在后面的 `pinky` / `video-studio` / `zyx` 从未更新）。
- **默认装到全部已有宿主目录**：只更新第一个宿主会留下其余停在旧版（实测 8 个宿主 7 个落后）。`--dir` 仍可只装一个。
- **退役目录自动清理**：`manifest.retired` 登记旧名字（首个为 `persona-hub`），安装时移出并备份，不再靠人工记得删。
- **版本单一事实源**：`scripts/check-versions.py` 以 `SKILL.md` 的 `metadata.version` 为准，校验清单、CHANGELOG、安装副本、清单登记技能是否齐全、目录名与 frontmatter `name` 是否一致。
- **漂移检测**：`scripts/drift-check.py` 逐宿主比对仓库与安装副本，区分「仓库较新→重装」「安装副本较新→先回搬」「未安装」，并检出退役目录残留与同名技能重复。
- **一键体检**：`scripts/verify-all.sh` 把版本、清单、漂移、路由自测、doctor、zhenliu 结构体检串成一条命令，末尾给通过/失败项。
- `doctor.sh` 新增「清单与版本一致性」一节，装完即可看到版本是否对齐。
- **R9 素材与技能分家**：预设、`.cube`、PSE 配方、R6 菜单卡、签名卡移到仓库 `assets/canon-r6-look/`（用户资产，不再藏在技能包里）；`manifest` 新增 `mirror`，安装时镜像进 `look-preset-lab/presets/` 供运行时直接读，漂移检测跳过镜像目录。
- `sync-hosts.sh` 收成 `install.sh` 的兼容壳，宿主清单与安装逻辑只保留一份。

## 1.11.0 — 2026-11-30

### 新增 · R10 资源库 `library/`（网站收藏：查清单 / 加条目，不委派）
- 新增 `library/`：`README.md`（库说明、分类索引、条目写法、维护规范）、`catalog.json`（结构化索引：分类/站点/标签/入库日期）、`sites/photography.md`（摄影网站库）。
- 摄影库首期收录 10 个站，按四组归档：作品社区（CNU 视觉联盟、500px 摄影社区国内站、图虫）、免费图库（Unsplash、Pexels）、媒体资讯（中国国家地理网、中国摄影网）、奖项与机构（IPPAWARDS、Magnum Photos、Art Partner）。每条写清域名、定位、什么时候用、访问与授权提示，附场景速查表与版权注意。
- `SKILL.md`：目录树加 `library/`；第 2 层表加 R10 行；Step 1 增资源库判断（不进原料分流）；Step 3 增 R10 执行口径（先读 `catalog.json` 给总览，再读分类文件）；边界补「只存入口与说明，不抓取、不镜像、不存图片副本」；description 补资源类触发词。
- `references/routing-table.md`：标题改「十类原料 + R0」；新增 R10 判定行与小节（4 类原话 → 4 种去向 + 4 条裁决）；补 2 条冲突裁决（收藏网站 vs 知识库 / 收藏网站 vs 色彩预设）；衔接段补「资源库 → 知识库 / 预设库」；路径表补 R10；Omarchy 例外改 R1–R10。
- `scripts/route.sh` 新增 `library` 路由（指向 `<zyx>/library`，无需环境变量与路径解析）；`route-selftest.py` 增 library 断言，14/14 通过。
- `evals/routing-cases.md` 补 E38（查摄影网站库）、E39（加站入库）。
- 边界：library 是 zyx 自身数据目录，不登记为外部依赖；`deps/manifest.json` 仅把 `zyx_version` 升至 1.11.0。

## 1.10.0 — 2026-11-30

### 新增 · R9 影像 Look 预设库（第 2 层库，`look-preset-lab`）
- 起因：要把「削数码感的松下风格 LUT」装进佳能 R6 直出。结论是没有可导入的 `.cube` 通路，只能做参数化近似，于是把这套方法连同预设一起固化成库，而不是一次性回答。
- 新技能 `skills/look-preset-lab/`：判型表（机内直出 / 后期 `.cube` / 仿色建模 / 诊断）、六品牌能力矩阵、P0–P5 流程、库内约定、硬边界（不伪造 `.pf2`、不宣称逐像素复刻）。
- 资产：`scripts/look_engine.py`（CIE Lab 单调三次调 + LCh 六色族增益/旋转 + 分离色调 + strength 混合，读写 `.cube`）、`scripts/measure.py`（五项指标：亮度分位、平均彩度、暗部/高光 a*b*、绿族色相）、`scripts/make_demo.py`（合成图前后对照签名卡）。
- 首个预设 `lumix-flat-film-v1`：从 9 张松下 S5M2 样片统计反推，签名 luma p1 18.7 / p50 120.0 / p99 210.8、C* 14.1、绿相 106°；出 33³ 与 17³ 两份 cube、PSE 逐屏配方、R6 菜单卡、验收签名卡。
- `references/anti-digital-look.md` 把数码感拆成光学 / 采样 / 机内 / 色彩四层并给症状→层级排查表；`references/capability-matrix.md` 记佳能三个硬限制与松下 Real Time LUT 口径。
- `evals/cases.md` 路由 7 条 + 产出 7 条；`evals/routing-cases.md` 补 E32–E37。
- 注册：`SKILL.md` 第 2 层表加 R9、Step 1 改九类、Step 3 加 R9 条目、description 补影像触发词；`references/routing-table.md` 补 R9 行、三条冲突裁决、路径解析；顺手把原先掉在「信号冲突」小节后面的 R8 行移回主表。
- `scripts/route.sh` 加 `look` 路由（`$LOOK_PRESET_DIR`）；`route-selftest.py` 增至 12 类（自测 13/13 通过）。
- `deps/manifest.json` 登记 R9（bundled / 可选），`zyx_version` 同步至 1.10.0；`README.md` 技能数 19→20、目录树与能力表补 R9。

## 1.9.3 — 2026-11-30

### 新增 · 书库并入同一前置闸门（`zhenliu` 从「人物库」扩成「人物 + 书」）
- zhenliu 上游已上线 30 本书的框架包（`books/<id>/SKILL.md`，`depth: card | r3`）。此前 zyx 只把它当人物库，「用《书名》的框架看」这类请求会直接进 R3 仓颉重拆，产出与书库重复的第二份框架。
- `references/routing-table.md`：小节改名「R1 前置：库 `zhenliu`（人物 + 书）」，补书库判定表（5 类原话 → 5 种去向）与 5 条裁决：命中不重拆、深度分两档、只加载一本、不扮演作者、没有就说没有。
- 第 2 节衔接补「书库 ↔ 仓颉」双向；R1 女娲一侧同步补「拆书前先查书库」。
- `SKILL.md`：第 2 层表「R1·库」角色改为人物 + 书；Step 1 提示改为「人／书类先过库」；Step 3 的 R3 仓颉加「拆书前先查书库」；边界补书库不扮演作者、不存知识库。
- `scripts/route.sh` 新增 `book` 路由（同 `$ZHENLIU_DIR`）；`route-selftest.py` 用例增至 11 类。
- `deps/manifest.json` 的 `R1-lib` 改为「库（人物 + 书）」，说明同步。

## 1.9.2 — 2026-11-30

### 新增 · 会话标题命名规范
- 新增 `references/session-naming.md`：会话侧栏标题统一为 `YYYY-MM-DD HH:mm｜主题·用途`（Asia/Shanghai，24 小时制）；时间取值优先级为可核实 turn 时间 > `updatedAt` > 留「待定」，不编造；已合规标题保留原时间、不因巡检或自动运行刷新；主题脱敏口径与产物规范对齐。
- 边界：只改标题，不发消息、不启动其他会话任务、不移项目、不改归档、不直写数据库；无改名接口时输出可复制标题并说明状态，不假装已改名。
- `SKILL.md` 新增 Step 6「会话标题命名」（会话级元数据，不进 R1–R8 路由）；目录树 references 补登记本文件；`deps/manifest.json` 的 `zyx_version` 与 `README` 目录注释同步至 1.9.2。

## 1.9.1 — 2026-11-28

### 新增 · 人物类请求接上人物库 `zhenliu`
- `references/routing-table.md` 新增「R1 前置：人物库 `zhenliu`」：五类原话对应四种去向，并写清四条裁决——有点名就查库、库里有不重造、库里没有转女娲且造完回库、不点名不进库；补一句与 R0 手机层、R5 生产层互不干扰。
- 第 2 节衔接补「人物库 ↔ 女娲」双向：库只做路由与存量，女娲只造，造完回库登记并重建索引；嵌套不超过一层。
- `SKILL.md` 第 2 层表新增「R1·库」一行；Step 1 加「人物类先过库」；Step 3 增 R1·库 条目，并给 R1 女娲补「蒸馏前先查库」。
- 边界新增一条：库里已有的人物包不重复蒸馏，要改走 R6 迭代。
- `scripts/route.sh` 新增 `persona` 路由（`$ZHENLIU_DIR` 可覆盖）；`route-selftest.py` 用例由 8 类增至 10 类（含 R0 phone 与 R1·库）；`evals/routing-cases.md` 补 5 条人物库用例。
- `deps/manifest.json` 登记 `R1-lib`：git 源 `zhenliu1486/zhenliu`，可选但推荐——装了优先查库，没装 R1 照常工作。

## 1.9.0 — 2026-11-27

### 新增 · R0 手机操作（Pinky）
- 内置 `pinky`：上游 `DIYgod/pinky` 的 Agent Skill（Apache-2.0，commit `6933257`，版本 `2026.1127.5`），通过 `phone_*` MCP 工具操作真实 iPhone/Android。
- 新增 R0 工具层路由：`route.sh phone` 转发到 `pinky`；`zyx/SKILL.md`、`routing-table.md`、`deps/manifest.json` 同步。
- `skills/pinky/SETUP.md` 写明 Pinky 桌面端安装、手机连接、`pinkyctl mcp`/HTTP MCP 配置，以及豆包云电脑无法直连本机 Pinky 的边界。
- 明确 R0 不是内容生产路由；没有 MCP 工具时只输出安装指引，不假装已操控手机。

### 新增 · 根级安装入口
- 仓库根目录新增 `SKILL.md`（`zyx-installer`），让只认根级 `SKILL.md` 的宿主/豆包上传器能找到安装入口；它只负责取仓库并运行 `bootstrap.sh`，不冒充 ZYX 本体。
- `bootstrap.sh` 的完成提示与 `README`、`INSTALL.md`、`llms.txt` 同步为“19 个技能 + 根级安装器”。
- 豆包上传包与公开上架包都由根级 `SKILL.md` 驱动；公开上架仍需企业资质与平台审核。

### 边界
- Pinky 仍是 pre-alpha；ZYX 只做路由，不替代 Pinky App 的手机授权、人工审批和安全规则。
- 手机操作需要宿主能启动 `pinkyctl mcp` 或访问本机 HTTP MCP；豆包云电脑默认不在同一台机器。

## 1.8.0 — 2026-11-27

### 新增 · R5 导演层与镜头层
- 新增 `director-camera-composition`：中文“剧本/情绪 → 机位方案”导演层。含 12 种情绪 × 六维处方、8 种 beat × 镜头配比、情绪转换三种走法、正反打/180°/30°、竖屏 9:16、分镜表六行格式、提示词四查与重写。
- 内置 `ai-camera-shots`：MIT 镜头语法层，提供五决策、34 种镜头、运镜、转场、镜头清单与 9:16 构图；作为导演层的词典与兜底。
- `video-studio` 升级为 9 个内置子技能 + 1 个可选外部词汇包；新增“导演判断 → 镜头语法 → 词汇增强”的三步链路，动作戏仍由 `cinematic-fight-direction` 主控。
- `deps/manifest.json` 新增 `R5-shots`、`R5-director`；`zyx_version` 升至 1.8.0。
- 安装器与豆包上传包随仓库更新，内置技能数从 16 变为 18。

### 边界
- 导演层只做镜头层方案，不做灯光/调色系统、剪辑节奏与声音、具体影片判读。
- 保留 `ai-camera-shots` 与两位 MIT 上游的 `LICENSE` / `UPSTREAM.md`；不把上游 references 复制进 `video-studio`。

## 1.6.1 — 2026-11-27

### 修复 · FC-001 汇洲智能案例暴露的三类偏差
- 新增 `ashare-four-dim-decision/references/failure-cases.md`：完整记录 2026-11-23 方案（代码 002057 错位 / 漏摘帽复牌催化 / 给出一字板不可能成交的低吸价）与实际走势，含逐日数据、结果核算、六条错误与根因。
- `ashare-four-dim-decision/SKILL.md` 新增「标的资格预筛（五问）」：名称-代码-行情三向核对、30 日事件扫描、一字板可买性判定、流动性与连板位置；流程第 5 步前置该预筛。
- 闸门由 5 条扩为 7 条：第 6 条「可买性（前一日一字板 → 本轮作废）」、第 7 条「事件驱动（摘帽复牌/异常波动/连续龙虎榜 → 仓位上限 10%）」。
- 红线新增三条：代码未三向核对不得写入执行表；一字板标的不给低吸买点；闸门命中不得输出价位。
- 候选标的表新增「代码核验」「可买性」两列，闸门检查表补两行。
- `scripts/score.py` 新增 `--locked-limit-up`（本轮作废、仓位 0）与 `--event-driven`（仓位上限 10%）两个闸门开关，规则从文档变为可执行。

## 1.6.0 — 2026-11-27

### 新增 · R8 投资决策
- 新增 `ashare-four-dim-decision`（总控）与四个子技能：`ashare-sentiment-cycle`（情绪偏好周期）、`ashare-theme-wind`（市场风口研判）、`ashare-capital-flow`（资金流向追踪，含大宗与暗盘资金）、`ashare-technical-structure`（技术结构分析）。
- 面向 A 股 2–4 周波段，其建仓时点与纪律部分可用于超短线：先判市场状态（单边趋势 / 震荡结构 / 题材亢奋 / 退潮冰点 / 系统性风险）取**动态权重**，四维打分 → 一致性系数 → **一票否决闸门** → 仓位映射 → 输出精确到**日期 + 盘中时段**（09:15-09:25 / 09:30-10:00 / 10:00-11:00 / 14:30-14:50）的动作与触发条件。
- `scripts/score.py`：确定性加权与一致性校验，避免手算漂移；支持 `--trend up|range|down`、`--index-broken`、`--state`、`--json`。

### 路由与清单
- `zyx` 由七类扩为八类，新增 R8「投资 / 股票 / 波段 / 超短线」路由与触发词（投资建议、买哪只、几点买、什么时候卖、仓位、做波段、打板、复盘、暗盘资金、止损）。
- `deps/manifest.json` 登记 R8 与 4 个子技能（`source=bundled`），`zyx_version` 同步 1.6.0。
- `route.sh` 新增 `invest`；`route-selftest.py` 覆盖升至 9 项（新增路由 + 未知类型拒绝）。
- `references/routing-table.md` 补 R8 判定信号、边界与衔接段；R5 行「投资决策不归这里」改为「走 R8」。

### 边界
- 投资类只产出研究性操作方案：不代下单、不承诺收益、不隐藏风险；资金量 / 交易周期 / 风险偏好不明时先问清再给方案。

## 1.5.0 — 2026-11-25

### 第一性原理审计修复
- **安装器原子化**：`scripts/install.sh` 不再先 `rm -rf` 目标目录；改为 stage 复制 → 旧目录备份 → rename 替换，替换失败自动恢复旧版。备份落在 `~/.zyx-backups/install-<时间>-<pid>/`，可用 `ZYX_INSTALL_BACKUP` 覆盖。
- **路由 fail closed**：`route.sh` 在目标蒸馏器缺失时返回退出码 2，不再“打印未检测到但返回 0”；调用方不会把未解析当成已解析。
- **Context Card 防覆盖**：`wiki.py context --install` 不只检查 `SKILL.md`，同名目录或同名文件只要不是 ZYX 托管卡就整体拒绝；`use/init/mount` 刷新旧卡失败时只警告，不回滚主操作。
- **macOS 调度**：`env-registry.sh` 在 Darwin 上优先 `launchd`，避免 cron 受 TCC/省电策略影响不执行；systemd 单元路径加引号。
- **Look Gate 能力检查**：`doctor.sh` 不再只查 `chromium`/`soffice` 二进制名，改为检查 `chromium` 或 Playwright、`libreoffice` 或 `soffice`，按能力而不是按命令名判断。
- **`sync-hosts.sh --list-hosts`**：只列候选目录，不再逐个调用安装器。

### 新增
- `scripts/route-selftest.py`：七类路由映射 + 未知类型拒绝，8 项；`doctor --full` 自动执行。
- `wiki-selftest.py` 增至 43 项：补“已有非托管同名目录”“同名文件”两类 Context 冲突用例。
- `doctor.sh` 新增第 12 段路由自测。

### 验证
- `wiki-selftest.py` 43/43；`route-selftest.py` 8/8；`look-selftest.py` 6/6；`doctor --full` 全部就绪。
- 原子安装实测：旧目录含自定义文件时被完整备份，新版本正常落位。
- launchd 分支用 fake `uname`/`launchctl` 模拟注册，plist 与 state 均生成。
- macOS 真机仍未接通（`SANDBOX_UNAVAILABLE`），Bash 3.2 与 launchd 未在真机复跑。

## 1.4.1 — 2026-11-24

### 修复
- **macOS 自带 Bash 3.2 兼容**：`scripts/install.sh` 不再用 `mapfile`（改为 `while read` 收集数组）；`artifact-dir.sh` 不再用 `declare -A`（改为 `case` 映射）。此前在 macOS 默认 shell 会直接报错。
- `deps/manifest.json` 的 `host_dirs` 补 `~/.codex/skills`，与 Context Card 的目标目录一致。

### 新增
- `scripts/sync-hosts.sh`：一条命令把内置 Skill 同步到本机所有已存在的宿主目录，复用 `install.sh` 并逐个自检；兼容 Bash 3.2。

### 验证
- Linux 上 `install.sh`、`sync-hosts.sh`（8 个宿主）、`doctor --full`、两个 selftest 均通过。
- macOS 真机尚未接通（`SANDBOX_UNAVAILABLE`），Bash 3.2 兼容写法未在真机复跑；接入后应执行 `bash scripts/sync-hosts.sh` 复验。

## 1.4.0 — 2026-11-24

### 新增
- **Context Card（状态投影技能卡）**：`wiki.py context [--install|--remove]` 把 R7 活动库投影成 `zyx-context/SKILL.md`，装进 `~/.agents/skills` 与已存在的宿主目录；`use` 切换活动库时自动刷新托管卡，换 agent 不失忆。只覆盖带 managed 标记的卡，拒绝覆盖用户同名技能。
- **Look Gate（视觉验收）**：`scripts/look.py` 把 HTML / PPTX / PDF / 视频 / 图片渲染成 `look.png` contact sheet，写 `look.json` 与 `MANIFEST.md`；`shared/quality/visual-acceptance.md` 规定“agent 亲自看图才算验收”。缺渲染工具时明确报错，不冒充已验证。
- **Omarchy 只读握手**：`scripts/omarchy-bridge.py status` 报告 Omarchy 版本、主题、默认 agent、共享 skills 目录，以及 ZYX/R7/context 卡是否就位；`--install-context` 一条命令装卡。不写系统配置、不新增 R8 路由。
- **Look 自测** `scripts/look-selftest.py`：目录拼图 / JSON / MANIFEST / unsupported / 缺失文件 6 项；`doctor --full` 调用。
- **回归用例** E19–E21：视觉产物先看后交、context 跨宿主、Omarchy 握手不抢路由。

### 变更
- `wiki-selftest.py` 由 34 项扩为 41 项（context 预览/安装/幂等/防覆盖/移除/换库刷新）。
- `artifact-dir.sh` 白名单加 `look`；`qa-audit.md` 加视觉验收必过项。
- `wiki-vault` metadata 版本 1.2.0；`zyx` 版本 1.4.0。

### 边界
- Look Gate 依赖 chromium/playwright、libreoffice、pdftoppm、ffmpeg、Pillow/ImageMagick；缺工具时在 MANIFEST 标“未做视觉验收”，不得宣称已验证。
- Omarchy 只做握手；`/usr/share/omarchy` 只读，`~/.agents/AGENTS.md` 不自动写。

## 1.3.0 — 2026-11-24

### 新增
- **豆包 personal agent 适配**：`wiki.py where`（库名/根/主题，`--json` 机器读）与 `wiki.py brief`（≤600 字简报：规模/最近日志/热缓存，`--with-lint` 带巡检摘要），供豆包侧记忆注入与会话开头加载。
- **豆包环境默认库根**：检测 `DOUBAO_*` 运行时或 `~/Doubao` 存在时，`wiki init` 默认落 `~/Doubao/wiki/<slug>`；`ZYX_WIKI_HOME` 可覆盖，其他宿主维持桌面 `zyx-output/wiki`。
- **技能上传打包脚本** `scripts/package-doubao.sh`：把技能目录打成 `SKILL.md` 位于 zip 根目录的包，供豆包 PC「我的技能 → 上传技能」直接拖入；打包时校验 YAML name/description，排除 `state/`、`__pycache__`。
- **「知识库管家」人设卡** `docs/doubao/personal-agent-profile.md`：可直接粘贴的人设指令、开场白、快捷指令与挂载验证步骤。
- **结合说明** `skills/wiki-vault/references/personal-agent.md`：技能/记忆/定时任务/分发四层落地、安装步骤、移动端回复规范、隐私与边界。
- **回归用例** E17–E18：豆包侧会话开头 `brief`、库位置记忆与默认路径。

### 变更
- `wiki-selftest.py` 由 31 项扩为 34 项（新增 `where`、`brief`、`brief --with-lint`）；`wiki-vault` metadata 版本 1.1.0。
- R7 文档补豆包小节；README 补安装与用法；`wiki-vault` SKILL 增加 `where/brief` 命令。

## 1.2.0 — 2026-11-24

### 新增
- **R7 长期知识库路由** `wiki-vault`（随仓库内置）：借鉴 Karpathy LLM Wiki 模式，`raw/` 只读原料层 → `wiki/` 增量编译成互为链接的 Obsidian Markdown（摘要/实体/概念/对比/综述页），维护主索引、活动日志、会话热缓存与全库综述；承接建库、摄入编译、库内问答、健康巡检四类操作。
- **挂载已有 Obsidian 库**：`wiki.py mount <slug> <路径>` 只登记路径并检测结构，不搬动、不重命名、不重构用户既有目录；缺结构默认不写，用户同意后才 `--provision` 补缺失骨架；知识放别的目录名时可用 `--wiki-dir` / `--raw-dir` 指向既有目录。
- **单写锁与禁并行**：写操作前必须 `lock`，脚本对未持锁写入（退出码 5）与他人持锁（退出码 3）直接拒绝；锁为会话租约（`WIKI_SESSION_ID` 区分会话），默认 12 小时视为陈旧，可 `--force` 接管。
- **健康巡检** `wiki-lint.py`：扫描断链、缺页（被提及 ≥3 次却无独立页）、孤儿页、仅索引引用、frontmatter 问题、索引覆盖、废弃页仍被引用、陈旧页、过薄页与矛盾标记；只读、退出码恒 0。
- **库注册表** `state/vaults.json` 与活动库切换 `use`：多会话统一写同一个库；运行态不进发布包、不污染 Obsidian 图谱。
- **检索与归档闭环**：`wiki.py search` 库内全文检索（可按类型过滤）、`backlink` 幂等回链、`new-page --link-to/--backlink` 建页即互链、`archive` 把问答结果归档为对比/综述页并自动回链与写日志。
- **晋级自查** `promote-check`：只读检查来源/可信度/关联/可执行步骤/边界五项，作为交 R3 前的候选筛查，不阻断流程。
- **lint 增强**：补按类型必填字段（source_file/date_ingested/entity_type/confidence/cluster/date）、目录与 type 一致性、活动日志格式检查；新增可选 `--exit-code` 供批处理，默认仍恒 0。
- **可选模板** `assets/templates/`：五类页面模板（纯 Markdown，不内置插件配置）。
- **端到端自测** `scripts/wiki-selftest.py`：31 项覆盖建库/锁/并发/重复/回链/归档/检索/lint/挂载/sync；`doctor.sh --full` 自动调用。
- **回归用例** E11–E16：R7 路由判别（vs R3/R1/R2）、挂载不重构、单写并发拒绝、巡检不设覆盖度闸门、检索归档、晋级自查。

### 变更
- zyx 路由从六类扩为七类；路由表、产物布局（`wiki/<slug>/`）、`artifact-dir.sh`（白名单加 `wiki`）、`route.sh`（`wiki` 分支）、doctor 自检（知识库段）同步更新。
- README 补 R7 定位、布局、调用示例与 FAQ；研究方案 `docs/research/karpathy-wiki-integration.md` 记录决策。

### 预留（未实现）
- **知识库 git 同步写接口**：契约见 `skills/wiki-vault/references/sync-interface.md`；只同步 `wiki/`、`schema.md`，不同步 `raw/`；默认 dry-run、冲突不自动合并、推送前强制脱敏与单独授权。`sync --status` 已实现为只读本地检查；`--pull` / `--push` 仍返回「未实现」（退出码 2），不产生任何远端动作。

## 1.1.0 — 2026-11-24

### 新增
- **声明式依赖清单** `deps/manifest.json`：统一登记 R1–R6 与可选达尔文的来源类型（git/npx/bundled）、安装命令、必需/可选、子技能归属；doctor / updater / install 脚本共用这一份事实源，不再在脚本里硬编码依赖数组。
- **一键安装器** `scripts/install.sh`：识别宿主 skills 目录（`--dir` 指定、`--list-hosts` 列出、`--install-deps` 同时装外部 git/npx 依赖），复制全部内置 Skill 后自动跑 doctor 自检。
- **内置 R5 七子技能与 R6 迭代器**：`screenplay-development`、`short-drama-screenwriter`、`manju-character-library`、`manju-scene-library`、`cinematic-fight-direction`、`micro-expression-video`、`manju-production-pipeline`、`f2r-feedback-iteration` 随仓库打包，外部宿主可复现 R5/R6 能力。
- **完整性校验** `check-integrity.py`：扫描 Skill 内 Markdown 链接与行内代码引用的本地文件，报悬空引用与缺失 SKILL.md；纳入 doctor 自检。
- **清单读取器** `deps.py` 与共用库 `lib-common.sh`：宿主目录探测、依赖行、git 仓库清单统一从 manifest 读取；内置兄弟技能优先在 zyx 同级目录解析。
- **回归用例补充**：依赖缺失降级（E7）、版本 behind/ahead 与远端不可达（E8）、产物命名与脱敏（E9）、模糊信号裁决（E10）。

### 优化
- **doctor 自检覆盖**：按清单逐项检查必需/可选依赖；补 R5 子技能检查（消除假阳性）；新增文件完整性段；`--online` 可选做上游网络可达性检查。
- **updater 健壮性**：git 依赖从清单读取；连续失败阈值改为 `ZYX_FAIL_THRESHOLD` 可配置（默认 3）；自身版本比对补远端 HEAD SHA 记录（版本号 + SHA 双口径）。
- **文档对齐**：README 安装段对齐 `skills/` 实际布局，补 Doubao 用户技能目录路径；SKILL.md 描述分层为生产路由触发与运维指令；路由表/产物规范指向 manifest 与预留远端接口说明。

### 预留（未实现）
- zyx 自身远端**自动快进覆盖**：版本号 + SHA 比对已接入；自动覆盖运行中的 zyx 目录仍需人工确认，未启用。
- 远端产物 fetch/commit 接口：待有远端产物仓库后补，推送前强制脱敏与质检清单。

## 1.0.2 — 2026-11-24

### 新增
- **zyx 自身远端版本比对**：拉取远端 `skills/zyx/SKILL.md` 版本号与本地比对，输出最新 / 落后 / 超前；结果落盘 `state/self-version.json`，纳入 drift 报告与 doctor 自检。自身快进覆盖仍预留，落后时提示人工确认。
- **doctor.sh 补全**：探测目录与 updater 对齐并支持 `ZYX_EXTRA_SKILL_DIRS`；跨宿主探测 dbs；新增 R5 video-studio、R6 f2r 可选依赖检查；新增「zyx 自身版本」自检段。
- **远端分支回退**：自身版本抓取按 `ZYX_BRANCH`（默认 main）→ master 顺序回退，避免过渡期 404 误判。

### 优化
- 失败计数改用 Python 读写 JSON，保证状态文件格式合法；drift 报告同步改为 JSON 解析。
- `route.sh` 探测目录与 updater 对齐并支持环境变量追加。
- 清理 updater 中的死代码；README 补充 `ZYX_REPO` / `ZYX_BRANCH` / `ZYX_EXTRA_SKILL_DIRS` 环境变量说明。

## 1.0.1 — 2026-11-24

### 新增
- **R5 内容生产路由**：新增 `video-studio` 影视制作聚合层，内部路由到剧本开发、竖屏短剧编剧、人物设定库、场景库、动作/打斗分镜、微表情视频参数、全流程生产 SOP 七个子技能。
- **R6 产物迭代路由**：已有产物（Skill / MD 文档）二次修改迭代指向 `f2r-feedback-iteration`，可联动 `dbs-resonate` / `dbs-ai-check`。
- **自检脚本** `scripts/doctor.sh`：输出就绪状态、缺什么、怎么补（同仓颉 doctor 思路）。
- **桌面目录跨平台探测** `scripts/desktop-dir.sh`：按「系统桌面 → 文档目录 → `$HOME/zyx-output`」回退，路径不写死宿主。
- **规范产物目录脚本** `scripts/artifact-dir.sh`：给定来源 + 产物名 + 可选日期，返回规范目录并可创建，统一命名与 slug 化。
- **evals/ 回归用例**：人 / 行业 / 长内容 / 当下问题 / 内容生产 / 产物迭代各一条路由裁决用例。
- **CHANGELOG.md**：建立版本变更记录。

### 变更
- **R3 衔接段**：无文字稿时先走 `dbs-video-extract` 或本地转写，拿到文字稿后再进仓颉。
- **updater.sh 扩充**：探测目录清单扩充并支持 `ZYX_EXTRA_SKILL_DIRS` 环境变量追加；新增失败计数、连续 N 次失败下次对话提示、`--check-drift` drift 报告；zyx 自身版本检查预留 `ZYX_REPO` 远端比对接口。
- **shared 底座标注**：六个 shared 文件头部补「引用方与挂载阶段」。
- **产物规范**：补 `video/`、`f2r/` 来源子目录；补隐私与脱敏边界。
- **README**：补人物蒸馏、行业蒸馏、拆书诊断、生意诊断、直接生成编导脚本五类日常调用示例；更新三层结构与自检/更新说明。

### 安全 / 质检
- `quality/qa-audit.md` 把「发布前脱敏」列为必过项：脱敏未过禁止发布/外发。

### 预留（未实现）
- zyx 自身远端**自动快进覆盖**：版本比对已在 1.0.2 接入；自动覆盖运行中的 zyx 目录仍需人工确认，未启用。
- 远端产物 fetch/commit 接口：待有远端产物仓库后补。

## 1.0.0 — 2026-11-23

### 新增
- **zyx 入口薄壳**：`SKILL.md` 路由流程 + `references/routing-table.md` 判定表，把人 / 行业 / 长内容 / 当下问题分别转发 R1 女娲、R2 大师、R3 仓颉、R4 dbs。
- **三层软融合**：第 1 层 zyx 入口；第 2 层三个独立蒸馏器 + dbs 家族；第 3 层 `shared/` 共享底座。
- **共享底座**：增量认知校验、三重交叉验证、质检与审计清单、来源可信度分级、产物目录规范、Darwin 式压测口径。
- **脚本**：`route.sh` 路由解析；`env-registry.sh` 首次触发环境探测与后台周检注册（cron / launchd / systemd，幂等）；`updater.sh` 静默快进更新（ff-only + 浅克隆兜底 + 旧 HEAD 备份，dbs 只比对不覆盖）；`check-updates.sh` 兼容封装。
- **定时周检**：每周日 18:00 云端触发上游更新检查。
- **产物规范**：`references/artifact-layout.md` 目录结构、命名与收口回传清单格式。
- 达尔文 `darwin-skill` 作为第 3 层压测底座依赖装入各宿主。
