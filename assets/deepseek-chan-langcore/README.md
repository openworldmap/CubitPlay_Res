# DeepSeek 娘 · LangCore character pack

> **LangCore Live2D Studio** 的 DeepSeek 娘拆层角色包：
> 39 个真透明 PNG 部件图层 + `rig.json` 明文绑定（schema 2）。

---

## ⚠️ 这不是 Cubism 格式

本资产与本仓其它 Live2D 资产**容器不同**：

| | Cubism（本仓 `dsh-whale-girl-live2d`） | LangCore（本资产） |
|---|---|---|
| 主文件 | `*.model3.json` | `rig.json` |
| 绑定数据 | `*.moc3`（编译后二进制） | `rig.json`（明文 JSON，schema 2） |
| 资源 | 纹理 PNG + 动作 + 表情 | **部件 PNG**（`parts/*.png`） |
| 引用方式 | 主文件 `FileReferences` | `rig.json` 的 `parts[].src` |
| 解析器 | `tools/live2d_parser.py` | `tools/langcore_parser.py` |

两种格式**不共用实现**：Cubism 的 moc 魔数校验、三种清单形态判定
对 LangCore 全不适用，反之亦然。详见
[`docs/LIVE2D-ASSETS.md`](../../docs/LIVE2D-ASSETS.md)。

---

## 许可

**CC BY-NC-SA 4.0**（非商业 + 署名 + 相同方式共享）

- 上游包内 LICENSE.md 明确：**不适用** AGPL-3.0，**不套用**仓库默认的
  `CC BY-NC-ND 4.0`，按原作者本人的 CC BY-NC-SA 4.0 条款发布。
- 完整义务见 [`NOTICE.md`](NOTICE.md)，许可原文见
  [`files/LICENSE.md`](files/LICENSE.md)。

---

## 结构

```
files/
  rig.json           # 绑定数据（schema 2, version 1.0.0）
  avatar.png         # 角色头像（228 KB）
  LICENSE.md         # 上游许可原文（逐字收录）
  parts/             # 39 个部件图层（真透明 PNG）
    face_base.png    body_inner.png    back_hair.png
    hair_bangs.png   hair_side_L.png   hair_side_R.png
    whale_tail.png   jacket_torso.png  skirt_pleated.png
    headdress_main.png                # 头饰/领结/领口/眼/眉/口 …
```

**画布** 1152 × 1536 · **部件** 39 · **分组**
face ×25 · body ×7 · hair ×4 · accessory ×2 · head ×1

`rig.json` 里每个部件带 `meshCols` / `meshRows`（网格细分）、`pivot`（枢轴）、
`bounds`（包围盒）、`zIndex`（渲染顺序）、`visible` / `opacity`。
`parts[].src` 写的是**引擎仓库内的路径**（如
`./characters/ai-deepseek/parts/whale_tail.png`），与包目录不一致 ——
解析器为此做了多基准回退。

---

## 来源

- **引擎**：<https://github.com/Misakago/langcore-live2d-studio>（AGPL-3.0）
- **角色包**：同仓库 `public/characters/ai-deepseek/`
- **在线试玩**：<https://langcore-live2d-studio.togetherconsider.workers.dev/?char=ai-deepseek>
- **原作**：<https://www.pixiv.net/artworks/148186519>

---

## 与本仓其它 DeepSeek 资产的关系

| 资产 | 形态 | 许可 |
|---|---|---|
| `deepseek-chan` | VRM 3D | CC BY-NC-SA 4.0 |
| `dsh-whale-girl-live2d` | Cubism 3 | CC BY-NC-SA 4.0 |
| **`deepseek-chan-langcore`（本资产）** | **LangCore 拆层包** | **CC BY-NC-SA 4.0** |

三者同属 DeepSeek 娘角色链、同许可、同署名义务。
