# CubitPlay_Res — 仓库架构设计

> 版本 v1 · 2026-11-28 · OpenWorldMap / CubitPlay 平台资源仓

## 一、定位

**CubitPlay_Res 是 CubitPlay 平台的「资源契约仓」，不是代码仓。**

它承载三类东西：

1. **资产**（assets）—— 3D 模型、贴图、音频、动画等二进制素材，走 Git LFS
2. **契约**（catalog + schemas）—— 机器可读的资产清单与 JSON Schema
3. **工具**（tools）—— 校验器与 CI，保证契约与资产不脱节

**为什么资源与契约要同仓**：消费端（游戏运行时 / Web 播放器 / CubitPlay Agent）拉一次
clone 就能同时拿到「素材本体 + 它该被怎么用 + 校验它没坏的脚本」。分离到两个仓
会引入版本对齐问题——素材更新了但 schema 没更新，是这类仓库最常见的腐化方式。

## 二、目录结构

```
CubitPlay_Res/
├── README.md                     # 仓库入口：定位、快速开始、目录导航
├── CONTRIBUTING.md               # 贡献指南：如何加一个资产
├── LICENSE                       # 仓库自身许可（内容协议，见 §6）
├── .gitattributes                # LFS 追踪规则
├── .gitignore
├── .editorconfig
├── docs/
│   ├── ARCHITECTURE.md           # 本文件
│   ├── ASSET_CONVENTION.md       # 资产目录约定 + manifest 字段语义
│   ├── LICENSING.md              # 许可分级与合规流程
│   ├── GTA-PROMPT-CANDIDATES.md  # GTA 类公开提示词候选台账（数据模型 / 工具链）
│   └── GTA-PROMPT-LEDGER.md      # 候选台账可读索引（自动生成）
│
├── assets/
│   └── <asset-slug>/             # 一个资产一个目录
│       ├── manifest.json         # 资产契约（必填）
│       ├── LICENSE               # 该资产的上游许可全文（必填）
│       ├── NOTICE.md             # 署名声明（必填）
│       ├── README.md             # 人类可读说明（必填）
│       ├── preview/              # 预览图（.png/.jpg/.webp）
│       └── files/                # 实际二进制资产（VRM / GLB / blend / …）
│
├── catalog/
│   ├── index.json                # 全量资产索引（由 tools/build_catalog.py 生成）
│   ├── gta_prompt_pool.json.gz   # GTA 候选池：抓取原文 + 元数据（唯一事实源）
│   ├── gta_prompt_link_check.json# 来源链接抽样探测报告
│   └── schemas/
│       ├── asset-manifest.schema.json       # manifest 契约的机器可读定义
│       └── gta-prompt-candidate.schema.json  # GTA 候选项契约
│
├── tools/
│   ├── build_catalog.py          # 扫描 assets/ 生成 catalog/index.json
│   ├── validate.py               # 校验器：7 组检查（结构/Schema/引用/校验和/LFS/许可/卫生）
│   ├── test_mutations.py         # 校验器的变异测试 —— 证明断言不是恒真
│   ├── build_gta_prompt_ledger.py  # GTA 候选台账构建器（幂等，可复现）
│   ├── check_gta_prompt_links.py  # GTA 候选来源链接抽样自检
│   ├── test_gta_prompt_ledger.py   # GTA 台账测试（41 项，含变异测试）
│   └── requirements.txt          # 空依赖声明（工具链刻意零第三方依赖）
│
└── .github/workflows/
    └── validate.yml              # CI：每次 push/PR 跑 validate.py + 变异测试 + JSON 检查
```

### 二进制资产走 Git LFS

| 项 | 规则 |
|---|---|
| 追踪方式 | `.gitattributes` 按扩展名声明（`*.vrm` `*.blend` `*.png` … → `filter=lfs`） |
| 阈值 | **8 MB** —— 超过必须走 LFS（校验器 E 组强制） |
| 硬阻塞 | GitHub 单文件 >50 MB 无法入库；本仓校验器会直接报错 |
| 文本例外 | `*.md` `*.json` `*.yml` `*.py` `*.sh` 显式 `-filter -diff` —— 保持可读可 diff |
| 检出校验 | 校验器检测「仍是 LFS 指针未还原」并报错（`git lfs pull` 可修） |

