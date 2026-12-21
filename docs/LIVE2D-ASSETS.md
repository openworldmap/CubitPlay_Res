# Live2D 模型子系统

本文档描述 Cubism（Live2D 2D）模型资产的**独立**治理体系。

---

## 一、为什么 Live2D 需要独立子系统

Live2D 与既有 3D/VRM 资产**共用同一套契约**，但**不共用实现**。

### 共用的（这是设计的核心）

| 能力 | 复用方式 |
|---|---|
| manifest 契约 | 同一份 `catalog/schemas/asset-manifest.schema.json` |
| 校验器 | 同一个 `tools/validate.py`，Live2D 检查作为 **H 组**接入 |
| 索引构建 | 同一个 `tools/build_catalog.py` |
| 归档 / CI | 同一条流水线 |
| 许可分级 | 同一套 `assetLevel`（`full` / `metadata-only`）语义 |

### 不共用的

| 能力 | 3D/VRM | Live2D |
|---|---|---|
| 资产形态 | **单文件**（`.vrm` / `.glb`） | **多文件包**（moc + 纹理 + 动作 + 表情 + 物理 + 清单） |
| 解析器 | `tools/validate_vrm.py` | `tools/live2d_parser.py` |
| 入库器 | `tools/ingest_asset.py` | `tools/ingest_live2d.py` |
| 目录结构 | `files/` 平铺 | `files/` **必须保留子目录** |
| 完整性判据 | 魔数 + glTF chunk 校验和 | 魔数 + **引用图闭合** + 清单交叉引用 |
| 引用语义 | 无（单文件自包含） | 主文件引用同包其它文件 |

**如果硬把 Cubism 规则塞进 VRM 校验器**，会遇到三个具体问题：

1. VRM 校验器假设「一个资产 = 一个文件」，Live2D 是 N 个文件；
2. VRM 校验器用 `basename` 比较登记与落地，Live2D 的
   `motions/x.json` 与 `expressions/x.json` 会互相混淆；
3. Live2D 的「完整性」不在文件内部，而在**文件之间的引用关系**上 ——
   单文件校验器原理上看不到这一点。

---

## 二、格式结构

### Cubism 3（`.model3.json`）

```json
{
  "Version": 3,
  "FileReferences": {
    "Moc": "model.moc3",
    "Textures": ["c_0120.2048/texture_00.png"],
    "Physics": "model.physics3.json",
    "DisplayInfo": "model.cdi3.json",
    "Motions": { "Idle": [{ "File": "motions/idle.motion3.json" }] },
    "Expressions": [{ "Name": "love", "File": "expressions/love.exp3.json" }],
    "UserData": [{ "File": "model.cdi3.json", "Name": "Param" }]
  },
  "Groups": [{ "Target": "Parameter", "Name": "EyeBlink", "Ids": ["ParamEyeROpen"] }]
}
```

| 字段 | 含义 |
|---|---|
| `Moc` | 模型二进制（绑定 + 网格） |
| `Textures` | 贴图列表 |
| `Physics` | 物理设置 |
| `DisplayInfo` | **cdi3（用户数据）** 的引用键 —— 不是自由文本！ |
| `Motions` | 动作：`{组名: [{File, Sound?}]}` |
| `Expressions` | 表情：`[{Name, File}]` |
| `UserData` | 用户数据：`[{File, Name}]` |

### Cubism 2（`.model.json` + `.moc`）

结构基本相同，但：

| 项 | Cubism 3 | Cubism 2 |
|---|---|---|
| 主文件 | `*.model3.json` | `*.model.json` |
| moc 扩展名 | `*.moc3` | `*.moc` |
| **moc 魔数** | `MOC3`（4 字节） | `MOC\0`（4 字节，**带 NUL 终止符**） |
| 动作 | `*.motion3.json` | `*.motion.json` |
| 表情 | `*.exp3.json` | `*.exp.json` |

> ⚠️ Cubism 2 的魔数是 `MOC\0` 而不是 `MOC`。写错会让魔数校验变成恒真断言。

### LangCore character pack（`rig.json` + 部件 PNG）

**这是与 Cubism 完全不同的容器。** Live2D 有多种运行时生态，
Cubism 只是其中之一 —— 社区引擎 **LangCore Live2D Studio** 用了另一种包结构。

