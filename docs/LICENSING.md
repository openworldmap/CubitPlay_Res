# 许可政策（LICENSING）

> 本仓的许可分两层，**互不覆盖**。这是最容易出错的地方，请完整读完。

---

## 一、两层许可模型

| 层 | 范围 | 许可 | 由谁决定 |
|---|---|---|---|
| **代码层** | `tools/`、`docs/`、`catalog/schemas/`、本仓 README 与文档 | MIT | 本仓作者 |
| **资产层** | `assets/<slug>/` 下的**全部内容** | **各自独立** | **上游作者** |

⚠️ **根目录的 MIT 不适用于 `assets/`。**

```
CubitPlay_Res/LICENSE              → MIT，只管代码与文档
assets/deepseek-chan/LICENSE       → CC BY-NC-SA 4.0，管这个资产
assets/deepseek-chan/NOTICE.md     → 署名要求
```

把根目录 MIT 理解为「整个仓库都是 MIT」是**错误的**，会让下游踩合规坑。

---

## 二、许可分级

消费端应**只依赖 manifest 的机器可读字段**做自动化决策，不要人工判断。

### T0 — 自由可用（`commercialUse: true`）

`CC0-1.0` / `CC-BY-4.0` / `MIT` / `Apache-2.0` 等。

- 可商用、可闭源分发、可改
- 通常仍需署名（除非 CC0）

### T1 — 署名受限（`commercialUse: true` + `shareAlike: true`）

`CC-BY-SA-4.0`。

- 可商用，但改作须以相同协议发布
- 闭源产品需注意：SA 只约束「改作物」，不改动的独立组件不受影响

### T2 — 非商用（`commercialUse: false`）⚠️

`CC-BY-NC-SA-4.0`、`CC-BY-NC-ND-4.0` 等。

- **不可商用** —— 商业版产品必须排除
- 需署名
- 改作须同协议（ND 则连改作都不允许）

**本仓当前唯一资产 `deepseek-chan` 属于 T2。**

### T3 — 禁止再分发（不收录）

作者声明「仅供个人使用」但许可允许的 —— 不适合公开资源仓，
且无法向第三方分发。除非获得单独书面授权，否则不收录。

### T4 — 许可不明

`UNKNOWN` / `NOASSERTION` / 无许可声明。

**一律不收录。** 校验器 F 组会直接拒绝。这是硬红线，不是建议。

---

## 三、消费端接入（商用 gate）

```js
const catalog = await fetch('/catalog/index.json').then(r => r.json());

const allowed = catalog.assets.filter(a => a.license.commercialUse === true);
const blocked = catalog.assets.filter(a => a.license.commercialUse !== true);

if (blocked.length) {
  console.warn(
    `商用构建排除 ${blocked.length} 个资产：` +
    blocked.map(a => `${a.slug}(${a.license.spdxId})`).join(', ')
  );
}
```

`catalog/index.json` 顶层的 `commercialUseAllowed` 字段已预先算好允许列表，
可直接使用。

**判定必须用 `=== true` 严格比较**，不能用真值判断 —— 缺字段时应视为
「不允许」而非「允许」。

---

## 四、署名要求

`attribution.attributionRequired === true` 时，消费端**必须**在用户可见处展示：

```
attribution.attributionText   ← 单行，直接渲染
```

或在资产 credits 展开为完整列表。UI 空间受限时用 `attributionText`；
详情页用 `credits[]` 表格。

**署名不得被改写、翻译后替代、或因「不便展示」而省略。**
换语言可以（放 `credits[].url`），但不能没有。

### 改作后重新导出

若你修改了模型并重新导出 `.vrm`：

1. **不得删除原 VRM meta 里的署名字段**（`VRMC_vrm.meta` 内已有作者信息）
2. 改作物的许可同样是 CC BY-NC-SA 4.0
3. 应在改作物内保留本仓的 `NOTICE.md` 副本

---

## 五、入库前的许可核查清单

加资产前逐条确认：

- [ ] 上游有明确的许可声明（非默认「保留所有权利」）
- [ ] SPDX 标识能确定（如 `CC-BY-NC-SA-4.0`）
- [ ] 已取得许可全文，逐字存入资产目录 `LICENSE`
- [ ] `commercialUse` 字段与 SPDX **实际语义**一致（NC 系列必为 `false`）
- [ ] `attributionRequired` 与上游要求一致
- [ ] `credits[]` 覆盖上游声明的**所有**作者与制作者
- [ ] 已确认上游允许**再分发**（部分许可允许使用但禁止再分发）
- [ ] 若涉及第三方 IP / 角色，已在 `NOTICE.md` 写明非官方声明

### 特别注意「允许使用 ≠ 允许再分发」

某些素材站（如多数 3D 模型市场）允许你**使用**模型，但禁止你把模型文件
**再分发**给别人。收录进公开资源仓 = 再分发。**这类素材不得入库。**

---

## 六、当前资产许可一览

| slug | SPDX | 商用 | 署名 | 同协议 | 层级 |
|---|---|:---:|:---:|:---:|:---:|
| `deepseek-chan` | CC-BY-NC-SA-4.0 | ❌ | ✅ | ✅ | T2 |

上游：<https://github.com/tegnike/deepseek-chan-vrm>

---

## 七、许可问题的求助

若某资产需要商用但上游是 NC：

1. **联系原作者**申请单独授权 —— 这是唯一干净的路径
2. 找许可更宽松的**替代资产**（CC0 / CC-BY / MIT）
3. **不要**「先入库再说」—— 已公开的仓库等于已再分发，事后无法收回

本仓立场：**宁可资产少，不可许可脏。**
