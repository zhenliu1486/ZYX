# 运维、评测与遥测（低频参考）

> 本文件从 SKILL.md 下沉，只在安装自检、改路由、看遥测、排查更新时按需读取，不参与每次路由。
> 路由判定与边界以 `routing-table.md` 为准；技能元数据唯一事实源是 `deps/manifest.json`。
>
> **是否保留/降级/删除自研打分器**：按 [`router-ab-plan.md`](router-ab-plan.md) 用真实流量与纠错数据决策，样本不足前不删代码。
>
> **工具层要不要 MCP 化**：见 [`mcp-migration-assessment.md`](mcp-migration-assessment.md)（R11 优先，路由与创作方法论不迁移）。

## 5. 后台静默更新机制

- **首次自注册**：首次调用 zyx 时 `env-registry.sh` 探测环境并注册周检任务，之后在后台持续运行；注册状态在 `state/registry.json`，重复调用幂等不重复注册。
- **静默更新器** `updater.sh`：每周日 18:00（或手动）执行：
  1. 对清单内 `source=git` 的蒸馏器（女娲/大师/仓颉；达尔文可选）做 `--ff-only` 快进更新；更新前备份 HEAD 到 `state/backup/`。**三重保护**：本地有未提交改动 → 跳过；本地存在"远端任何分支都没有的提交"（fork/本地定制/打过补丁）→ 跳过且不改写；只有"干净 + 无本地提交"才允许快进。
     判定的坑：浅克隆下 `rev-list origin/branch..HEAD` 会把基线提交也算成"本地领先"（实测 2 vs 0），导致装完就永不更新。1.15 起先 `fetch --unshallow` 补全历史，再用 `git rev-list --count HEAD --not --remotes` 判定。
  1b. **依赖锁**：每轮更新后把每个 git 依赖的实际 HEAD 写进 `state/deps-lock.json`；manifest 里可给依赖填 `pin`（完整 sha），`record_lock` 发现与 pin 不一致会在日志里提示（只提示不阻断），`doctor.sh` 会打印锁状态。
  2. 检查 **zyx 自身版本**：拉取远端版本号与 HEAD SHA 同本地比对，输出最新/落后/超前；落后时提示人工确认更新，自身快进覆盖仍预留不自动执行。仓库与分支可用 `ZYX_REPO` / `ZYX_BRANCH` 环境变量覆盖。
  3. dbs 家族只比对官方版本并记录差异，不批量自动覆盖（目录式安装，由 dbs-update 处理）。
  4. 失败计数写入 `state/fail-count.json`；连续失败达阈值（`ZYX_FAIL_THRESHOLD`，默认 3）在下次对话提示；`--check-drift` 输出 drift 报告。
- **日志**：更新过程写入 `state/updater.log`；`--silent` 模式不在前台打印。
- **安全边界**：只快进本地已有仓库，不删除未提交改动、不访问远端写接口、不推送内容；非快进失败自动保留现状。手动只读检查可运行 `bash scripts/check-updates.sh`；环境就绪/缺项/完整性可运行 `bash scripts/doctor.sh [--online]`。

## 5b. 评测口径（为什么不能只看一个分数）

四套用例、三项指标，各自回答不同问题：

| 用例/指标 | 回答的问题 | 当前基线 |
|---|---|---|
| `evals/routing-cases.jsonl`（基础集） | 常见说法能不能命中 | Hit@1 100%（32 条已装） |
| `evals/routing-adversarial.jsonl`（对抗集） | 近似技能之间能不能分辨 | Hit@1 100%，分差中位数 0.83 |
| `routing-holdout-adversarial.jsonl` / `routing-holdout-2.jsonl`（留出集） | 没调过参的说法还能不能对 | 100% / 83%（技能卡上线后） |
| `route-stability.py` | 同一句话换个说法会不会跳 | 98%（扰动很轻，只测字面鲁棒性） |
| `route-calibrate.py` | 说 80 分是不是真有 80% 准 | ECE 0.09，80+ 桶实际 95% |

读数注意三件事：

1. **基础集全对不等于路由好**。它饱和之后任何改动都是 100%，失去信号；要看向对抗集与留出集。
2. **调过参的集不能当验证集**。改完再看一眼同一批用例只是"有没有改坏"，泛化水平必须用没参与调参的留出集测。拿留出集调参一次，它就不再是留出集。
3. **技能卡比堆关键词更能泛化**。卡片用"该不该割肉""节奏太慢"这类通用说法覆盖技能，等于给每个技能补了一份高质量词表；而按用例逐条加词只是过拟合。

## 5c. 第二层语义的实测边界（别高估它）

`route-rerank.py` 有两种后端：