| | Cubism | LangCore |
|---|---|---|
| 主文件 | `*.model3.json` / `*.model.json` | `rig.json` |
| 绑定数据 | `*.moc3` / `*.moc`（编译后二进制） | `rig.json`（明文 JSON，`schema: 2`） |
| 资源 | 纹理 PNG + 动作 + 表情 | **部件 PNG**（`parts/*.png`，真透明图层） |
| 引用方式 | `FileReferences.{Textures,Motions,Expressions}` | `parts[].src` |
| 渲染顺序 | 由 moc 内部决定 | `parts[].zIndex`（**同一 zIndex 即冲突**） |
| 网格 | 编译在 moc 内 | `parts[].meshCols` / `meshRows` 明文 |

```jsonc
// rig.json（节选）
{
  "schema": 2,
  "version": "1.0.0",
  "canvasWidth": 1152,
  "canvasHeight": 1536,
  "parts": [
    {
      "id": "whale_tail",
      "group": "body",
      "zIndex": 12,
      "pivot": [576, 1200],
      "meshCols": 16, "meshRows": 18,
      "src": "./characters/ai-deepseek/parts/whale_tail.png",
      "bounds": {"x": 480, "y": 1100, "w": 192, "h": 260},
      "visible": true, "opacity": 1.0
    }
  ]
}
```

**两个必踩的坑：**

1. **路径基准不一致** —— `parts[].src` 写的是**引擎仓库内**的路径
   （`./characters/ai-deepseek/parts/x.png`），而包目录里实际是
   `parts/x.png`。解析器必须做**多基准回退**：
   包根 → 父目录 → 剥掉 `./` → 剥掉 `<role>/` 前缀 → 只取文件名。
2. **元文件不是孤儿** —— `LICENSE.md` / `README.md` / `avatar.png`
   本来就不被 `rig.json` 引用，报成「孤儿资源」是误判。

**解析器独立**：`tools/langcore_parser.py` 与 `tools/live2d_parser.py`
**不共用实现**。Cubism 的 moc 魔数校验（`MOC3` / `MOC\0`）、
三种 VTube Studio 清单形态判定，对 LangCore 全不适用；反之亦然。
共享的只有 manifest / catalog / 严格校验 / 归档 / CI 契约。

### 目录约定

```
<model>/
├── <model>.model3.json      # 主文件
├── <model>.moc3             # 模型本体
├── <model>.4096/            # 贴图目录（Cubism 导出的常见形态）
│   ├── texture_00.png
│   └── texture_01.png
├── <model>.physics3.json    # 物理
├── <model>.cdi3.json        # 用户数据
├── motions/                 # 动作
│   └── idle.motion3.json
├── expressions/             # 表情
│   └── love.exp3.json
└── manifest.json            # VTube Studio 清单（可选）
```

---

## 三、三种清单形态（最容易踩的坑）

**真实模型的表情与动作经常不在 `model3.json` 里。** 本仓解析器同时支持三种：

| 形态 | 文件 | 登记了什么 | 真实案例 |
|---|---|---|---|
| Cubism 主清单 | `*.model3.json` | moc / 纹理 / 物理 / cdi3 / 动作 / 表情 | 两个本仓资产 |
| VTube Studio 模型清单 | `manifest.json` | `motions` / `expressions` 各为 `{名: {file}}` | `dsh-whale-girl-live2d` 的 **44 个表情全在这里** |
| VTube Studio 模型设置 | `*.vtube.json` | `FileReferences.IdleAnimation`（动作）+ `Hotkeys[].File`（表情） | `YJackie-Li/DeepSeek-chan` 的 **8 个动作在这里** |

### 路径解析的坑

`manifest.json` 里的路径**前缀不一致**：

- 表情写 `expressions/love.exp3.json`（带前缀）
- 动作写 `idle.motion3.json`（**不带** `motions/` 前缀）

解析器因此按**文件系统实际位置**解析：先试原路径，再试约定子目录
（`motions/`、`expressions/`、`Animation/`、`Exp3/`）。

### 未知容器的处理

不同导出器会把 `Expressions` 写成 `[{"f01": {"File": "..."}}]` 之类的变体。
解析器对**未知的 list-of-dict 形态**只取形似文件名的字符串值，
而不是无条件递归收集所有字符串 —— 这正是最初版本把
`Expressions[].Name`（表情**名字**，如 `"love"`）误判成文件引用、
从而报出一堆「文件缺失」的原因。

