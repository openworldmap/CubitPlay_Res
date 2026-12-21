# 鲸鱼娘 Live2D（DSH 桌宠）

> DeepSeek 鲸鱼娘「溟月」形象的 **Live2D（Cubism 3）** 模型。
> 角色形象链：上善无形 → ZipZipPipe → 氵六青。

![鲸鱼娘 Live2D](preview/preview-01.png)

---

## 概要

| 项 | 值 |
|---|---|
| **格式** | Live2D Cubism 3（`.model3.json` + `.moc3`） |
| **模型本体** | `c_0120.moc3`（2.1 MB，MOC3 魔数，版本 4） |
| **纹理** | 2 张（`c_0120.2048/texture_00.png`、`texture_01.png`） |
| **动作** | 8 组（idle / 呆立 / 自拍 / 自拍简单 / 番茄酱 / 开盖 / 吹泡泡 / 喷水） |
| **表情** | 44 个（含猫猫贴纸、墨镜、爱心眼、星星眼等） |
| **物理** | `c_0120.physics3.json` |
| **用户数据** | `c_0120.cdi3.json`（参数说明） |
| **引用闭合** | 57 个被引用文件，0 缺失 |
| **许可** | [CC BY-NC-SA 4.0](LICENSE) —— 免商用、需署名、同协议共享 |

---

## 包含文件

| 文件 | 说明 |
|---|---|
| `files/c_0120.model3.json` | **主文件** —— Cubism 3 入口，引用同包内其它资源 |
| `files/c_0120.moc3` | 模型本体（绑定 + 网格） |
| `files/c_0120.2048/texture_00.png` | 主纹理 |
| `files/c_0120.2048/texture_01.png` | 次纹理 |
| `files/motions/*.motion3.json` | 动作文件 |
| `files/expressions/*.exp3.json` | 表情文件 |
| `files/c_0120.physics3.json` | 物理设置 |
| `files/c_0120.cdi3.json` | 用户数据（参数说明） |
| `files/manifest.json` | VTube Studio 模型清单（登记全部动作与表情） |
| `manifest.json` | 机器可读契约 |
| [LICENSE](LICENSE) | CC BY-NC-SA 4.0 全文 |
| [NOTICE.md](NOTICE.md) | **强制署名声明** —— 使用前必读 |
| [NOTICE.upstream.md](NOTICE.upstream.md) | 上游许可分层原文（MIT 只覆盖代码） |
| [NOTICE.provenance.md](NOTICE.provenance.md) | 上游素材来源与许可范围原文 |

> ⚠️ **保留目录结构。** 主文件用**相对路径**引用同包内的纹理与动作
> （`c_0120.2048/texture_00.png`、`motions/...`）。改名或扁平化会让引用全部断裂。

---

## ⚠️ 两个容易踩的坑

### 1. 表情不在 `model3.json` 里

本模型的 44 个表情**全部只登记在** `files/manifest.json`（VTube Studio 清单），
`model3.json` 的 `FileReferences.Expressions` 是**空的**。

同样，动作也有 8 个在 `motions/` 目录，但清单只登记了 8 个组名。

> 只读 `model3.json` 会把这些表情全部误判为「未被引用的孤儿文件」。
> 本仓的解析器（`tools/live2d_parser.py`）已同时支持三种清单形态。

### 2. 许可分层

上游仓库的 `LICENSE`（MIT）**只覆盖代码**。模型素材另按 CC BY-NC-SA 4.0。
详见 [NOTICE.upstream.md](NOTICE.upstream.md)。

---

## 使用方式

### VTube Studio

1. 将 `files/` 下的**整个目录**复制到 VTube Studio 的自定义模型文件夹
2. 在模型管理界面加载「DS 鲸鱼娘」
3. 注意保留 `c_0120.2048/`、`motions/`、`expressions/` 子目录

### 其它运行时

Cubism 3 模型可直接用于支持 Cubism 3 的运行时（PixiJS + pixi-live2d-display、
Unity Cubism SDK 等）。**不要**使用 Cubism 2 的运行时。

---

## 限制

- 仅适用于 **Cubism 3** 运行时
- moc 二进制为 Live2D 专有格式，无法脱离 Cubism Core 独立解析
- **不可商用**，二次分发须保持 CC BY-NC-SA 4.0 并保留署名
