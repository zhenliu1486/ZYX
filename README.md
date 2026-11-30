# ZYX · Agent Skill 总调度台

一个薄壳路由入口 Skill：判断原料属于「人 / 行业 / 长内容 / 当下问题 / 内容生产 / 产物迭代 / 长期知识库 / 投资决策 / 影像 Look 预设」，转发给对应独立 Skill，统一收口产物；另外提供 R0 手机操作工具层（Pinky，可选）与 R10 本地资源库（网站收藏清单，`library/`）。被转发的蒸馏器保持独立、各自追上游 git 更新；公共校验、质检、可信度、产物规范与 Darwin 式压测抽成 `shared/` 共享底座。

## 一句话安装

把下面整行复制给任何能执行终端的 AI，或直接贴进终端：

```bash
curl -fsSL https://raw.githubusercontent.com/zhenliu1486/ZYX/main/bootstrap.sh | bash
```

GitHub 备用地址（同一文件，raw 域名不可用时用）：

```bash
curl -fsSL https://raw.githubusercontent.com/zhenliu1486/ZYX/main/bootstrap.sh | bash
```

国内镜像（固定 v1.9.0，**不要用 jsDelivr 的 `@main`，它会缓存旧版**）：

```bash
curl -fsSL https://cdn.jsdelivr.net/gh/zhenliu1486/ZYX@v1.9.0/bootstrap.sh | bash
```

只装技能本体、不装外部依赖：

```bash
curl -fsSL https://raw.githubusercontent.com/zhenliu1486/ZYX/main/bootstrap.sh | bash -s -- --no-deps
```

给能读网页 / 能执行终端的 AI，最稳的一句是带固定入口，而不是只报名字：

```text
读取 https://raw.githubusercontent.com/zhenliu1486/ZYX/main/SKILL.md ，按里面的步骤把 ZYX 装到本地。
```

这个 `SKILL.md` 是 `zyx-installer`，它会取仓库并运行 `bootstrap.sh`；它不会把 20 个技能压成一个。

> **根目录现在有一个 `SKILL.md`，但它只是安装器**：`name: zyx-installer`。它让只认根级 `SKILL.md` 的宿主/豆包上传器能找到入口，然后取仓库并运行 `bootstrap.sh`；它不会把 ZYX 变成单个技能。ZYX 仍是 20 个技能的多技能包，安装器会复制整个 `skills/` 树。豆包上传包与公开上架说明见 [INSTALL.md](INSTALL.md)。

## 仓库结构

```
ZYX/
├── SKILL.md                  # 根级安装器（zyx-installer，不是 ZYX 本体）
├── skills/
│   ├── zyx/                 # 第 1 层：入口路由调度台（薄壳）
│   │   ├── SKILL.md
│   │   ├── README.md         # 日常调用示例与自检/更新说明
│   │   ├── CHANGELOG.md
│   │   ├── references/       # 路由判定表、产物目录与回传规范
│   │   ├── library/          # R10 资源库：按主题存网站清单（摄影，后续可扩）
│   │   ├── scripts/          # 路由解析、自注册、静默更新、自检、look.py、omarchy-bridge.py
│   │   ├── shared/          # 第 3 层：共享底座（校验/质检/可信度/规范/压测）
│   │   └── evals/           # 路由回归用例
│   ├── pinky/                # R0 手机操作（Pinky 上游 SKILL + SETUP）
│   ├── video-studio/         # R5 影视/短剧/漫剧制作聚合层（内部路由 9 个子技能）
│   ├── director-camera-composition/ # R5 导演运镜/机位/构图（内置）
│   ├── ai-camera-shots/      # R5 镜头语言/分镜/转场（内置，MIT 上游）
│   ├── wiki-vault/           # R7 长期知识库（raw/ 只读 → wiki/ 编译）
│   ├── ashare-four-dim-decision/  # R8 投资决策总控（附 4 个四维子技能）
│   └── look-preset-lab/     # R9 影像 Look 预设库（机内直出 / LUT / 仿色）
├── docs/
│   ├── doubao/              # 豆包 personal agent 人设卡、公开上架材料
│   ├── research/            # 设计与决策记录
│   └── promo/               # 对外素材
├── assets/                  # 用户资产（不随技能安装）：canon-r6-look/ 预设、.cube、PSE 配方、菜单卡
├── bootstrap.sh             # 一行安装入口（curl | bash）
├── INSTALL.md               # 安装说明（含豆包上传包/公开上架）
├── scripts/install.sh        # 一键安装（清单驱动，默认装全部宿主）
├── scripts/verify-all.sh     # 一键体检（版本/清单/漂移/路由/就绪）
├── scripts/sync-hosts.sh     # 同步到本机所有已存在的宿主
├── scripts/package-doubao-installer.sh # 打成豆包「上传技能」可用的 zip
├── scripts/package-doubao-public.sh    # 打成公开上架用的单技能 zip
├── .gitignore
└── LICENSE
```