**为什么用 LFS 而不是直接入库**：33 MB 的 VRM 直接进普通 git，会让每次 clone
（哪怕只改一行文档）都拖 60 MB 历史。LFS 把大 blob 存到专门的存储，
git 历史里只留一个 130 字节的指针。

**`.gitattributes` 的书写顺序有讲究**：gitattributes 遵循「后出现的规则覆盖先出现的」，
所以本文件按「先声明通用，再声明例外」组织，**每个扩展名只在一处被完整定义**，
避免重复声明互相覆盖。

### 目录命名规范

| 层级 | 规则 | 示例 |
|---|---|---|
| `assets/<slug>/` | 小写 kebab-case，ASCII，全局唯一 | `deepseek-chan` |
| `assets/<slug>/files/` | 二进制资产本体，文件名用 `<slug>-<variant>.<ext>` | `deepseek-chan-vrm1.vrm` |
| `assets/<slug>/preview/` | 预览图，`preview-01.png` 序号命名 | `preview-01.png` |

**为什么 slug 全局唯一**：catalog 是扁平的 `slug -> asset` 映射，重名会导致
消费端静默覆盖。用 slug 作主键并在 CI 里强制唯一。

## 三、资产契约（manifest.json）

每个资产目录必须有一个 `manifest.json`，schema 见 `catalog/schemas/asset-manifest.schema.json`。

```json
{
  "schemaVersion": "1.0",
  "slug": "deepseek-chan",
  "name": "DeepSeek-chan",
  "displayName": { "zh-CN": "DeepSeek 娘", "en": "DeepSeek-chan" },
  "summary": "…",
  "category": "character-3d",
  "tags": ["vrm", "anime", "mascot", "deepseek"],
  "version": "1.0.0",
  "updated": "2026-11-28",
  "license": {
    "spdxId": "CC-BY-NC-SA-4.0",
    "commercialUse": false,
    "attributionRequired": true,
    "shareAlike": true,
    "url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    "licenseFile": "LICENSE"
  },
  "attribution": {
    "required": true,
    "noticeFile": "NOTICE.md",
    "credits": [
      { "role": "Original character", "name": "上善无形", "url": "https://www.bilibili.com/opus/1231977657712771073" },
      { "role": "Maid design", "name": "ZipZipPipe", "url": "https://t.bilibili.com/1231980045693616162" },
      { "role": "3D model", "name": "ニケ" }
    ],
    "attributionText": "Original character 溟月 (Mingyue) by 上善无形 / Maid design by ZipZipPipe / 3D model by ニケ / Licensed under CC BY-NC-SA 4.0"
  },
  "files": [
    {
      "id": "vrm1",
      "role": "primary",
      "format": "vrm",
      "formatVersion": "1.0",
      "path": "files/deepseek-chan-vrm1.vrm",
      "size": 33616628,
      "checksum": { "algo": "md5", "value": "80d933647b0e134f1c8d5c7f861fc41b" },
      "lfs": true,
      "technical": {
        "triangles": 92344,
        "meshes": 66,
        "nodes": 295,
        "humanoidBones": 53,
        "expressions": 41,
        "springBoneGroups": 4,
        "textures": 8,
        "animations": 0
      }
    }
  ],
  "previews": [ { "path": "preview/preview-01.png", "role": "turnaround", "caption": { "zh-CN": "三视图" } } ],
  "source": {
    "type": "upstream",
    "repository": "https://github.com/tegnike/deepseek-chan-vrm",
    "path": "DeepSeek-chan.vrm",
    "retrieved": "2026-11-28",
    "upstreamLicense": "CC-BY-NC-SA-4.0"
  },
  "integrity": {
    "verified": true,
    "verifiedAt": "2026-11-28",
    "method": "chunked-range-download + byte-exact segment comparison against upstream"
  }
}
```

### 字段语义要点

