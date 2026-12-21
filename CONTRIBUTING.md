# 贡献指南（CONTRIBUTING）

> 加一个资产到 CubitPlay_Res。照做即可，全程约 10 分钟。

---

## 快速清单

```
assets/<slug>/
├── manifest.json     ✅ 契约
├── LICENSE           ✅ 上游许可全文
├── NOTICE.md         ✅ 署名声明
├── README.md         ✅ 说明
├── preview/          ✅ 至少一张图
└── files/            ✅ 至少一个文件
```

跑通两条命令就绪：

```bash
python3 tools/validate.py          # 必须 exit 0
python3 tools/build_catalog.py     # 重新生成索引
```

---

## 步骤 1：准备目录

```bash
SLUG=my-asset
mkdir -p assets/$SLUG/files assets/$SLUG/preview
cp /path/to/upstream/LICENSE assets/$SLUG/LICENSE
```

**slug 规则**：小写 kebab-case，`^[a-z0-9]+(-[a-z0-9]+)*$`，2–64 字符。
slug 一旦发布就是公开 API，改名会断掉所有下游引用。

---

## 步骤 2：放文件

```bash
cp /path/to/model.vrm assets/$SLUG/files/$SLUG-vrm1.vrm
cp /path/to/preview.png assets/$SLUG/preview/preview-01.png
```

**大文件（≥8MB）必须走 Git LFS。** 本仓 `.gitattributes` 已配好规则：

```
*.vrm   *.blend  *.glb  *.gltf  *.fbx  *.obj   → LFS
*.wav   *.mp3    *.ogg  *.flac  *.png  *.jpg   → LFS
*.md    *.json   *.yml  *.txt   *.py   *.sh     → 普通 git
```

若新格式没被覆盖，在 `.gitattributes` 的 LFS 段加一行。

---

## 步骤 3：算校验和

```bash
cd assets/$SLUG
for f in files/*; do
  echo "$(md5sum "$f")"
done
```

同时记下 `size`：

```bash
stat -c'%n %s' files/*
```

---

## 步骤 4：写 manifest.json

照着 schema 写。**最快的方式是复制现有资产改**：

```bash
cp assets/deepseek-chan/manifest.json /tmp/my-manifest.json
```

字段语义见 [`docs/ASSET_CONVENTION.md`](docs/ASSET_CONVENTION.md)。

最容易出错的三处：

### 4.1 `slug` 必须等于目录名

```json
{ "slug": "my-asset" }   // ← 必须与 assets/my-asset/ 一致
```

### 4.2 `path` 必须落在 `files/` 或 `preview/` 下

```json
{ "path": "files/my-asset-vrm1.vrm" }   // ✅ 相对资产根
{ "path": "assets/my-asset/files/x.vrm" }  // ❌ 校验器拒绝
```

### 4.3 许可字段必须与 SPDX 语义一致

```json
{
  "license": {
    "spdxId": "CC-BY-NC-SA-4.0",
    "commercialUse": false,        // NC 系列必须是 false
    "attributionRequired": true,
    "shareAlike": true,
    "url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    "licenseFile": "LICENSE"
  }
}
```

**`UNKNOWN` / `NOASSERTION` 会被校验器直接拒绝。**

---

## 步骤 5：写 NOTICE.md

必须包含：

1. **署名文本**（可直接复制的代码块）—— 与 manifest 的 `attributionText` 一致
2. **署名明细表** —— 角色 / 姓名 / 出处链接
3. **许可要点速查** —— 免费？商用？署名？改作？
4. **非官方声明**（若涉及第三方 IP）
5. 消费端字段用法提示

---

## 步骤 6：写 README.md

建议包含：

- 概览表（格式、面数、骨骼、表情、体积）
- 使用方式（VRoid / Unity / Blender / Web，按需）
- **改造注意事项** —— 上游作者的坑，值得原样保留
- 许可与署名摘要
- 来源与完整性（上游 URL、获取日期、校验和、校验方法）