- `lexical`（零依赖）：`deps/concepts.json` 的概念覆盖 + 卡片词覆盖 + 字符 3-gram。
- `vector`（可选）：`~/.zyx-models/bge-small-zh-v1.5`（23MB 量化 ONNX）+ onnxruntime，CPU、无 torch。装了自动用，没装自动退回 lexical。

**实测（三组，全部是首次运行）**：

| 组 | 说明 | BM25 | 概念层 | 向量层 |
|---|---|---|---|---|
| D（20 条） | 概念表按它写的 | 60% | 95% | 80% |
| E（12 条） | 写完后新建、未调参 | 42% | — | 50% |

结论要说清楚：**概念层在 D 上的 95% 不算数**，因为概念表是照着那 20 条写的；换成全新一组 E，向量层也只有 50%。原因不是模型不行，而是三个条件同时不利：22 个技能的极小库、量化小模型、80–120 字的短卡片。

所以 `--semantic` 默认**关闭**，只在低置信（<70）时作为"参考"出现，不自动改判。

### 5c.1 语义卡（v1.18）：把整卡换成"问法原型"

整张技能卡是说明书口吻（"用于……的场景"），用户的问法不是那个味道。所以每个技能写 5–8 条**真实问法**（`deps/utterances.json`），编码后取平均、归一，作为该技能的原型向量。

纯语义检索评测（不掺 BM25、不掺追问）：

| 组 | 整卡 hit@1 / @3 | 问法原型 hit@1 / @3 |
|---|---|---|
| D（18 条，已调过参） | 55.6% / 94.4% | 55.6% / 88.9% |
| **E（11 条，全新）** | **27.3% / 63.6%** | **54.5% / 90.9%** |

结论只有一句：**在没见过的说法上，原型把 hit@1 从 27% 拉到 54%，hit@3 从 64% 拉到 91%。** D 组持平，说明它不是靠"认识题目"赢的。

hit@3 能到 91%，意味着正确的技能几乎总在前三——所以低置信时的正确用法不是"猜一个"，而是**把 top3 摆出来让人挑一句**。`route.py --semantic` 现在就是这么做的。

再往上（top1 过半）需要更大的模型或真实日志积累的问法，靠调词表已经到顶了。

## 5d. 遥测：日志默认开着，但只在真实请求里长

`route.py` **每次决策都会写一行**到 `state/route-log.jsonl`（超过 5MB 自动轮转为 `.1`）。字段只有：时间、来源、原话（截断 240 字）、置信度、候选前 3、去向、耗时、版本。**不记上下文、文件路径、身份信息。**

关掉的办法：`--no-log`｜环境变量 `ZYX_ROUTE_LOG=0`。评测脚本（route-eval / stability / calibrate）内部一律带 `--no-log`，否则评测题会把真实数据冲淡——这一点写进代码而不是文档，因为人会忘。

为什么默认开：前面的教训是，路由只能在自己的评测集上自转——D 组被我调成第二个自己。真实请求才是唯一不会被我污染的样本。

看数据：`route-log.py` 给四个数——条数、低置信占比、无候选占比、来源分布。若来源里出现 `eval`，说明有批量脚本漏了 `--no-log`，脚本会直接告警。

**迭代循环**（这才是这一整套东西的用法）：

1. 攒够 50–100 条真实请求。
2. `route-log.py` 挑出低置信的原话。
3. 把其中**属于某个技能、但问法我没写过**的句子，补进 `deps/utterances.json`。
4. 重跑 `route-proto-eval` 与 `route-eval`，确认没有把别的技能挤掉。
5. 版本 +1，记录数字。

注意第 3 步的纪律：**只能补"用户真说过的"，不能补"评测集里出现过的"**。补评测集等于背答案，数字会好看，能力不会涨。

## 5e. 真实探测集（probe）：只当守卫，不当成绩

`evals/routing-probe.jsonl` 是"真用的时候踩到的坑"——不是设计出来的题，是跑真实场景时失败的句子，修完留在这里防止再坏一次。

它和前两套的本质区别：

| | 基础集 / 对抗集 | probe |
|---|---|---|
| 来源 | 设计（照着技能边界出题） | 使用（先失败，再看答案） |
| 用途 | 达标线 | 守卫 |
| 失败含义 | 路由器坏了 | 这条说法又退回去了 |

所以 `route-eval.py --suite probe` **永远返回 0**：它会告诉你哪条退化了，但不参与"通过/不通过"。把它设成达标线，等于用自己踩过的坑给自己打分。

这一版从 probe 里修掉的真问题：