---

## 四、引用闭合与孤儿判定

### 判定规则

| 概念 | 定义 | 级别 |
|---|---|---|
| **被引用** | 主文件或任一清单引用到，且文件存在 | 正常 |
| **缺失引用** | 被引用但文件不存在 | ❌ **错误** |
| **未登记资源** | 文件存在、是表情/动作扩展名、但没被任何清单登记 | ⚠️ 警告 |
| **孤儿** | 文件存在、不是表情/动作扩展名、也没被登记 | ⚠️ 警告 |

### 为什么「未登记资源」不等于「孤儿」

真实案例（`YJackie-Li/DeepSeek-chan`）：

- `Exp3/` 目录有 **23** 个表情，`*.vtube.json` 的 `Hotkeys` 只登记了 **21** 个
- `Animation/` 目录有 **8** 个动作，`FileReferences` 只登记了 **2** 个

多出来的是模型作者自备、未挂到 VTube Studio 快捷键/动画槽的资源 ——
**合法内容**。把它们当孤儿错误会淹没真正的错误。

### 清单文件本身不是孤儿

`manifest.json` / `*.vtube.json` 是**元数据载体**，本来就不会被 `model3.json`
引用。它们不算孤儿。

---

## 五、许可分级

沿用与 3D 相同的 `assetLevel` 语义，但判定依据更严格 —— Live2D 的许可
**常常只写在 `README.md` 里**，没有 `LICENSE` 文件。

| 情况 | 级别 | 本仓实例 |
|---|---|---|
| 素材明确允许再分发 | `full` | `dsh-whale-girl-live2d`（CC BY-NC-SA 4.0） |
| 上游明确禁止再分发 | `metadata-only` | `deepseek-chan-live2d` |
| 许可为草案 / 待确认 | `metadata-only` | `grok-live2d`（CC BY-NC-ND 草案） |
| 官方素材禁止再分发本体 | `metadata-only` | Live2D 官方 Hiyori / Haru 等 |

### 代码许可 ≠ 素材许可

`Andersen216/dsh-whale-girl-live2d` 的 `LICENSE` 是 **MIT**，但那只覆盖**代码**。
模型素材另按 **CC BY-NC-SA 4.0**。上游自己的 `NOTICE.md` 就写明了这一分层。

> 「这个插件可以免费用」**不等于**「这个模型可以商用」。

### `redistributable: false` 是护栏

候选清单里声明 `"redistributable": false` 时：

1. 入库器**不落地任何模型文件**（`files/` 为空）
2. 必须显式传 `--allow-nonredistributable` 才能执行
3. `manifest.redistribution.reason` 记录阻断原因

---

## 六、工具

| 工具 | 作用 |
|---|---|
| `tools/live2d_parser.py` | 解析器：结构 / 引用图 / 魔数 / 统计 / 校验 |
| `tools/scan_live2d.py` | 扫描器：本地目录或仓库树里找模型包 |
| `tools/ingest_live2d.py` | 入库器：候选清单 → 合规资产目录 |
| `tools/test_live2d_parser.py` | 解析器单元测试（26 项） |
| `tools/test_live2d_mutations.py` | 入库器变异测试（33 项） |

```bash
# LangCore 角色包解析（人类可读）
python3 tools/langcore_parser.py --dir assets/deepseek-chan-langcore/files

# 扫描
python3 tools/scan_live2d.py --dir /path/to/model

# 解析（人类可读）
python3 tools/live2d_parser.py /path/to/model

# 校验（退出码）
python3 -c "
import sys; sys.path.insert(0,'tools')
from live2d_parser import validate_live2d_package
import sys as s; r = validate_live2d_package('/path/to/model')
s.exit(0 if r['ok'] else 1)
"
```

---

## 七、契约扩展

`catalog/schemas/asset-manifest.schema.json` 的 Live2D 扩展是**正交的**：

```json
{
  "live2d": {
    "mainFile": "c_0120.model3.json",
    "cubismGeneration": 3,
    "cubismVersion": "3",
    "mocFile": "c_0120.moc3",
    "textures": ["c_0120.2048/texture_00.png"],
    "motionFiles": ["motions/..."],
    "expressionFiles": ["expressions/..."],
    "physicsFiles": ["c_0120.physics3.json"],
    "userDataFiles": [],
    "referencedFiles": ["..."],
    "missingReferences": [],
    "orphanFiles": [],
    "integrity": "verified-local",
    "parserVersion": "1.0.0"
  }
}
```