---

## 步骤 7：校验

```bash
python3 tools/validate.py
```

期望输出：

```
── 分组汇总 ──
  ✅ my-asset/A         通过  1  失败  0  警告  0
  ✅ my-asset/B         通过  3  失败  0  警告  0
  ...
  合计：通过 15 / 失败 0 / 警告 0
```

有任何 error 就按提示改。**不要绕过校验器** —— CI 也会跑同样的检查。

---

## 步骤 8：生成索引 + 提交

```bash
python3 tools/build_catalog.py
git add assets/ catalog/index.json .gitattributes
git commit -m "feat(assets): add my-asset"
git push
```

CI 会再跑一遍 `--strict` 和 `--check`。

---

## 自动化入库流程（推荐）

手写 manifest 容易漏字段、算错校验和、或踩到许可红线。仓库提供了完整的
「检索 → 验证 → 入库 → 索引」工具链：

```
candidates.json  ──►  tools/ingest_asset.py  ──►  assets/<slug>/  ──►  tools/build_catalog.py
   （候选清单）          （入库器）                  （合规资产目录）      （消费端索引）
```

### 1. 写候选清单

`candidates.json` 是一个数组，每项描述一个候选资产。两种来源模式：

```jsonc
// A. 本地已下载（需要字节级验证）
{
  "slug": "my-vrm",
  "name": "My VRM",
  "localPath": "/tmp/my.vrm",
  "fileName": "my-vrm.vrm",
  "format": "vrm",
  "repository": "https://github.com/owner/repo",
  "sourcePath": "models/my.vrm",
  "license": { "spdxId": "MIT", "commercialUse": false,
               "attributionRequired": true, "shareAlike": false,
               "url": "https://.../LICENSE" },
  "credits": [{ "role": "Author", "name": "someone" }]
}

// B. 仅上游元数据（大文件 / 不允许再分发）
{
  "slug": "big-glb",
  "format": "glb",
  "remoteUrl": "https://github.com/owner/repo/releases/download/v1/x.glb",
  "fileName": "x.glb",
  "redistributable": false,
  "redistributionBlockReason": "上游 NOTICE 明确未核实再分发许可",
  "upstreamMetadata": { "size": 144074864, "sha256": "08c3bf...",
                        "triangles": 4875602, "vertices": 2563954 },
  "license": { ... }, "credits": [ ... ]
}
```

### 2. 干跑 → 实跑 → 校验

```bash
python3 tools/ingest_asset.py --candidates candidates.json --dry-run   # 先看分级结果
python3 tools/ingest_asset.py --candidates candidates.json --reindex   # 入库 + 生成索引
python3 tools/validate.py --strict                                     # 必须全绿
```

### 3. 入库器替你做的决定

| 情况 | 入库器行为 |
|---|---|
| VRM 内嵌 meta 声明 `allowRedistribution=false` / `modification=prohibited` | 强制 `metadata-only`，**文件不落地** |
| 候选写了 `redistributable: false` | 同上，并记录 `redistributionBlockReason` |
| 上游给了 SHA-256（`upstreamMetadata.sha256`） | 用作 `checksum`，`verificationLevel=upstream-declared` |
| 本地文件 | 解析 GLB + 提取 VRM 元数据，`verificationLevel=local-byte-verified` |
| 候选缺 `attributionText` | 用 `credits` 自动拼一条（schema 要求非空） |

> ⚠️ `--allow-nonredistributable` 可以强制把禁止再分发的文件写进仓库。
> **默认不要用。** 这条红线由 `tools/test_ingest.py` 的变异测试守着。

### 4. 在副本里演练

```bash
python3 tools/ingest_asset.py --candidates candidates.json --repo /tmp/sandbox --reindex
python3 tools/validate.py --repo /tmp/sandbox --strict
```

