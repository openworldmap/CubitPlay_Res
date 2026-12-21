# 大肥鱼 Live2D（DeepSeek-chan） — metadata-only

> 「大肥鱼」免费配布的 **Live2D（Cubism 3）** 模型。
> 原画及拆分：**神宫凉子** ／ Live2D 建模：**霓虹猫_NeonNeko**

---

## ⚠️ 为什么本资产只有元数据，没有模型文件

上游 README「二、不允许的使用方式」明确写着：

> **❌ 禁止擅自重新分发模型文件**
> 不得将完整模型文件重新上传至网盘、素材网站或其他平台，供他人直接下载。
> 如需向他人推荐，请分享作者发布的原始获取页面。

因此本仓**只登记元数据**（结构、统计、来源与校验证据），**不落地任何模型文件**。
`files/` 目录为空，这是设计如此，不是缺件。

| 获取方式 | 途径 |
|---|---|
| ✅ 原始获取页 | <https://github.com/YJackie-Li/DeepSeek-chan> |
| ✅ 作者主页 | Bilibili 搜索「神宫凉子」 |
| ❌ 本仓分发 | **不提供** —— 上游条款禁止 |

---

## 模型结构（来自本地逐字节校验的完整包）

| 项 | 值 |
|---|---|
| **格式** | Live2D Cubism 3 |
| **主文件** | `大肥鱼.model3.json`（Version = 3） |
| **模型本体** | `大肥鱼.moc3`（16,495,860 B，MOC3 魔数，版本 5） |
| **纹理** | 5 张 4096（`大肥鱼.4096/texture_00.png` … `texture_04.png`） |
| **物理** | `大肥鱼.physics3.json`（217,421 B） |
| **用户数据** | `大肥鱼.cdi3.json`（53,272 B） |
| **动作** | 8 个文件（`Animation/*.motion3.json`），VTube Studio 登记 2 个 |
| **表情** | 23 个文件（`Exp3/*.exp3.json`），VTube Studio 登记 21 个 |
| **引用闭合** | 31 个被引用文件，0 缺失 |
| **上游包大小** | 63,401,915 B（49 文件） |

### 与本仓 3D 版的关系

同一角色链的另一形态已 full 入库：[`assets/deepseek-chan`](../deepseek-chan/)（VRM 1.0，CC BY-NC-SA 4.0）。
**注意两者许可不同** —— VRM 3D 版是可再分发的 CC BY-NC-SA 4.0，本 Live2D 版**不可再分发**。

---

## ⚠️ 两个解析上的坑（已在本仓解析器中处理）

### 1. 表情与动作不在 `model3.json` 里

`大肥鱼.model3.json` 只引用 8 个文件（moc + 5 纹理 + 物理 + cdi3），
**0 个动作、0 个表情**。

动作与表情登记在 VTube Studio 的模型设置文件 `大肥鱼.vtube.json` 里：
- 动作 → `FileReferences.IdleAnimation` 等
- 表情 → `Hotkeys[].File`（`Action = "ToggleExpression"`）

只读 `model3.json` 会把 23 个表情全部误判为孤儿文件。

### 2. 「未被登记」≠「孤儿」

上游包内 `Exp3/` 有 23 个表情，但 `*.vtube.json` 的 `Hotkeys` 只登记了 21 个；
`Animation/` 有 8 个动作，清单只登记了 2 个。

多出来的是模型作者自备、未挂到 VTS 快捷键/动画槽的资源 —— **合法内容**。
本仓解析器把这类文件单列为「未登记资源」，不当作孤儿错误。

---

## 使用方式

1. 前往 [上游仓库](https://github.com/YJackie-Li/DeepSeek-chan) 获取模型
2. 解压后**完整保留目录结构**（`大肥鱼.4096/`、`Animation/`、`Exp3/` 都不要动）
3. 复制到 VTube Studio 的自定义模型文件夹
4. 加载「大肥鱼」

> 上游 README 特别提示：不要在压缩包内直接运行模型；不要删除或重命名模型文件。

---

## 许可要点

| 项 | 状态 |
|---|:---|
| 个人直播 / 视频创作 | ✅ 允许 |
| 通过内容创作获得收益（打赏、创作激励等） | ✅ 允许 |
| 社交平台展示成品 | ✅ 允许 |
| 二次创作（表情包、剪辑、动画、绘画等） | ✅ 允许，须注明来源 |
| 模型参数调整 | ✅ 允许 |
| 品牌广告 / 商业代言 | ⚠️ 须事先联系作者确认 |
| 二次销售模型文件 | ❌ 禁止 |
| **重新分发模型文件** | ❌ **禁止**（本仓据此仅收录元数据） |
| 冒充原作者 | ❌ 禁止 |
| 虚假来源宣传 | ❌ 禁止 |

---

## 署名要求

公开内容创作时须注明模型来源及制作人员：

```
Original artwork & split by 神宫凉子
Live2D modeling by 霓虹猫_NeonNeko
Model published free by 神宫凉子
```

---

## 校验记录

| 项 | 结果 |
|---|---|
| 下载通道 | `codeload.github.com` 全量 tarball（49 文件 / 63,401,915 B） |
| 字节校验 | 通过（tarball 成员总数与字节数与 GitHub tree API 报告完全一致） |
| 引用闭合 | 31 引用 / 0 缺失 / 4 散落文件（README、图标等非模型文件） |
| moc 魔数 | `MOC3`，版本 5 |
| 解析器 | `tools/live2d_parser.py`（同时支持 model3.json / manifest.json / *.vtube.json 三种清单形态） |