- `schemaVersion` —— **只增不改**。破坏性变更走 `2.0`，消费端按 semver 判断。
- `slug` —— 主键，改名等于换资产（破坏性）。
- `version` —— 资产自身的语义化版本，不是仓库版本。
- `license.commercialUse` —— **布尔**，消费端可直接据此 gate 商用场景。
- `attribution.attributionText` —— 可直接嵌入 UI 的单行署名串。
- `files[].checksum` —— **每个文件**都必须有。CI 会重新计算并比对。
- `files[].technical` —— 引擎无关的技术参数，让消费端选型时不必下载文件。
- `integrity.method` —— 记录校验方式，溯源用。

## 四、为什么是 JSON 而不是 YAML

| | JSON | YAML |
|---|---|---|
| JSON Schema 支持 | 原生 | 需转换 |
| 解析器 | 任何语言都有 | Python 需 PyYAML 依赖 |
| 注释 | 不支持 | 支持 |
| 歧义 | 无 | 有（`yes/no`、日期、锚点） |

**决定**：契约用 JSON（严格、可 schema 校验、零依赖解析）。**人写的说明用 Markdown**，
两者分离，各自用各自最合适的工具。README/NOTICE 里可以自由写表格和链接。

## 五、工具链

### 5.1 `tools/validate.py` —— 一条命令跑完全部检查

```bash
python3 tools/validate.py            # 校验当前仓
python3 tools/validate.py --strict   # 额外要求 warnings 归零
```

检查项（全部零第三方依赖，只用标准库）：

| 组 | 检查 |
|---|---|
| A 结构 | 每个 `assets/*/` 有 manifest.json / LICENSE / NOTICE.md / README.md / files/ |
| B Schema | manifest.json 通过 JSON Schema 校验（内置轻量校验器，无需 `jsonschema`） |
| C 引用完整性 | manifest 里每个 `path` 文件真实存在；每个 `files/previews` 路径可解析；`licenseFile` / `noticeFile` 存在 |
| D 校验和 | 重新计算每个文件的 size 与 checksum 并与 manifest 比对 |
| E LFS | 大文件（≥8MB）必须声明 `lfs: true`；检出后不得**仍是** LFS 指针（未 `git lfs pull`） |
| F 许可 | `commercialUse` 与 SPDX 家族一致（NC ⇒ 禁商用）；`attributionRequired` 时 credits 与 attributionText 非空 |
| G 目录卫生 | 无超大普通文件（>50MB 未走 LFS）、无临时/隐藏文件、无密钥形态字符串 |

### 5.2 `tools/test_mutations.py` —— 证明断言不是恒真

一个永远返回 true 的断言等于没有断言。本脚本对仓库副本注入 18 类故障，
验证校验器**确实**报错；再修复，验证**确实**恢复全绿。

```bash
python3 tools/test_mutations.py    # 39 项断言，期望全部 PASS
```

覆盖的变异：删必填字段、slug 不一致、篡改 checksum / size、引用不存在的文件、
目录穿越、NC 却标可商用、要求署名但 credits 为空、大文件标 lfs=false、
缺 LICENSE / NOTICE.md、坏 JSON、混入临时文件、混入密钥、未知许可、
enum 值非法、slug 命名违规、preview 指向不存在文件。

### 5.3 `tools/build_catalog.py` —— 生成消费端索引

```bash
python3 tools/build_catalog.py           # 写 catalog/index.json
python3 tools/build_catalog.py --check   # CI 用：索引与实际不一致则退出码 1
```

`catalog/index.json` 是**生成物**，不手改。CI 校验它与 `assets/` 同步。

### 5.4 CI

`.github/workflows/validate.yml`：push / PR 触发，三个 job：

| Job | 作用 |
|---|---|
| `validate` | `validate.py --strict` + `build_catalog.py --check` + LFS 还原检查 + 工作区干净检查 |
| `mutation-test` | `tools/test_mutations.py` —— 防止校验器退化成恒真断言 |
| `json-lint` | 所有 `.json` 可解析 |