`--repo` 让工具链可以在仓库副本/沙箱里跑，不会污染工作区。

---

## 检索与验证工具

| 工具 | 用途 |
|---|---|
| `tools/vrm_census.py` | GitHub 全网普查 `.vrm`/`.glb`，按关键词打分 |
| `tools/deep_repo_scan.py` | codeload tarball 深扫描（绕开 GitHub API 配额） |
| `tools/scan_repo_assets.py` | 单仓 3D 资产树扫描，产出 raw 链接 |
| `tools/fetch_from_tarball.py` | codeload tarball 提取单个文件（raw 直连极慢时的通路） |
| `tools/booth_search.py` | Booth 多语种检索（商品页需 SSR 绕过 Cloudflare） |
| `tools/validate_vrm.py` | VRM 0.x / 1.0 解析，含 humanoid / expression / springBone / LFS / GLB 完整性 |
| `tools/test_validate_vrm.py` | 解析器自检，覆盖 6 种真实导出变体（38 项断言） |
| `tools/resume_fetch.py` | 大文件下载（自动探测直连/镜像通道，选实测最快的；断点续传 + sha256 校验） |
| `tools/parallel_fetch.py` | 并发分片下载（备用；注意 GitHub API 未认证只有 60 次/小时，分片数超配额会被限流） |
| `tools/gen_download_links.py` | 从上游 `catalog.json` + `SHA256SUMS` 生成下载清单（数据自相矛盾则拒绝生成） |
| `tools/make_local_bundle.py` | 把本地下载的模型文件打成独立分发包（不进主仓） |

### 大文件下载：通道选择才是关键

GitHub Release 资产走 `release-assets.githubusercontent.com`。本机实测：

| 通道 | 速度 | 备注 |
|---|---:|---|
| GitHub 直连 | ~10 KB/s | 本 IP 被限速，且并发 Range 请求会被限流到 0 字节 |
| GitHub API 资产端点 | ~22 KB/s | 未认证配额 60 次/小时/IP，分片数超配额直接 403 |
| **`gh-proxy.com` 镜像** | **~9.7 MB/s** | 整文件下载最快（Range 请求仍只有 ~70 KB/s） |

所以 `tools/resume_fetch.py` 的做法是：**探测所有候选通道的实测吞吐，选最快的那个，然后走整文件下载**（镜像下整文件比 Range 快一个数量级）。

```bash
python3 tools/resume_fetch.py \
  "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/grok-classic.glb" \
  out.glb --sha256 08c3bfd6...
```

下载完自动校验 sha256，不匹配则返回非零退出码。

**踩过的坑（已在工具里规避）**：

- `curl -C -` 在"新建空文件 + 服务端 Range 定位"组合下会写出**稀疏文件**（apparent size 正确但内容全是空洞），sha256 必然不匹配。工具改用「显式 Range + 追加写」。
- 预分配成全尺寸再下载，会让 `-C -` 认为已下完，得到全零文件。
- 「第一个可用通道就返回」会误选慢速直连（直连能连通但只有 10 KB/s）。工具改为**测完所有通道取最快**。
- 续传卡死时，前缀可能来自另一条字节流。工具会丢弃已有内容改走整文件路径。

### 为什么模型文件不在主仓里

上游许可禁止再分发，把文件打进本仓并对外分发是合规事故。因此：

- 主仓只收录**元数据**（`assetLevel: metadata-only`）+ 上游直链 + 许可原文
- 想拿文件，用上面的下载器，或让 `tools/make_local_bundle.py` 打成**本地分发包**

```bash
python3 tools/make_local_bundle.py --out local_models.tar.gz \
  --file ~/Downloads/grok-classic.glb --file ~/Downloads/Claude_Toon.vrm
```

这个包不进 git、不对外分发，只供本机使用。

**验证顺序固定为**：先确认来源与角色身份，再做文件级结构验证，最后核许可。
结构有效不代表是目标角色；文件名/README 命中也不构成证据。