### 为 Live2D 放宽的 schema 约束

| 约束 | 原值 | 新值 | 为什么 |
|---|---|---|---|
| `files[].id` | `^[a-z0-9][a-z0-9._-]*$` | 允许中文与符号（禁路径分隔符/空白） | Live2D 表情名常是中文（`爱心眼.exp3.json`、`喵喵手~喵~动画.exp3.json`） |
| `files[].path` | `^(files\|preview)/[A-Za-z0-9._/-]+$` | 允许中文与多层目录，禁 `..` 与反斜杠 | 模型包必须保留子目录结构 |
| `live2d.cubismVersion` | `string\|null` | `string\|integer\|null` | `model3.json` 的 `Version` 是整数 |

> ⚠️ **既有 3D/VRM 资产完全不受影响** —— 这些约束只放宽不收紧，
> 且原有 298 项资产的校验结果保持不变（已验证）。

---

## 八、校验器 H 组

`tools/validate.py` 对 `category=character-2d-live2d` 的资产追加检查：

| 项 | 检查 |
|---|---|
| H1 | `live2d` 结构块存在且主文件已登记 |
| H2 | 主文件在 `files[]` 中登记 |
| H3 | 主文件引用的每个文件都在 `files[]` 中登记（引用图闭合） |
| H4 | moc 文件存在且魔数正确（`MOC3` / `MOC\0`） |
| H5 | manifest 声明的 `textures` / `motionFiles` / `expressionFiles` 与实际登记一致 |

### 顺带修掉的既有缺陷

`validate_asset_consistency` 原本用 `basename` 比较登记与落地：

```python
on_disk = {p.name for p in fdir.iterdir() if p.is_file()}
registered = {os.path.basename(f.get("path") or "") for f in files}
```

VRM 都是平铺单文件所以够用，但 Live2D 首次暴露了它的缺陷 ——
`motions/x.json` 与 `expressions/x.json` 会被混为一谈。
现改为按**相对路径**比较：

```python
on_disk.add(p.relative_to(fdir).as_posix())
registered.add(pth[len("files/"):])
```

---

## 九、测试

### 两套解析器、两套测试

| 格式 | 单元测试 | 变异测试 | 解析器 |
|---|---|---|---|
| Cubism | `tools/test_live2d_parser.py`（28） | `tools/test_live2d_mutations.py`（39） | `tools/live2d_parser.py` |
| LangCore | `tools/test_langcore_parser.py`（13） | `tools/test_langcore_mutations.py`（25） | `tools/langcore_parser.py` |

LangCore 测试**单独成文件** —— 两个格式的故障模式完全不同，
混在一起会让失败原因难定位。


| 套件 | 数量 | 覆盖 |
|---|---|---|
| `test_live2d_parser.py` | 26 | Cubism 2/3、三种清单形态、`DisplayInfo` 语义、`UserData.meta` 不误判、BOM、中文路径、失败模式 |
| `test_live2d_mutations.py` | 33 | 断言入库器**真的会失败**：坏魔数、坏 JSON、缺文件、哈希不符、孤儿策略、metadata-only 落地、许可红线 |

### 变异测试的价值

Live2D 的断言很容易写成**恒真**。两个真实例子：

1. **moc 魔数** —— Cubism 2 的魔数是 `MOC\0`，写成 `MOC` 会让校验通过但实际无效；
2. **`DisplayInfo`** —— 早前把它当「自由文本」跳过，导致 cdi3 被误判为孤儿。

所以变异测试必须**真的注入故障并断言失败**。fixture 写错时，
变异测试会先失败 —— 那正是它在告诉你「你的 fixture 和真实格式不一致」。

---

## 十、本仓 Live2D 资产