`validate` job 是本仓**防腐化的核心** —— 它保证「manifest 说的」和「仓库里有的」
永远一致。`mutation-test` 保证**校验器本身**不退化。

## 六、许可政策

**仓库自身的代码/工具**：`MIT`（见根 `LICENSE`）。

**资产**：每个资产独立许可，取值来自 SPDX。分级：

| 等级 | SPDX 前缀 | 商用 | 署名 | 同协议 | 可入本仓 |
|---|---|---|---|---|:---:|
| 宽松 | `CC0-*`, `CC-BY-*`, `MIT`, `Apache-2.0` | ✅ | 视 | ❌ | ✅ |
| 限制 | `CC-BY-NC-*`, `CC-BY-NC-SA-*` | ❌ | ✅ | 视 | ✅ **必须标 `commercialUse:false`** |
| 禁止 | `CC-BY-NC-ND-*`（禁止改作） | ❌ | ✅ | ❌ | ⚠️ 仅原样分发 |
| 未知 | 无 SPDX | ❓ | ❓ | ❓ | ❌ **不得入库** |

**硬规则**：

1. 资产入库必须带 `LICENSE`（上游许可全文）与 `NOTICE.md`（署名声明）。
2. `commercialUse: false` 的资产**禁止**出现在任何商用构建里 —— 消费端按 manifest 字段 gate。
3. 改作资产时，`creditNotation`/`attribution` 字段**不得删除**原作者声明。
4. 许可不明 = 不可用。宁可不用，不冒法律风险。

## 七、可扩展性设计

| 未来需求 | 当前设计如何承接 |
|---|---|
| 加新资产类型（音频/贴图集） | `category` + `files[].format` 已是枚举可扩展；目录约定不绑 VRM |
| 加新消费端（Unity / Godot / Web） | `catalog/index.json` + manifest 是引擎无关契约，各端自行实现 loader |
| 资产多语言 | `displayName` / `summary` / `preview[].caption` 用 `zh-CN`/`en` map，可继续加 locale |
| 资产版本并存（v1 和 v2 同时在架） | `version` 字段 + `files[].id`（如 `vrm1`）支持多 variant 并存 |
| 私有资产 | 未来加 `visibility` 字段；当前只放可公开分发的 |
| 资产评分/审核 | `catalog/index.json` 可加 `status: draft\|reviewed\|published` |
| 自动化流水线 | `tools/` 是纯 Python 脚本，易被 CI/其它 agent 调用 |

## 八、兼容性

- **向后兼容**：新增字段一律可选；消费端必须容忍未知字段。
- **向前兼容**：破坏性变更走 `schemaVersion` 大版本号。
- **跨仓兼容**：`files[].checksum` 用 `algo` + `value` 字段，可支持 sha256/sha512 升级，
  未来把 md5 换成 sha256 不改结构。
- **与上游兼容**：manifest 记录 `source.repository` + `source.path` + `retrieved`，
  任何人都能溯源复核。

## 九、仓库可见性与消费端认证

| 项 | 当前状态 | 影响 |
|---|---|---|
| 仓库可见性 | **private**（GitHub 用户 `openworldmap` 名下） | 匿名 API / raw 访问返回 404，消费端必须带认证 |
| 消费端拉取 | SSH key（`openworldmap-github` 别名）或 HTTPS + PAT | 需在部署侧配置凭据 |
| 索引读取 | `catalog/index.json` 走 raw URL + `Authorization` 头 | 小体积，无需 clone 整个仓 |

**设计意图**：资源仓在「资产未定稿」阶段保持 private，避免半成品资产被外部引用。
转 public 只需改仓库设置 —— 消费端代码若已按「带认证」写，公开后依然可用
（多余的认证头不会被拒）。

⚠️ **private 仓的 LFS 流量会计入账户配额**，且 GitHub 对单仓 LFS 存储有上限。
资产量增长后应评估是否转 public 或迁移 LFS 存储。

---

## 十、命名与元数据一致性

本仓遵循 `.editorconfig`（UTF-8 / LF / 末尾换行 / 缩进 2 空格），与上游
`AgentSync` 的知识库风格保持一致，便于同生态工具链处理。
