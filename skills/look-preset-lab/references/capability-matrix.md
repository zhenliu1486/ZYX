# 各品牌机内能吃什么（能力矩阵）

## 1. 速查

| 品牌/机型 | .cube / .vlt 机内导入 | 参数化风格导入 | 直出可用 | 备注 |
|---|---|---|---|---|
| 佳能 EOS R6 / R5 / R6 II / R5 II | 否 | 是：`.pf2` / `.pf3` 照片风格 | 是 | 用户定义 1–3 共 3 槽；需 EOS Utility |
| 松下 S5M2 / S5M2X / S9 / S1M2 / GH7 | **是**：Real Time LUT | 是：Photo Style | 是 | 2–33 点 3D LUT；`.vlt` 或 `.cube`；可调强度 |
| 尼康 Z 系列 | 否 | 是：自定义优化校准 `.NP3` | 是 | 参数化，非 3D LUT |
| 索尼 α 系列（静态） | 否 | Creative Look（机内固定） | 是 | 视频机 FX 系列可导入 LUT 用于监看/录制 |
| 富士 X / GFX | 否 | 胶片模拟（机内固定） | 是 | 无第三方导入通道 |
| 徕卡 SL / Q | 部分机型支持视频 LUT | 机内风格 | 视机型 | 以机型手册为准 |

> 判断口诀：**能导入 `.cube` 的只有松下一类 Real Time LUT 机身；其余都是"参数化风格"，只能用曲线+色轴逼近，不能逐像素一致。**

## 2. 佳能这条线的三个硬限制

1. **只能 JPEG/HEIF**。RAW 不吃照片风格；要 RAW 就得后期套 `.cube`。
2. **只有 3 个槽**（用户定义 1–3）。一个槽给"日常"，一个给"这个 look"，第三个留给临时试验。
3. **清晰度不预览**。取景和回放里看不到它的效果，只有成片生效——所以不能靠屏幕判断，必须回看文件。

### 注册流程（一次性）

1. PSE 里调好参数 → 另存为 `.pf2`。
2. 相机 USB 连电脑，开 EOS Utility。
3. 相机设定 → 注册照片风格文件 → 选「用户定义 1」→ 选 `.pf2` → 确定。
4. 关机再开机；拍摄菜单 → 照片风格 → 用户定义 1 → INFO 详细设置，可再微调。
5. 配好白平衡偏移、清晰度、DLO 后，注册到 C1：设置菜单 5 → 自定义拍摄模式 C1–C3 → 注册设置 → C1。

注意：**改动某个用户定义槽的"基础照片风格"会清空该槽此前的参数**，别在成品槽上乱试。

## 3. 松下这条线

- Real Time LUT 读 `.cube` / `.vlt`，2–33 点。网格越密越准，但机内解码也越慢；日常用 17 或 33。
- 建议用 full range 文件；range 属性不匹配会显示/记录错误。
- LUMIX Lab（手机 App）可一次批量传 10 个 LUT 进机身，满了可覆盖指定项。
- 引用同一 LUT 到松下时要注意"基础格调"：作者一般会说明推荐底（如"电影模式动态范围 2"）。底不对，反差和曝光都会偏。

## 4. 出处

- 佳能照片风格注册（R6）：<https://cam.start.canon/zh/C004/manual/html/UG-03_Shooting-1_0160.html>
- EOS Utility 注册照片风格文件：<https://cam.start.canon/zh/S003/manual/html/UG-02_CameraSetting_0020.html>
- 佳能自定义拍摄模式：<https://cam.start.canon/zh/C004/manual/html/UG-07_Set-up_0300.html>
- 松下 Real Time LUT 与 LUT Library（S9 手册）：<https://eww.pavc.panasonic.co.jp/dscoi/DC-S9/html/DC-S9_DVQP3138_eng/0071.html>
- 松下 LUT 格式与点数限制（S1M2 手册）：<https://eww.pavc.panasonic.co.jp/dscoi/DC-S1M2jp/html/DC-S1M2_DVQP3226_jpn/0080.html>
