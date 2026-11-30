---
name: look-preset-lab
description: 影像 Look 预设库（机内直出 / LUT / 胶片仿色）。当用户要把某种照片或影片的色调做成可复用预设、把 LUT 装进相机直出、仿某个摄影师或某款机身的色彩、去数码感/胶片感调色、生成或修改 .cube、给佳能做 .pf2 照片风格、写 PSE 配方、验收直出效果时使用。触发词：LUT、cube、预设、直出、机内色彩、照片风格、pf2、仿色、胶片感、去数码感、调色、色彩配方、松下调色、富士胶片模拟、这套色调怎么做。
license: MIT
compatibility: 兼容 Agent Skills 标准宿主；脚本需 Python 3.9+ 与 numpy / Pillow；写入佳能机身另需 EOS Utility 与 Picture Style Editor（PSE）。
metadata:
  author: "ZYX"
  version: "1.0.0"
  layer: "2-library"
  schema: "agentskills.io"
allowed-tools: Read, Write, Edit, Bash
---

# look-preset-lab · 影像 Look 预设库（第 2 层 · 库）

> 把"这张照片/这版片子的颜色"变成可复现的预设：先判目标载体（机内直出 / 后期 LUT / 现场监看），再从库里取或新建一条 preset，最后用五项指标验收。
> 本 skill 自带可执行的色彩引擎与验收脚本，不靠"看着差不多"交付。

## 0. 素材与技能分家（先知道东西在哪）

- **技能（本目录）**：判型、能力矩阵、P0–P5 流程、诊断、色彩引擎与验收脚本——随 ZYX 安装，可复用。
- **素材（用户资产）**：预设目录、`.cube`、PSE 配方、R6 菜单卡、签名卡与 catalog，存放在仓库根的用户资产区（canon-r6-look），不进技能源码。
- **运行时怎么找**：`$CANON_LOOK_DIR` 优先；否则用本目录的 `presets/`（安装时由素材镜像而来）；都没有就用 `preset.json` 里的数值重新生成。
- **都找不到时不要编**：按需重建 `.cube`，并说明「配方来自素材库，本机未挂载」。

## 1. 先判型：用户要的是哪一种（30 秒）

| 用户说 | 真实诉求 | 走法 |
|---|---|---|
| "拍完就想要这个颜色" | 机内直出 | 查库 → 出 `.pf2` 配方 / 机内菜单卡 → C1 注册 |
| "我要一个 LUT" | 后期套用 | 查库 → 给 `.cube`（33 或 17 网格） |
| "先把参数给我，我自己调" | 可复现数值 | 给 preset.json + 签名表 |
| "这个色调能不能做成预设" | 从参考图反推 | 走第 4 节建模流程，新建 preset |
| "我直出为什么还是数码感" | 诊断 | 走 `references/anti-digital-look.md` 四层排查 |

判型不清时只问一句：**这版颜色最后是在相机里直出，还是回电脑里套？** 其余按默认走后期 `.cube`。

## 2. 能力矩阵（决定"能不能装进机身"）

| 品牌/机型 | 机内能否吃第三方 LUT | 实际能做什么 | 上限 |
|---|---|---|---|
| 佳能 EOS R6 / R5 / R6 II 等 | **不能吃 .cube** | 用 EOS Utility 注册 `.pf2/.pf3` 照片风格到「用户定义 1–3」；配 C1–C3 存成一键直出 | 3 槽；PSE 可调 3 条 RGB 曲线 + 六轴色 + 特定色彩；清晰度不预览 |
| 松下 S5M2 / S9 / S1M2 等 | **能**，Real Time LUT | 直接导入 `.cube` / `.vlt`，可调强度；LUMIX Lab 批量传输 | 2–33 点 3D LUT；建议 full range |
| 尼康 | 不能 | 自定义优化校准 `.NP3`（参数化，非 LUT） | 与佳能同类，参数化 |
| 索尼 / 富士 / 徕卡（静态） | 不能（视频监看另说） | Creative Look / 胶片模拟 / 机内预设，均不可导入 cube | 只能后期 |

细节与出处见 `references/capability-matrix.md`。
**结论先说清**：想要"相机里直接吃这个 LUT"，只有松下一类原生支持 Real Time LUT 的机身；佳能只能做**参数化近似**，相似度上限约 75–85%，且必须先接受"不是逐像素一致"。

## 3. 标准流程（P0–P5）

### P0 · 取需求
拿到三件事：参考素材（图/片/链接）、目标机身与镜头、交付形态（直出 / 后期 / 都要）。
缺参考素材时不得凭空造"胶片感"，先要一张图或明确风格词（低饱和 / 提黑位 / 绿偏黄 / 冷调）。