---

## 常见问题

### Q：校验器报 `checksum 不符`

文件在你写 manifest 之后被改过（常见于 LFS 未还原时误编辑）。
重新算：

```bash
md5sum assets/my-asset/files/*
```

### Q：报 `仍是 LFS 指针（未 checkout 还原）`

```bash
git lfs pull
```

### Q：报 `文件超过 GitHub 单文件硬阻塞`

>50MB 不能直接入 GitHub。方案：拆分成多个文件，或改用 release 附件 / 外部 CDN，
> 并在 manifest 里改用 `role: "variant"` + 外部 URL。

### Q：上游没给许可

**不入库。** 联系作者，或找替代素材。

### Q：想改已有资产

改 `version`（semver）+ `updated`，保留原 `checksum` 用于溯源历史版本。
`slug` **不要改**。

---

## 代码贡献

`tools/` 的改动请遵守：

- **零第三方依赖** —— 只用 Python 标准库，保证裸 Python 环境可跑
- Python 3.8+ 兼容
- 新增校验规则时，**同时在 `tools/validate.py` 加对应的变异测试用例**
  （见下）

### 校验器改动的自检

新增/修改断言后，务必做变异测试证明断言有效：

```bash
# 注入故障 → 校验器必须报错；修复 → 必须恢复全绿
python3 /tmp/verify_validator.py
```

**一个不会失败的断言等于没有断言。** 变异测试是本仓校验质量的保障手段。

---

## 加一条提示词（Prompt Library）

提示词库是**独立子系统**：`prompts/<slug>/prompt.json`，Schema 见
`catalog/schemas/prompt.schema.json`，校验器 `tools/prompt_lib.py`。

### 1. 建目录

```bash
mkdir -p prompts/<slug>
```

### 2. 写 `prompt.json`

必填字段：

| 字段 | 说明 |
|---|---|
| `id` | 小写短横线，必须等于目录名 |
| `title` | 用途标签（自撰，不是原文标题） |
| `model.name` / `model.vendor` | 模型名与发布方 |
| `model.versionClaim` | **来源自述**的版本号，原样保留 |
| `model.versionVerified` | 是否已用官方页独立确认；没有就填 `false` |
| `source.url` / `source.publisher` | 原文出处 |
| `source.visibility` | `public-readable` 或 `public-preview` |
| `source.retrievedAt` | `YYYY-MM-DD` |
| `source.quoteMethod` | `html-text` / `html-pre` / `image-ocr` / `api-json` / `manual-transcription` |
| `scope.granularity` | `full-scene` / `partial-subject` / `style-and-look` / `pipeline-refine` |
| `sourceText.text` | **来源原文，逐字保留，不改写** |
| `tags` | 小写短横线标签 |

### 3. 铁律

- **原文不改写。** 你的加工放 `enhancedText`，必须带 `rationale`，
  且必须仍包含原文主干句（校验器会查）。
- **增强版不等于原文。** 校验器会把「复制粘贴冒充增强」判为 error。
- **版本没核实就写 `versionVerified: false`。** 校验器会给 warning —— 这是提醒，
  不是错误。别为了消警告而假装核实过。
- **图片 OCR 的原文**必须把 `source.quoteMethod` 写成 `image-ocr`，
  并在 `source.evidence` 里附 `ocr-text` 说明。

### 4. 可选：参数化模板

```json
"template": {
  "template": "Build a {sceneType} with {artStyle} art style in {renderer}.",
  "params": {
    "sceneType": { "default": "fantasy game scene", "description": "场景类型" },
    "artStyle":  { "default": "hand-painted", "description": "画风" },
    "renderer":  { "default": "Three.js", "description": "渲染器" }
  }
}
```

参数有两种取值方式：

