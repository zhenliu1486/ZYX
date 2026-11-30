# look-preset-lab 回归用例

两类用例：**路由**（该不该进本 skill、进来后走哪条）与**产出**（做出来的东西能不能验收）。每次改 SKILL.md 或剧本口径后跑一遍。

## 一、路由用例

| # | 用户原话 | 期望 | 反例（错的路由） |
|---|---|---|---|
| R-1 | "把我 R6 直出做成松下那个味道" | 进本 skill → P2/P3 → 给 `canon-pse-recipe` + 菜单卡 | 进 R5 出分镜；直接说"做不到" |
| R-2 | "这个 .cube 能装进相机吗" | 进本 skill → 读能力矩阵 → 按机型回答 | 一律说"能"或"不能" |
| R-3 | "这场戏要不要加暖调" | 不进本 skill，走 R5 `director-camera-composition` 的光影判断 | 直接给 LUT |
| R-4 | "帮我把这版 preset 改淡一点" | 进本 skill + R6 `f2r`，改 strength 并回归 | 重新造一个 preset |
| R-5 | "这组照片为什么还是数码感" | 进本 skill → `anti-digital-look.md` 四层排查 | 只说"再加点饱和/降点对比" |
| R-6 | "生成一张胶片风格的海报图" | 不进本 skill，走图像生成 | 用 LUT 处理生成图 |
| R-7 | "剪映里怎么套 LUT" | 进本 skill → 给 `.cube` + 应用位置说明 | 给 PSE 配方 |

## 二、产出用例

| # | 场景 | 判定标准 |
|---|---|---|
| O-1 | 用 `lumix-flat-film-v1` 处理中性测试图 | 签名卡：黑位 p0.1 落在 8–18，白点 p99.9 落在 222–240，无断层（灰阶楔形连续可读） |
| O-2 | 绿族色相 | 色相偏移 −5° ~ −8°，彩度下降 15%–20% |
| O-3 | 中性色保护 | 灰阶曲线上 a*/b* 漂移在 ±2.5 内；不得出现整体偏青或偏品红 |
| O-4 | 色域 | 全网格 clip 比例 < 0.5%；不得出现大面积剪贴 |
| O-5 | 强度可调 | `--strength 0.7` 与 `1.0` 的签名差异单调，且 0.7 仍保留方向（不能变成原图） |
| O-6 | 交付物齐全 | preset.json / cube 33 / cube 17 / signature-card.png / PSE 配方 / 菜单卡 六件齐；catalog 有条目 |
| O-7 | 说明诚实性 | 文中必须写明"统计反推、非原 LUT 拷贝"，不得宣称 100% 一致 |

## 三、跑法

```bash
# 重建并自检
python3 scripts/look_engine.py presets/lumix-flat-film-v1/preset.json --size 33 \
        --out /tmp/check.cube
python3 scripts/measure.py signature /tmp/check.cube
python3 scripts/make_demo.py --cube /tmp/check.cube --out /tmp/check.png
```

`measure.py signature` 的输出直接对照 O-1 ~ O-4；`/tmp/check.png` 必须人眼看过再签收。
