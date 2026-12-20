# 资产目录约定（ASSET_CONVENTION）

> 本文件定义 `assets/<slug>/` 的目录结构与 `manifest.json` 字段语义。
> Schema 机器可读版见 [`../catalog/schemas/asset-manifest.schema.json`](../catalog/schemas/asset-manifest.schema.json)。

---

## 一、目录结构

```
assets/<slug>/
├── manifest.json     # 资产契约（必填）
├── LICENSE           # 上游许可全文（必填）
├── NOTICE.md         # 署名声明（必填）
├── README.md         # 人类可读说明（必填）
├── preview/          # 预览图（必填目录）
│   └── preview-01.png
└── files/            # 二进制资产本体（必填目录）
    └── <slug>-<role><n>.<ext>
```

### 命名规则

| 项 | 规则 | 例 |
|---|---|---|
| 目录名（slug） | 小写 kebab-case，`^[a-z0-9]+(-[a-z0-9]+)*$`，2–64 字符 | `deepseek-chan` |
| 文件名 | `<slug>-<fileId>.<ext>` | `deepseek-chan-vrm1.vrm` |
| 预览图 | `preview-<NN>.<ext>`，NN 两位递增 | `preview-01.png` |

**slug 即全局主键。** 改名 = 换资产，所有下游引用会断。

---

## 二、必备文件职责

### `manifest.json` — 资产契约

机器可读的事实源。**消费端只应读这个文件**，不应解析 README 或 NOTICE.md。

关键设计：**许可与署名信息在 manifest 里是结构化的**，消费端因此可以做
自动化的商用 gate，无需人工阅读散文。

```jsonc
{
  "license": {
    "spdxId": "CC-BY-NC-SA-4.0",
    "commercialUse": false,        // ← 消费端的商用 gate 依据
    "attributionRequired": true,
    "shareAlike": true,
    "url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    "licenseFile": "LICENSE"
  },
  "attribution": {
    "required": true,
    "noticeFile": "NOTICE.md",
    "credits": [ { "role": "...", "name": "...", "url": "..." } ],
    "attributionText": "可直接嵌入 UI 的单行署名串"
  }
}
```

### `LICENSE` — 上游许可全文

**逐字复制上游的许可文本**，不要重写、不要摘要。
若上游无许可文件 → 资产不得入库（校验器 F 组会拒绝 `UNKNOWN` / `NOASSERTION`）。

### `NOTICE.md` — 署名声明

- 上游作者姓名、角色、出处链接
- 许可要点速查表（免费？商用？署名？改作？）
- 非官方声明（若涉及第三方 IP 或角色）
- 消费端接入提示（给工程师看的字段用法）

**这一份是给人看的**，但同样被校验器要求存在。

### `README.md` — 人类可读说明

- 概览表（格式、面数、骨骼、表情、体积）
- 使用方式（VRoid / Unity / Blender / Web）
- 改造注意事项（上游作者的坑，值得原样保留）
- 许可与署名摘要
- 来源与完整性（上游 URL + 获取日期 + 校验和 + 校验方法）

---

## 三、manifest 字段语义

### 顶层字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|:---:|---|
| `schemaVersion` | string | ✅ | manifest 契约版本，格式 `主.次`。破坏性变更提升主版本号 |
| `slug` | string | ✅ | 全局主键，必须等于目录名 |
| `name` | string | ✅ | 技术名 |
| `displayName` | object | — | BCP-47 语言标签 → 显示名 |
| `summary` | string | — | 描述，可含 markdown，≤2000 字符 |
| `category` | enum | ✅ | 资产大类，见下 |
| `tags` | string[] | — | 检索标签，小写 kebab-case，≤32 个 |
| `version` | semver | ✅ | 资产自身版本 |
| `updated` | date | — | `YYYY-MM-DD` |
| `license` | object | ✅ | 见下 |
| `attribution` | object | ✅ | 见下 |
| `files` | array | ✅ | 可消费文件列表 |
| `previews` | array | — | 预览图列表 |
| `source` | object | ✅ | 来源溯源 |
| `integrity` | object | — | 完整性校验记录 |
| `assetLevel` | enum | — | 入库级别：`full`（文件已入库）/ `metadata-only`（仅元数据，文件不入库）。省略视为 `full` |

### `assetLevel`（入库级别）

本仓把「收录元数据」与「收录文件本体」显式分开。

| 值 | 含义 | 配套字段 |
|---|---|---|
| `full` | 文件本体已入库 | `files[].distributed = true`，`integrity.notVendored = false` |
| `metadata-only` | **文件本体不入库** | `files[].distributed = false`，`files[].notVendoredReason` 非空，`integrity.notVendored = true`，`source.type = "metadata-only"` |