### P1 · 查库
读 `$CANON_LOOK_DIR/catalog.json`（未设置时读本目录 `presets/catalog.json`），按 `intent` 与 `target` 匹配。
命中即用，不重做；需要改就走 P5 新建版本，不覆盖已冻结的 preset。

### P2 · 建模（没有现成 preset 时）
1. 量化参考：`python3 scripts/measure.py images <参考图目录>`，拿到五项指标与绿相。
2. 写 `preset.json`：色调控制点、六族彩度增益、色相旋转、分离色调、强度。
3. 生成：`python3 scripts/look_engine.py <preset.json> --size 33 --out $CANON_LOOK_DIR/<id>/canon-neutral-33.cube`
4. 看签名：`python3 scripts/measure.py signature <cube>`，确认黑位/白点/彩度/色相落在目标带。
5. 出签名卡：`python3 scripts/make_demo.py --cube <cube> --out <id>/signature-card.png`，**必须 Read 这张图**确认没有断层、偏色、肤色发灰。

### P3 · 落到机身（佳能）
按 `$CANON_LOOK_DIR/<id>/canon-pse-recipe.md` 在 PSE 里逐项填参数，存 `.pf2`；用 EOS Utility 注册到用户定义槽；再按同目录 `canon-r6-menu.md` 配清晰度、白平衡偏移、DLO、C1。
**不生成 .pf2 二进制**：该格式为佳能私有，手工伪造的 .pf2 可能被机身拒绝或写入异常。PSE 存盘是唯一可靠路径。

### P4 · 验收（不许跳过）
用同一场景拍三版：机身 Standard、机内预设、RAW（后期套 cube）。跑：
```
python3 scripts/measure.py check <before目录> <after目录>
```
五项指标进带 + 肉眼看并排图，才算完成。指标定义与容差见 `references/anti-digital-look.md`。

### P5 · 入库
在素材库里复制 preset 目录，改 `id/version`，在 `$CANON_LOOK_DIR/catalog.json` 增加一条，保留旧版不删（素材不进技能包）。
同一 intent 出现第二代时，用 `id-v2` 而非覆盖。

## 4. 色彩引擎口径（脚本已实现，改参数不用改代码）

- 工作空间：sRGB → 线性 → CIE Lab(D65)。色调在 L* 上做，彩度/色相在 LCh 上做，互不污染。
- 色调：单调三次（Fritsch–Carlson）过控制点，保证不过冲、不反转。
- 彩度：按六个色族（红/黄/绿/青/蓝/品红）给增益，升余弦权重平滑过渡。
- 色相：同族加权旋转，绿色往黄偏是**减小 Lab 色相角**。
- 分离色调：暗部与高光分别加 a*/b* 偏移，smoothstep 过渡，中调不动。
- 强度：0–1 在 Lab 里与原始值线性混合，用来做"轻微仿"。
- 输出：`.cube`，默认 `LUT_3D_SIZE 33`，输入输出都是 sRGB/Rec.709 显示参考 0–1。

## 5. 库内约定

- 目录：`$CANON_LOOK_DIR/<id>/`，必含 `preset.json`、`canon-neutral-33.cube`、`signature-card.png`；有机内版再加 `canon-pse-recipe.md`、`canon-r6-menu.md`。
- `preset.json` 必填：`id`、`name`、`version`、`status`、`source`、`input_assumption`、`tone`、`chroma`、`hue`、`split`、`strength`。
- `source.kind`：`reference-fit`（按参考图拟合）/ `reverse-engineered`（按统计反推）/ `original`（原创）。
- `status`：`draft` / `frozen`。`frozen` 不许原地改，改动走新版本。

## 6. 边界

- 不做逐像素"破解"别家 LUT：没有原文件就说明是统计反推，不宣称一致。
- 不承诺佳能机身能达到 100% 松下 LUT 效果：参数化管线与 3D LUT 不是同一件事。
- 不生成 `.pf2` 二进制；不教改固件、不碰签名校验。
- 不做磨皮、液化、换天这类像素编辑；本 skill 只管色彩与影调。
- 参考图的版权归原作者；入库只存统计值与配方，不把别人的样片打进仓库。

## 7. 与其它层的关系

- 上游取色：R5 `video-studio` 的成片/分镜需要统一色调时，来这里取 LUT 与机内配方；本 skill 不决定机位与分镜。
- 二次迭代：用户对某一版 preset 反馈"太灰/太黄"时，走 R6 `f2r-feedback-iteration` 把反馈显性化成参数改动，再回归 `measure.py`。
- 知识沉淀：长期积累的参考图分析结论可回写 R7 `wiki-vault`，但 preset 本体留在本库。