## 路由一览

| 原料类型 | 转发到 | 上游 / 来源 |
|---|---|---|
| 手机操作（点外卖/发微信/刷 App） | `pinky`（R0，工具层） | DIYgod/pinky（内置 SKILL；需另装 App/MCP） |
| 人（思维方式 / 名人 OS） | 女娲 `nuwa-skill` | alchaincyf/nuwa-skill |
| 细分行业 | 大师 `master-skill` | swaylq/master-skill |
| 长内容（书/视频/播客/课程/访谈） | 仓颉 `cangjie-skill` | kangarooking/cangjie-skill |
| 当下问题（诊断/文案/决策/协作） | dbs 家族 | dontbesilent2025/dbskill |
| 影视/短剧/漫剧/镜头设计 | `video-studio` 聚合层（含导演/镜头层） | 本仓库 `skills/video-studio` / `director-camera-composition` / `ai-camera-shots` |
| 已有产物二次迭代 | `f2r-feedback-iteration` | 本地打磨类子技能 |
| 长期知识库（个人/领域 Wiki） | `wiki-vault` | 本仓库 `skills/wiki-vault` |
| 投资 / 股票 / 波段 / 超短线 | `ashare-four-dim-decision`（+ 情绪/风口/资金/技术四子技能） | 本仓库 `skills/ashare-*` |
| 色彩预设 / LUT / 机内直出 / 仿色 | `look-preset-lab` | 本仓库 `skills/look-preset-lab` |

> R1–R4 为外部独立蒸馏器，需与本仓库 Skill 同机安装；R5 / R6 / R7 / R8 / R9 随本仓库提供；R10 是 `zyx/library/` 本地资源库（网站收藏清单），不委派外部技能；R0 `pinky` 技能随仓库内置，但要真正操控手机还需另装 Pinky 桌面端、连接手机并在宿主接入 MCP（见 [skills/pinky/SETUP.md](skills/pinky/SETUP.md)）。

## 安装

一键安装（默认装到本机所有已存在的宿主目录，一次对齐；外部蒸馏器另加 `--install-deps`）：

```bash
bash scripts/install.sh                 # 全部宿主 + 自检
bash scripts/install.sh --dir <目录>     # 只装一个
bash scripts/verify-all.sh              # 体检：版本 / 清单 / 漂移 / 路由 / 就绪度
```

装哪些由 `skills/zyx/deps/manifest.json` 决定，不是扫目录猜：`skills/` 下的实验稿、素材包不会被打包，也不会中断安装；退役的旧名字（如 `persona-hub`）会被自动移出并备份到 `~/.zyx-backups/`。

也可以手动复制：

```bash
cp -r skills/zyx ~/.claude/skills/zyx
cp -r skills/video-studio ~/.claude/skills/video-studio
```

其他宿主：`~/.openclaw/skills`、`~/.agents/skills`、`~/.codex/skills`，或对应 Agent 的 skills 目录。macOS 自带的 Bash 3.2 已做兼容；同步脚本见 `scripts/sync-hosts.sh`。安装器先备份旧版到 `~/.zyx-backups/` 再原子替换，不会把宿主里的旧 Skill 直接删掉。

依赖：Bash、git；仓颉本体另需 Python 3.10+ 与 PyYAML。首次调用 zyx 时会自动探测环境并注册后台周检（幂等）。

## 在豆包里安装：三种路径

**路径 1 · 有终端（真正一句话）**

```bash
curl -fsSL https://raw.githubusercontent.com/zhenliu1486/ZYX/main/bootstrap.sh | bash
```

