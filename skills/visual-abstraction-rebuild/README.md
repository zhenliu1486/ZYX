# 抽离重构法 · visual-abstraction-rebuild

> 抄形式一眼被看穿，抽骨架才能真正内化。
> 一个零依赖的 Agent Skill：把参考图、参考视频、爆款内容拆成「可替换的表层」和「拿掉就垮的骨架」，再用全新素材把骨架重新长出来。

## 它解决什么问题

- 换了颜色、衣服、场景，为什么别人还是一眼说「像」？
- 觉得一张图/一条视频好，却说不清到底好在哪？
- 想借鉴结构与节奏，但不想做低级换皮和搬运？

这个 Skill 把「我觉得好看」变成一套可执行工序：**控制变量减法测试 → 写骨架卡 → 全表层替换重构 → 对照验收**。

## 核心方法

任何作品都有两层：

- **表层形式（可替换）**：颜色、服装、场景、道具、文案、BGM、镜头素材。
- **底层骨架（决定成立）**：构图比例、视觉重心、光影逻辑、情绪节奏、元素疏密、镜头与信息顺序、冲突结构。

判断方法：一次拿掉/换掉一个变量，看作品是否垮掉。剥到最后剩下的 2–4 个关系，就是可迁移骨架。重构时**表层零保留、骨架严格复现、题材自洽、优先多源融合**。

适用：摄影/海报/AI 绘图/视频的参考拆解、翻拍与二创、爆款结构迁移、文案与产品机制的跨领域借鉴。

> 本 Skill 迁移的是通用创作规律，**不提供像素复制、去水印、洗稿或规避版权的操作**，也不替代法律意见。未授权的 IP、角色、商标、完整文案请先取得授权，商用风险自行确认。

## 安装

符合 [Agent Skills](https://agentskills.io) 标准，把整个目录放到宿主的 skills 目录即可：

```bash
# 通用：~/.agents/skills/
mkdir -p ~/.agents/skills
cp -R visual-abstraction-rebuild ~/.agents/skills/

# Claude Code
mkdir -p ~/.claude/skills
cp -R visual-abstraction-rebuild ~/.claude/skills/

# 也可以软链，方便更新
ln -sfn "$(pwd)/visual-abstraction-rebuild" ~/.claude/skills/visual-abstraction-rebuild
```

支持 Claude Code、Codex、OpenClaw、Hermes、Cline 等兼容 Agent Skills 的宿主；无需 Python 依赖、无需联网。

## 怎么用

直接用自然语言提需求，例如：

- 「帮我拆一下这张图，它到底靠什么好看」
- 「我把颜色和衣服都换了，为什么还是像？」
- 「拆解这条爆款短视频的节奏结构，我想做不同选题」
- 「参考这两张海报的构图和光影，给我一个全新题材的重构方案」

Agent 会产出：**骨架拆解卡 + 重构映射 + 原创性质检结果**。

## 目录结构

```
visual-abstraction-rebuild/
├── SKILL.md                          # 技能主体：原理、两步工序、反模式、质检清单
├── references/
│   └── skeleton-template.md          # 可复制的空白骨架卡模板
└── examples/
    └── skeleton-card-example.md      # 完整填写范例（海报 → 全新题材）
```

## 设计理念

1. **关系大于元素**：骨架写的是比例、距离、节奏、顺序，不是具体物件。
2. **验证而非猜测**：每个「好看的原因」都要经过实际减法测试。
3. **多源融合**：只拆一个来源且题材高度重合，仍有实质性相似风险；混合多个来源 + 自己的表达才是内化。
4. **诚实面对边界**：方法不保证规避所有法律风险，尊重版权与原创。

## License

[MIT](LICENSE) © 2026 ZYX