1. **量词碎片**：查询侧丢"个镜/条视/部片"这类跨词边界 bigram（文档侧保留，避免误伤"条件/组织"）。修前"调一下这个镜头的景别"被全流程 SOP 以 8.50 抢走，修后回到 ai-camera-shots。
2. **同行/竞品**：douyin-ops 原来对"同行的号一般发什么"完全无候选——最常用的功能之一却认不出，补 keywords + 别名。
3. **数据诊断**："播得不好是不是标题问题"原来落到微表情，补"标题/播放/诊断/复盘"。
4. **疑问虚词**："为什/么不/别人/咋"不参与打分；"别人的号一条能爆几十万"从 director 回到 douyin-ops。

## 6. 运维指令（管理类，不参与生产路由触发）

以下命令属于安装、自检、更新等管理动作，与上面的生产路由分开，不在生产触发词里混用：

- 安装到当前宿主：把整个 `zyx/` 目录复制或软链到宿主 skills 目录（如 `~/.agents/skills/zyx`、`~/.claude/skills/zyx`、`~/.doubao/agent_mode/workspace/.user_skills/zyx`），外部依赖按 `deps/manifest.json` 的 `install` 字段逐个准备；`local/` 为私有覆盖层，更新不覆盖。（注：旧文档提到的 `scripts/install.sh` 当前仓库未提供，勿再引用；如需一键安装可后续补回。）
- 自检：`bash scripts/doctor.sh`（加 `--online` 额外检查上游网络可达性；加 `--profile minimal|content|invest|all` 按档位判定必需项，默认 minimal，不会因为没装女娲/大师/仓颉就判整体未就绪）。
- 路由：`python3 scripts/route.py "<原话>"`（`--json` / `--explain` / `--top N` / `--include-missing` / `--log`）。
- 路由回归：`python3 scripts/route-eval.py`（基础集 + 对抗集）或 `--suite adversarial` / `--include-missing`；改动路由表、技能卡、词表后必须跑。
- 变体稳定性：`python3 scripts/route-stability.py`（口语化/同义替换/加噪声，测 top1 不变率）。
- 置信度校准：`python3 scripts/route-calibrate.py`（分桶命中率 + ECE，无候选按"弃权"单独统计）。
- 冲突体检：`python3 scripts/conflict-lint.py`（余弦 ≥ 0.55 或触发语重复即报警，并给裁决建议）；`--all-hosts` 连同宿主其他技能只读扫描，只报"至少一方是 ZYX 技能"的冲突。
- 黑话挖掘：`python3 scripts/route-mine.py --max-conf 60`（从 `state/route-log.jsonl` 列出低置信原话，确认后写进 `deps/aliases.json`）。
- 产物交接：`python3 scripts/handoff.py [技能名]`（manifest 的 produces/consumes 决定上下游）。
- 路由遥测：`python3 scripts/route-log.py`（概览）｜`--top 20`（最常被追问的原话）｜`--clear`（清空并备份）。
- 语义卡：`deps/utterances.json`（每技能 5–8 条真实问法，向量取平均 = 该技能原型）。
- 纯语义评测：`python3 scripts/route-proto-eval.py --suite evals/routing-rerank-holdout.jsonl --mode proto`（`--mode card` 对比整卡）。
- 第二层语义（实验性）：`route.py --semantic "<原话>"`，低置信时给**语义 top3 候选**，或单独跑 `python3 scripts/route-rerank.py --backend auto "<原话>"`；模型状态 `python3 scripts/semantic.py --status`。
- 卡片漂移：`python3 scripts/card-drift.py`（发卡片后 `--update` 建基线；上游改描述会报 upstream 漂移）。
- 变体扩展：`python3 scripts/case-expand.py`（生成 candidates-*.jsonl，人工确认语义后再采纳，不要直接进评测集）。
- 调参：改 `deps/router-config.json`（分档阈值、让位系数、最小分、dropoff），`route.py --show-config` 查看；改完必须重跑三项指标。
- 路由遥测：`route.py --log` 会往 `state/route-log.jsonl` 追加"原话 / 置信度 / 选中技能"，用于日后回看误判。
- 视觉验收：`python3 scripts/look.py <产物> --out <目录>/look`；自测 `python3 scripts/look-selftest.py`。
- Omarchy 握手：`python3 scripts/omarchy-bridge.py status [--json]`；安装 context 卡 `python3 scripts/omarchy-bridge.py status --install-context`。
- 手动检查更新：`bash scripts/check-updates.sh`。
- 查看/注销后台注册：`bash scripts/env-registry.sh --status` / `--unregister`。
- 云端 Agent 没有本机调度器时，env-registry 会降级提示：在定时任务中心建一条每周日 18:00 的任务，命令为 `bash <zyx目录>/scripts/updater.sh --silent`。