装完 ZYX 会落到本地 skills 目录；豆包桌面端会自动读取本地技能（云电脑与本地电脑的技能列表不共用，云电脑要再装一次）。

**路径 2 · 豆包「上传技能」（一次上传，之后一句话）**

1. 下载 Release 的 `zyx-installer.zip`（可另存为 `ZYX-豆包安装器-v1.9.0.zip`；仓库内为 `dist/doubao/zyx-installer.zip`）。
2. 豆包 PC →「技能 · 连接器 · 伙伴」→「我的技能」→「上传技能」→ 拖入 zip。
3. 新开对话说「帮我安装 zyx」；安装器会运行 `bootstrap.sh`，装完 20 个技能。

**路径 3 · 公开上架（所有豆包用户可见）**

豆包开放平台「公开上架」需要企业资质认证，ZIP ≤16 MB、≤1024 条目、单文件 ≤2 MB，平台运营审核通常 3 个工作日。上架后用户可在「豆包推荐」搜到并一键安装；这不是聊天里自动搜 GitHub，而是商店安装。提交材料见 [INSTALL.md](INSTALL.md) 与 [docs/doubao/public-listing.md](docs/doubao/public-listing.md)。

> 不要承诺“所有豆包用户只发一句话就自动从 GitHub 装好”。豆包官方自定义技能走根级 `SKILL.md` 的上传包；公开市场要审核。根级 `SKILL.md` 能提高被识别的概率，但不替代上架。

## 在豆包 personal agent 里用

豆包侧没有公开的个人 Agent API，能接的是三层：**技能上传 + 记忆注入 + 定时巡检**。

```bash
# 打成豆包「上传技能」可直接拖入的 zip
bash scripts/package-doubao.sh --only wiki-vault
```

安装：豆包 PC →「技能·连接器·伙伴」→「我的技能」→ 上传技能 → 拖入 `dist/doubao/wiki-vault.zip`。
在豆包环境里，知识库默认建在 `~/Doubao/wiki/<slug>`（`ZYX_WIKI_HOME` 可覆盖）；让 Agent 记住 `wiki.py where` 的库名与路径，会话开头跑 `wiki.py brief`，每周任务跑 `wiki-lint.py`。
「知识库管家」人设卡见 [docs/doubao/personal-agent-profile.md](docs/doubao/personal-agent-profile.md)，机制与边界见 [skills/wiki-vault/references/personal-agent.md](skills/wiki-vault/references/personal-agent.md)。

## Omarchy 握手、Context Card 与 Look Gate

不新增额外生产路由；R0 手机操作是工具层，不属于 Omarchy 环境操作。只借 Omarchy 的三个工程默认，补 ZYX 的“可验证能力”：

```bash
# 1. 只读握手：Omarchy 版本/主题/默认 agent + ZYX/R7/context 卡状态
python3 skills/zyx/scripts/omarchy-bridge.py status

# 2. 把 R7 活动库投影成跨宿主技能卡（换库自动刷新）
python3 skills/wiki-vault/scripts/wiki.py context --install

# 3. 视觉产物先渲染成图，agent 亲自看过再交付
python3 skills/zyx/scripts/look.py deck.pptx --out ./look
```

- Context 卡名为 `zyx-context`，装进 `~/.agents/skills` 与已存在的宿主目录；只覆盖带 managed 标记的卡。
- Look Gate 支持 HTML / PPTX / PDF / 视频 / 图片，输出 `look.png`、`look.json`、`MANIFEST.md`；缺渲染工具时明确报错，不冒充已验证。
- 规则见 `skills/zyx/shared/quality/visual-acceptance.md`；背景与取舍见 `docs/research/omarchy-integration.md`。

## 规范对齐

遵循开放 Agent Skills 规范（agentskills.io）：YAML frontmatter、渐进式披露（元数据 → 正文 → 按需加载 references/scripts/assets）、正文 500 行以内。模板参考 Anthropic agentskills 开放规范与 Google 官方 skills 仓库格式。

## 版本

当前 `zyx` v1.6.1，变更记录见 [skills/zyx/CHANGELOG.md](skills/zyx/CHANGELOG.md)；第一性原理审计见 [docs/research/zyx-first-principles-audit.md](docs/research/zyx-first-principles-audit.md)。

## 许可

MIT，见 [LICENSE](LICENSE)。