- `default` —— 固定文本；
- `section` —— `{"section": 3}` 表示「从 `sourceText` 按 `### 3.` 标题自动抽节」，
  渲染出的是**真实原文内容**，而不是一句人话占位。

### 5. 校验 + 测试

```bash
python3 tools/prompt_lib.py verify        # 必须 0 error
python3 tools/test_prompts.py             # 必须全绿
```

### 6. 新增检索维度

在 `tools/prompt_lib.py` 的 `_match()` 里加规则即可，其余代码不用动。

---

## 加一个 Live2D 模型（Cubism 2D）

> Live2D 与 3D/VRM **共用 manifest 契约**，但**不共用实现**。
> 完整的格式说明、三种清单形态的坑、引用闭合与孤儿判定规则，见
> [`docs/LIVE2D-ASSETS.md`](docs/LIVE2D-ASSETS.md)。

### 1. 先扫一遍，别急着入库

```bash
python3 tools/scan_live2d.py --dir /path/to/model
```

输出会告诉你：主文件是谁、引用闭合如何、哪些是孤儿、动作/表情各多少。

**先读懂这些再决定能不能入库** —— Live2D 包的许可往往写在 `README.md` 而非
`LICENSE` 文件里。

### 2. 写候选清单

Live2D 的候选清单是 `tools/ingest_live2d.py` 的输入，结构与 3D 的 `candidates.json` 类似，
但多了几个 Live2D 专属字段：

```json
{
  "slug": "my-live2d-model",
  "name": "我的 Live2D 模型",
  "category": "character-2d-live2d",
  "packageDir": "/path/to/model",
  "mainFile": "model.model3.json",
  "repository": "https://github.com/owner/repo",
  "sourcePath": "path/inside/repo",
  "license": {
    "spdxId": "CC-BY-NC-SA-4.0",
    "commercialUse": false,
    "attributionRequired": true,
    "shareAlike": true
  },
  "credits": [{"role": "Original artwork", "name": "某某"}],
  "attributionText": "Original artwork by 某某 / Licensed under CC BY-NC-SA 4.0",
  "licenseText": "<LICENSE 全文>",
  "noticeText": "<NOTICE.md 全文>",
  "readmeText": "<README.md 全文>"
}
```

### 3. 上游禁止再分发的 → 必须 metadata-only

```json
{
  "redistributable": false,
  "redistributionBlockReason": "上游 README 明确禁止擅自重新分发模型文件。"
}
```

带这两个字段时，入库器**不会落地任何模型文件**，且必须显式加
`--allow-nonredistributable` 才能执行 —— 这是防止「顺手就打进仓库了」的护栏。

### 4. 干跑 → 实跑 → 校验

```bash
python3 tools/ingest_live2d.py --candidates cand.json --repo . --dry-run
python3 tools/ingest_live2d.py --candidates cand.json --repo .
python3 tools/validate.py --strict
python3 tools/build_catalog.py
```

### 5. 铁律

| 规则 | 为什么 |
|---|---|
| **保留包内子目录结构** | 主文件用**相对路径**引用同包资源（`motions/x.json`），扁平化会让引用全断 |
| **`files/` 里不要放文档** | `LICENSE` / `NOTICE.md` / `README.md` 放资产根目录，不进 `files/` |
| **manifest 里不写 `sourcePath`** | 那只是入库期的本地来源路径，不该进契约 |
| **表情/动作可能不在 `model3.json` 里** | 见下方「三种清单形态」 |
| **未登记资源 ≠ 孤儿** | VTube Studio 清单可能只登记一部分，合法 |

### 6. 三种清单形态（最容易踩的坑）

| 形态 | 文件 | 登记了什么 |
|---|---|---|
| Cubism 3 主清单 | `*.model3.json` | moc / 纹理 / 物理 / cdi3 / 动作 / 表情 |
| VTube Studio 模型清单 | `manifest.json` | 动作组名 + 表情名 + `File` |
| VTube Studio 模型设置 | `*.vtube.json` | `FileReferences.IdleAnimation`（动作）+ `Hotkeys[].File`（表情） |

