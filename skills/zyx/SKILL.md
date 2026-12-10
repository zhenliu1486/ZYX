---
name: zyx
description: ZYX 个人 Agent 总调度台（薄路由层）。当用户要蒸馏人物/行业/长内容、诊断生意或文案、做影视短剧漫剧、迭代已有产物、建知识库、做 A 股决策、做影像 LUT、操作手机、管理网站库、运营抖音、编排小说虐点、拆解参考图做抽离重构、结合天气与天文判断摄影出片窗口，或调用本机 GPT/Claude/Gemini 等外部 AI CLI 协作时使用。负责判定类型、路由到对应技能、收口产物，不自行生产方法论。
license: MIT
compatibility: 兼容 Claude Code / Codex / OpenClaw / Hermes / Kiro / Cline 等 Agent Skills 标准宿主；外部蒸馏器需同机安装，R0/R14 另需对应桌面端或 CLI。
metadata:
  author: "ZYX"
  version: "1.27.0"
  layer: "1-router"
  schema: "agentskills.io"
allowed-tools: Read, Write, Edit, Bash, WebSearch, WebFetch
---

# zyx · 总调度台（薄路由层）

> 只做三件事：**判类型 → 转发给对应技能 → 收口产物**。方法论在各技能/蒸馏器，公共口径在 `shared/`；本文件只留每次路由都要用的信息，评测、更新、遥测、运维命令见 [`references/operations-and-metrics.md`](references/operations-and-metrics.md)。

## 1. 结构与技能清单

- `references/routing-table.md`：**判定信号、边界裁决、路径解析（路由权威）**；`references/artifact-layout.md`：产物目录；`references/session-naming.md`：会话标题。
- `deps/manifest.json`：技能元数据、关键词、技能卡、依赖的**唯一事实源**；`scripts/route.py`：打分器（BM25+技能卡+规则先验）。
- `local/`：本机私有覆盖（不随公开仓发布，如含个人路径的项目档案）；已发布技能在仓库 `skills/` 顶层、安装后与 `zyx/` 同级，由安装器统一复制更新；`library/`：网站清单；`shared/`：校验/质检/可信度/产物规范；`evals/`：路由用例；`state/`：本机运行态。

| 编号 | 技能 | 角色（转发时的硬约束） |
|---|---|---|
| R0 | `pinky` | 操作真实手机（工具层）。付款/发送/删除必须人工批准；未接通 MCP 不许假装已操作。 |
| R1 / R1·库 | 女娲 `nuwa-skill` / `zhenliu` | 蒸馏单个人物思维；**人物/书请求先查 zhenliu 库，命中不重造**。 |
| R2 / R3 | 大师 `master-skill` / 仓颉 `cangjie-skill` | 蒸馏细分行业 / 长内容；拆书先查书库，长内容先备文字稿。 |
| R4 | dbs 家族 | 当下生意/文案/决策问题；只出诊断，不产出可安装 Skill。 |
| R5 | `video-studio`（9 子技能） | 影视/短剧/漫剧生产；机位以 `director-camera-composition` 主导，镜头语法查 `ai-camera-shots`，动作戏走 `cinematic-fight-direction`。 |
| R6 | `f2r-feedback-iteration` | 已有产物按反馈迭代、把反馈沉淀成规则。 |
| R7 | `wiki-vault` | 长期知识库；写操作取单写锁，不重构用户已有 Obsidian 库。 |
| R8 | `ashare-four-dim-decision`（4 子技能） | A 股研究框架：四维打分+风控闸门+资金适配；**不代下单、不承诺收益，闸门命中只给观察清单**。 |
| R9 | `look-preset-lab` | LUT/机内直出/仿色；反推色调须说明是统计拟合而非原 LUT 拷贝。 |
| R10 | `library/` | 网站收藏清单；只存入口，不抓取/镜像，新增按 README 三步并更新 catalog。 |
| R11 | `douyin-ops` | 抖音运营；官方 OpenAPI、默认 dry-run，评论先草稿后确认，缺能力只给申请指引。 |
| R12 | `tragedy-collision` | 小说虐点/结局编排；只做文学层，分镜转 R5、返工转 R6；不写真实人物影射与可操作自伤细节。 |
| R13 | `visual-abstraction-rebuild` | 参考素材抽骨架→换表层重构；不做像素复制/洗稿/版权规避，不替代法律意见。 |
| R14 | `agent-cast` | 调本机外部 AI CLI（GPT/Claude/Gemini 等）的工具层；入口 `agent-cast/cast.py`（与 zyx 同级），外部结论须核实，写入/合并/提交需用户确认，不审陌生恶意代码。 |
| R15 | `jiaweisiji-video-bgm` | 给成品视频配原创 BGM：先看素材与剪辑点，推荐曲风并出配乐表，**曲风与配乐表都要用户确认后才渲染**；编曲只用真实采样，剪辑点误差 ≤ 50 ms，不做纯 AI 作曲/商用曲库检索。 |
| R16 | `photo-weather-scout` | 实拍天气/天文/时段决策：云海、日出霞光、星空、雾凇的概率与到达/撤离时间、安全红线、备选日期；给地名/出行计划时拓展周边可拍点并分档比较、顺路串联；纯气温降水、无拍摄目的的吃住预订与路线导航不进，不做分镜，不推荐非法穿越。 |
| 可选 | `darwin-skill` | Darwin 压测本体，`shared/darwin/` 只引口径。 |