| slug | 级别 | 许可 | 结构 |
|---|---|---|---|
| [`dsh-whale-girl-live2d`](../assets/dsh-whale-girl-live2d/) | `full` | CC BY-NC-SA 4.0 | Cubism 3 · 1 moc + 2 纹理 + 8 动作 + 44 表情 · 57 引用 / 0 缺失 |
| [`deepseek-chan-live2d`](../assets/deepseek-chan-live2d/) | `metadata-only` | 上游条款 · 禁止再分发 | Cubism 3 · 1 moc(16.5MB) + 5 纹理 4096 + 8 动作 + 23 表情 · 31 引用 / 0 缺失 |
| [`deepseek-chan-langcore`](../assets/deepseek-chan-langcore/) | `full` | CC BY-NC-SA 4.0 | LangCore · rig.json(schema 2) + 39 部件 PNG · 1152×1536 · 39 引用 / 0 缺失 |

**DeepSeek 娘是唯一三种形态齐备的角色**（3D/VRM + Cubism 3 + LangCore 拆层），
且三者**同许可（CC BY-NC-SA 4.0）、同署名义务**。

---

## 十一、AI 品牌 Live2D 覆盖情况

本轮调研的核心诉求是「大肥鱼 / Claude / Codex 等 AI avatar 的 Live2D 模型」。
实测结论：

| 品牌 | Cubism 形态 | LangCore 形态 | 说明 |
|---|:---:|:---:|---|
| **DeepSeek / 大肥鱼** | ✅ | ✅ | **三形态齐备**：3D/VRM + Cubism 3(full) + Cubism 3(metadata-only) + LangCore(full) |
| **Claude** | ❌ | ✅ | 引擎自带 LangCore 拆层包；许可为「作者开放分享声明」（非标准） |
| **Gemini** | ❌ | ✅ | 同上 |
| **Grok** | ⚠️ | ✅ | Cubism 模型存在但根目录无许可声明；LangCore 同 |
| **Codex** | ❌ | ❌ | 仅 3D 形态已入库 |
| **Qwen / 千问** | ❌ | ✅ | 仅有 LangCore 包 |
| **长期娘** | ❌ | ✅ | 仅有 LangCore 包 |

> 🔍 **新发现**：LangCore 引擎仓库
> [`Misakago/langcore-live2d-studio`](https://github.com/Misakago/langcore-live2d-studio)
> **自带 41 个角色包**，其中 **18 个是 AI 品牌拟人**
> （`ai-claude` / `ai-deepseek` / `ai-gemini` / `ai-grok` / `ai-gpt` / `ai-kimi` /
> `ai-llama` / `ai-glm` / `ai-hunyuan` / `ai-minimax` / `ai-mistral` / `ai-mimo` /
> `ai-seed` / `dafeiyu` 等）—— 这是目前**覆盖 AI 品牌最广**的 Live2D 资产源。
>
> **但不能一刀切**：引擎代码是 AGPL-3.0，仓库默认素材许可是
> CC BY-NC-ND 4.0，而**逐包**另有声明：
>
> | 角色包 | 许可 | 可否 full 入库 |
> |---|---|---|
> | `ai-deepseek` / `ai-deepseek-longdress` / `ai-deepseek-notebook` | **CC BY-NC-SA 4.0**（包内 LICENSE.md 明确排除 AGPL 与仓库默认） | ✅ **可以**（本仓已入库其一） |
> | `ai-mimo` | CC BY-NC（版本未注明） | ❌ 非标准版本 |
> | 其余 AI 品牌包 | 「作者开放分享声明」——**非标准开源许可**，仅署名个人非商业 | ❌ 不可再分发 |
>
> 详见引擎仓库的 [`docs/ASSETS_LICENSE.md`](https://github.com/Misakago/langcore-live2d-studio/blob/HEAD/docs/ASSETS_LICENSE.md)
> 与 [`public/characters/CREDITS.md`](https://github.com/Misakago/langcore-live2d-studio/blob/HEAD/public/characters/CREDITS.md)。

**结论**：可再分发的 Live2D 资源目前集中在 DeepSeek 系（Cubism + LangCore 皆可）。
Claude / Gemini / Grok / Qwen 的 Live2D 资源以 LangCore 拆层格式为主，
许可为「作者开放分享声明」等**非标准条款** —— 不可再分发，只能 metadata-only。

完整候选清单与通道可达性见 [`live2d_candidates.json`](../live2d_candidates.json)。

---

## 十二、相关

- [贡献指南](../CONTRIBUTING.md#加一个-live2d-模型cubism-2d)
- [资产目录约定](ASSET-CONVENTION.md)
- [许可政策](LICENSING.md)
- [候选台账](../live2d_candidates.json)