**真实案例**：`dsh-whale-girl-live2d` 的 44 个表情**全部只在 `manifest.json` 里**；
`YJackie-Li/DeepSeek-chan` 的 8 个动作在 `*.vtube.json` 里。
只读 `model3.json` 会把它们全判成孤儿。

本仓解析器三种都支持，并会把「清单未登记但属于表情/动作扩展名」的文件单列为
**未登记资源**，不当成错误。

### 7. 测试

```bash
python3 tools/test_live2d_parser.py     # Cubism 解析器单元测试
python3 tools/test_live2d_mutations.py  # Cubism 入库器变异测试
```

改了解析器，**必须**同时更新 `tools/test_live2d_parser.py` 的 fixture ——
变异测试的价值在于证明断言不是恒真。

---

## 加一个 LangCore 角色包（拆层 Live2D）

> LangCore 是**另一种 Live2D 容器**（明文 `rig.json` + 部件 PNG，无 `moc3`），
> 与 Cubism **不共用实现**。本节流程与上面一节平行，仅解析器与格式字段不同。

### 1. 认格式

```bash
python3 tools/langcore_parser.py --dir /path/to/pack
```

包里应该有 `rig.json`（`schema: 2`）和 `parts/*.png`。

### 2. 读许可 —— **逐包读，不要套用仓库默认**

LangCore 引擎仓库的代码是 AGPL-3.0、素材默认 CC BY-NC-ND 4.0，
但**每个角色包目录下的 `LICENSE.md` 可以单独声明**。

真实例子：`ai-deepseek` 的包内 LICENSE.md 明确写了
「**不适用** AGPL-3.0，**不套用**仓库默认的 CC BY-NC-ND 4.0」，
按原作者的 **CC BY-NC-SA 4.0** 发布 —— 这是可再分发的。

引擎侧总则与逐角色署名表：

- <https://github.com/Misakago/langcore-live2d-studio/blob/HEAD/docs/ASSETS_LICENSE.md>
- <https://github.com/Misakago/langcore-live2d-studio/blob/HEAD/public/characters/CREDITS.md>

**「作者开放分享声明」不是标准开源许可** → 只能 metadata-only。

### 3. 入库

候选清单加 `"format": "langcore"`，其余字段与 Cubism 一致：

```json
{
  "slug": "my-langcore-pack",
  "format": "langcore",
  "packageDir": "files/",
  "redistributable": true,
  "attribution": {
    "creator": "原作者姓名",
    "sourceUrl": "https://..."
  }
}
```

```bash
python3 tools/ingest_live2d.py --candidates cand.json --repo . --dry-run
python3 tools/ingest_live2d.py --candidates cand.json --repo .
```

### 4. 两个必踩的坑

1. **路径基准不一致** —— `parts[].src` 写的是引擎仓库内路径
   （`./characters/<id>/parts/x.png`），包目录里却是 `parts/x.png`。
   解析器已做多基准回退；**新增解析逻辑时必须保持这个回退**。
2. **元文件不是孤儿** —— `LICENSE.md` / `README.md` / `avatar.png`
   本来就不被 `rig.json` 引用，报成孤儿是误判。

### 5. 测试

```bash
python3 tools/test_langcore_parser.py     # LangCore 解析器单元测试
python3 tools/test_langcore_mutations.py  # LangCore 变异测试
```

**测试必须单独成文件** —— 两个格式的故障模式不同，混在一起会让失败原因难定位。

---

## 相关

- [Live2D 子系统说明](docs/LIVE2D-ASSETS.md)
- [提示词库说明](docs/PROMPT-LIBRARY.md)
- [资产目录约定](docs/ASSET-CONVENTION.md)
- [许可政策](docs/LICENSING.md)
- [架构设计](docs/ARCHITECTURE.md)