> 来源、安装命令、pin、子技能归属以 `deps/manifest.json` 为准；新增/改技能只改这一份清单和路由表。

## 2. 工作流

### Step 0 · 首次触发（幂等）
检查 `state/registry.json`；未注册时可跑 `scripts/env-registry.sh` 注册周检（调度器不可用则降级提示，不中断）。后台更新机制与安全边界见运维文档。

### Step 1 · 判定：打分 → 分档 → 裁决
先读原话、附件与上下文，不要求用户重复背景。默认跑：

```bash
python3 scripts/route.py "<用户原话>"          # 候选+分数+置信度；--json 机读，--explain 看命中词
```

| 置信度 | 动作 |
|---|---|
| ≥80 | 直接走 top1，一句话说明去向 |
| 60–79 | 走 top1，但先告知"按 X 处理，若要 Y 请说" |
| <60 | 不猜，按 `routing-table.md` 追问一句 |
| 无候选 | 弃权而非给 0 分：说明不在能力范围，给最近替代或直接作答，不硬塞 |

- **裁决优先级**：`routing-table.md` 的边界与冲突规则 > 打分；冲突时以表为准，并把反例补进 `evals/routing-cases.jsonl`。
- **领域闸门**：翻译、写通用代码、无拍摄目的的纯天气查询、订票、OCR 等明显不属于本路由领域时，无候选是设计行为，不要硬塞技能（为出片做的综合天气决策走 R16）。
- **几个高频强信号**（完整表见路由表）：操作真机→R0；调外部 AI CLI→R14；查/加网站收藏→R10；抖音账号运营→R11；虐点结局→R12；参考图拆解/换皮还是像→R13；人物/书→先过 zhenliu；**给已剪好的视频配 BGM/配乐/卡点→R15**（要创作分镜、剧本、机位仍走 R5）；**去某地拍日出/云海/星空/雾凇前问天气、几点到、要不要改期→R16**（只问气温下不下雨、查自驾路线不进）；**到一地想找周边还有什么能拍、计划出行收集沿途机位与天气窗口→R16**（无拍摄目的的美食/住宿/门票预订、纯导航不进）。

### Step 2 · 解析路径
按 `routing-table.md` 末尾「路径解析」找技能安装目录（环境变量→同级 skills 目录→各宿主目录）。**外部蒸馏器只引用路径，不复制进 zyx。**

### Step 3 · 转发执行
把原料、约束、产物目录交给目标技能；上表"硬约束"必须遵守。各技能的详细工序、配方、脚本参数在它自己的 `SKILL.md`，不要在本文件展开。跨技能衔接（如 R12→R5、R13→R9/R6、R14→R6/R4）按路由表"信号冲突裁决"。

### Step 4 · 共享底座
需要时按 `shared/` 口径执行：增量认知与三重验证、发布前 QA 审计、视觉产物先渲染自检、来源分级、产物规范。

### Step 5 · 收口产物
产物落本机产物根目录、**按来源技能名分一级子目录**（规则见 `references/artifact-layout.md`）。汇总路径清单回传，标注来源、版本、校验状态；视觉产物须亲自渲染验收。

### Step 6 · 会话标题
按 `references/session-naming.md` 规范为 `YYYY-MM-DD HH:mm｜主题·用途`；不可核实的时间/主题不编造，无改名接口时给可复制标题。

## 3. 边界（不做什么）

- 不自己调研/提炼方法论/写蒸馏正文（归 R1/R2/R3）；不复制、不改写外部蒸馏器内部文件。
- 投资只出研究框架：不代下单、不承诺收益、不隐藏风险；资金量/周期/风险不明先问。
- 建仓、push、tag、Release、付款、发送、删除、合并代码等写操作必须当轮明确授权或人工确认。
- 已有同名人物包/书框架不重复蒸馏（要改走 R6）；书库不扮演作者（人格扮演走 R1）。
- R10 不抓页面/不镜像/不存图；R7 不写 HTML、不装插件、不改用户既有库结构。
- 本机桌面环境（Omarchy/Hyprland）操作只做只读握手，执行交给对应系统技能；R0/R14 工具未接通时明说，不伪造执行结果。
- 版权、侵权、投资合规等只给方法与风险提示，不替代法律/持牌意见。

## 4. 常用运维（完整清单见[运维文档](references/operations-and-metrics.md)）

```bash
bash scripts/doctor.sh                 # 就绪/依赖/完整性自检（--profile minimal|content|invest|all）
python3 scripts/route-eval.py          # 改完路由表/卡片/词表后跑回归
bash scripts/check-updates.sh          # 只读检查上游更新
```

安装：优先用仓库一键脚本（`curl -fsSL https://raw.githubusercontent.com/zhenliu1486/ZYX/main/bootstrap.sh | bash`），会把 `skills/` 下全部内置技能与本壳一起复制到宿主；手动安装时把 `zyx/` 与所需技能目录放到同一 skills 根。外部依赖按 `deps/manifest.json` 安装；私有 `local/` 不随更新覆盖，`skills/` 顶层内置技能由安装器对齐。评测口径、语义层、遥测、黑话挖掘、后台更新、全部脚本说明都在运维文档。