`metadata-only` 用于两种情形：

1. 上游 VRM 内嵌 meta 声明 `allowRedistribution=false` 或 `modification=prohibited`；
2. 上游许可文本未明确授予再分发（如「未核实具体文件的再分发许可」）。

**规则**：`assetLevel=metadata-only` 时，`files[].path` 指向的文件**允许不存在**；
校验器只检查路径格式与防目录穿越，不检查存在性。
但反过来，声称 `full` 而文件缺失，校验器必须报错 —— 这是防止「谎报入库级别」的底线。

消费端必须先读 `assetLevel` 再决定是否去取文件。

### `category` 枚举

```
character-3d  environment-3d  prop-3d  texture
audio         music           sfx      animation
ui            font            document other
```

新增类型需**同时**更新 schema 的 enum —— 这是有意的摩擦：
类别是消费端路由的依据，不能随手加。

### `files[]` 字段

| 字段 | 说明 |
|---|---|
| `id` | 资产目录内唯一标识，`^[a-z0-9][a-z0-9._-]*$`，如 `vrm1` / `blend1` |
| `role` | `primary`（主要消费目标）/ `source`（工程源文件）/ `variant` / `texture` / `audio` / `supplementary` |
| `format` | `vrm` / `blend` / `glb` / `png` / `wav` … 枚举，新格式需改 schema |
| `formatVersion` | 如 `1.0`（VRM 版本） |
| `path` | 相对资产根，必须落在 `files/` 或 `preview/` 下 |
| `size` | 字节数（校验器会重算比对） |
| `checksum` | `{algo, value}`，校验器会重算比对 |
| `lfs` | 是否走 Git LFS。**≥8MB 必须 true** |
| `technical` | 引擎无关技术参数，让消费端**不下载文件**即可评估 |

`technical` 的价值：消费端做「预算筛选」（如「只加载 <100k 面的角色」）时，
读索引即可，无需拉 33MB 的模型。

### `source` 字段

| 字段 | 说明 |
|---|---|
| `type` | `upstream`（外部仓库）/ `original`（本仓原创）/ `derived`（加工自其它资产）/ `mirrored`（镜像同步） |
| `repository` | 上游仓库 URL（`type=upstream` 时**必填**，schema 强制） |
| `path` | 上游仓库内路径 |
| `retrieved` | 获取日期 |
| `upstreamLicense` | 上游声明的 SPDX |
| `commit` | 上游 commit SHA（若可获取） |

### `integrity` 字段

记录校验方法与结论，供审计与争议追溯。

```json
{
  "verified": true,
  "verifiedAt": "2026-11-28",
  "method": "chunked HTTP Range download + per-chunk length validation + byte-exact segment comparison against upstream",
  "notes": "首次尝试 raw 直连长连接被掐断，size 恰好匹配但内容全错 —— 校验必须逐字节比对"
}
```

**`notes` 里记录踩过的坑是有价值的**，能防止后来者重复同样的错误。

---

## 四、扩展性约定

### 加一个新字段（向后兼容）

直接加到 schema 的 `properties`，并设为非必填。消费端应容忍未知字段。

### 改字段语义（破坏性）

1. 提升 `schemaVersion` 主版本号（`1.0` → `2.0`）
2. 在 `docs/ARCHITECTURE.md` 记录变更
3. 重新生成 `catalog/index.json`

### 加一个新资产类型

1. 往 schema 的 `category` / `format` enum 加值
2. 更新 `docs/ARCHITECTURE.md` 的分类表
3. 加一个资产验证一遍

### 加一个新资产

见 [../CONTRIBUTING.md](../CONTRIBUTING.md)。

---

## 五、禁止事项

| ❌ 禁止 | 原因 |
|---|---|
| 手改 `catalog/index.json` | 生成物，会被 CI 判为不同步 |
| 资产目录内放临时文件 | 校验器 G 组会报错 |
| 根目录 LICENSE 覆盖资产许可 | 许可污染 —— 第三方资产必须独立授权 |
| 用 `UNKNOWN` / `NOASSERTION` 许可 | 校验器 F 组会拒绝 |
| ≥8MB 文件标 `lfs: false` | 校验器 E 组会报错，且会撑爆 clone |
| manifest 引用 `assets/<slug>/` 之外的路径 | 校验器 C 组会拒绝（防目录穿越） |
| 在任何文本文件里放密钥 | 校验器 G 组会扫出来 |
