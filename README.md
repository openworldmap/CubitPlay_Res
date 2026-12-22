# CubitPlay_Res

> **CubitPlay 平台资源仓** —— 资产、契约与校验工具的单一事实源。
> 一次 clone 就能同时拿到「素材本体 + 它该被怎么用 + 校验它没坏的脚本」。

[![CI](https://github.com/openworldmap/CubitPlay_Res/actions/workflows/validate.yml/badge.svg)](https://github.com/openworldmap/CubitPlay_Res/actions/workflows/validate.yml)

---

## 这是什么

一个**资源契约仓**，不是代码仓。它承载三类东西：

| 类别 | 位置 | 说明 |
|---|---|---|
| **资产** | `assets/` | 3D 模型、贴图、音频等二进制素材，走 Git LFS |
| **契约** | `catalog/` | 机器可读的资产清单 + JSON Schema |
| **工具** | `tools/` | 校验器与索引构建器，零第三方依赖 |

**为什么资源与契约同仓**：分离到两个仓会引入版本对齐问题 —— 素材更新了但
schema 没更新，是这类仓库最常见的腐化方式。同仓 + CI 强制同步，从结构上消除。

---

## 快速开始

```bash
git clone git@openworldmap-github:openworldmap/CubitPlay_Res.git
cd CubitPlay_Res

# 校验本仓（结构 / schema / 引用 / 校验和 / LFS / 许可 / 卫生）
python3 tools/validate.py

# 生成消费端索引
python3 tools/build_catalog.py
```

**只依赖 Python 3.8+ 标准库**，无需 pip install。

> ⚠️ clone 时若 LFS 文件未自动还原，执行 `git lfs pull`。
> 校验器会检测「仍是 LFS 指针未还原」并报错。

---

## 提示词库（Prompt Library）

除 3D 资产外，本仓还维护一个**提示词库** —— 面向高品质手绘 / 游戏画面的公开提示词集。

每条条目保留三层且严格分离：**来源原文**（逐字）/ **来源元数据**（作者·URL·可见性·取得方式）/
**本地参数化增强**（带 rationale）。校验器会拒绝「增强版等于原文」和「改写丢主干句」。

```bash
# 列出全部条目
python3 tools/prompt_lib.py list

# 检索：等距幻想 / 复古 RPG / 手绘插画
python3 tools/prompt_lib.py search --tag astra --granularity full-scene
python3 tools/prompt_lib.py search --query 手绘

# 渲染参数化版本（换画风 / 换渲染器 / 换引擎）
python3 tools/prompt_lib.py render astra-isometric-fantasy-game-scene \
    --set artStyle=hand-painted --set renderer="WebGPU + Three.js"

# 只取来源原文（逐字保留）
python3 tools/prompt_lib.py render fable-52-handpainted-art-history-speedrun --original

# 校验
python3 tools/prompt_lib.py verify

# 打包交付（归档内实跑验证，输出 SHA-256）
python3 tools/bundle_prompts.py --out /path/to/cubitplay_prompts.tar.gz
```

详见 [docs/PROMPT-LIBRARY.md](docs/PROMPT-LIBRARY.md)。

---

## GTA 类公开提示词候选台账（Candidates）

面向 **GTA-like 开放世界 / 驾驶 / 犯罪玩法** 的公开提示词与工程指令集**候选台账**。

它与上面的正式提示词库是**两个不同层次**：正式库是手工策展、逐条测试的可用条目；
候选台账是全量收罗、按主题分级、供人工筛选的原材料池。

| | 数量 | 定位 |
|---|---:|---|
| 候选台账 | 1,648 | 全量收罗，分级待筛 |
| 其中 T1 | 41 | 强主题 + 形态可投喂 + 通过可玩性门槛 |
| 正式提示词库 | 47 | 逐条策展并测试 |

```bash
# 列出 T1 条目
python3 tools/build_gta_prompt_ledger.py --list --tier T1

# 取全文（按 id 或 sha256）
python3 tools/build_gta_prompt_ledger.py --show vecta-prompt-mini-open-world

# 来源链接抽样自检
python3 tools/check_gta_prompt_links.py --sample 8 --write-back
```

去重键是正文 SHA-256；`promptShape`（内容形态）与 `tier`（主题相关度）严格解耦。
详见 [`docs/GTA-PROMPT-CANDIDATES.md`](docs/GTA-PROMPT-CANDIDATES.md)。

---

## Live2D 模型（2D）

Live2D 是**多文件模型包**，不是单文件 —— 它的治理与 3D/VRM **共用契约但不共用实现**。

Live2D 有**两种互不兼容的容器格式**，本仓分别用独立解析器处理：

| 格式 | 主文件 | 资源 | 解析器 |
|---|---|---|---|
| **Cubism** | `*.model3.json` / `*.model.json` | 纹理 PNG + 动作 + 表情 | `tools/live2d_parser.py` |
| **LangCore** | `rig.json`（schema 2） | 部件 PNG（真透明图层） | `tools/langcore_parser.py` |

```bash
# 扫描一个模型包：结构 / 引用闭合 / 孤儿 / 资源统计
python3 tools/scan_live2d.py --dir /path/to/model

# 解析单个包（打印引用图与统计）
python3 tools/live2d_parser.py /path/to/model

# LangCore 角色包
python3 tools/langcore_parser.py --dir /path/to/pack

# 校验（退出码非 0 表示有问题）
python3 -c "
import sys; sys.path.insert(0,'tools')
from live2d_parser import validate_live2d_package
r = validate_live2d_package('/path/to/model')
print(r['ok'], r['errors'], r['warnings'])
"
```

**核心能力**

| 能力 | 说明 |
|---|---|
| 多清单形态 | 同时读 `model3.json` / VTube Studio `manifest.json` / `*.vtube.json` |
| 引用闭合 | 校验主文件引用的每个资源都存在，并登记为孤儿 vs「未登记资源」 |
| 魔数校验 | moc 二进制 `MOC3`（Cubism 3）/ `MOC\0`（Cubism 2） |
| 子目录保留 | `files/` 完整保留包内结构（主文件用相对路径引用同包资源） |
| 许可分级 | 上游禁止再分发 → 强制 metadata-only，文件不落地 |

详见 [docs/LIVE2D-ASSETS.md](docs/LIVE2D-ASSETS.md)。

---

## 当前资产

| slug | 类型 | 许可 | 商用 | 体积 | 入库级别 |
|---|---|---|:---:|---:|---|
| [`deepseek-chan`](assets/deepseek-chan/) | VRM 1.0 角色模型 | CC BY-NC-SA 4.0 | ❌ | 33.6 MB | `full`（文件入库） |
| [`pixiv-vrm1-constraint-twist-sample`](assets/pixiv-vrm1-constraint-twist-sample/) | VRM 1.0 通用人形基底 | VRM 1.0 · **允许商用 + 可改 + 可再分发** | ✅ | 10.8 MB | `full`（文件入库） |
| [`codex-pet-3d-cyber-cat`](assets/codex-pet-3d-cyber-cat/) | GLB · Codex 3D 桌宠（9 动画） | MIT | ✅ | 0.7 MB | `full`（文件入库） |
| [`kurocat-naiwa-3d`](assets/kurocat-naiwa-3d/) | GLB · KuroCat 3D（31 标准骨骼） | MIT | ✅ | 0.5 MB | `full`（文件入库） |
| [`claude-toon-claudesona`](assets/claude-toon-claudesona/) | VRM 1.0 角色模型（Claudesona 二创） | 上游内嵌许可：禁止再分发 | ❌ | 0.8 MB | `metadata-only` |
| [`webwaifu-vtuber-vrm`](assets/webwaifu-vtuber-vrm/) | VRM 0.0 · AI VTuber 默认形象 | ⚠️ 授权不明 | ❌ | 17.5 MB | `metadata-only` |
| [`iris-vrm-chatgpt-test`](assets/iris-vrm-chatgpt-test/) | VRM 0.0 · ChatGPT 测试资产 | ⚠️ 授权不明 | ❌ | 15.2 MB | `metadata-only` |
| [`grok-gothic-princess-classic`](assets/grok-gothic-princess-classic/) | GLB 静态网格（Grok 二创） | 署名 · 非商业 | ❌ | 144.1 MB | `metadata-only` |
| [`claude-orange-reader-classic`](assets/claude-orange-reader-classic/) | GLB 静态网格（Claude 二创） | 署名 · 非商业 | ❌ | 148.3 MB | `metadata-only` |
| [`pixiv-avatarsample-a`](assets/pixiv-avatarsample-a/) | VRM 0.0 通用人形基底 | pixiv 示例条款 · **可商用 + 免署名 + 可改可再分发** | ✅ | 26.8 MB | `full`（文件入库） |
| [`quaternius-robot-expressive`](assets/quaternius-robot-expressive/) | GLB · 机器人（43 关节 + 14 动画） | **CC0 1.0** | ✅ | 0.5 MB | `full`（文件入库） |
| [`yui-vrma-mixamo-locomotion-pack`](assets/yui-vrma-mixamo-locomotion-pack/) | **VRMA 动画 × 8**（移动/跳跃/攀爬） | Mixamo royalty-free | ✅ | 0.7 MB | `full`（文件入库） |
| [`yui-vrma-neco-emote-pack`](assets/yui-vrma-neco-emote-pack/) | **VRMA 动画 × 17**（表情） | EmoteSet 免费版 · 需署名 | ❌ | 3.2 MB | `full`（文件入库） |
| [`yui-vrma-mate-engine-emote-pack`](assets/yui-vrma-mate-engine-emote-pack/) | **VRMA 动画 × 51**（表情/坐姿） | Mate Engine · 非商业+需署名 | ❌ | 10.3 MB | `metadata-only`（再分发范围未明确） |
| [`pixiv-avatarsample-a-landing`](assets/pixiv-avatarsample-a-landing/) | VRM 0.0 人形基底（网页压缩版） | pixiv 示例条款 · 可商用+免署名+可改可再分发 | ✅ | 9.7 MB | `full`（文件入库） |
| [`dsh-whale-girl-live2d`](assets/dsh-whale-girl-live2d/) | **Live2D Cubism 3** 鲸鱼娘（8 动作 + 44 表情） | CC BY-NC-SA 4.0 | ❌ | 4.2 MB | `full`（文件入库） |
| [`deepseek-chan-live2d`](assets/deepseek-chan-live2d/) | **Live2D Cubism 3** 大肥鱼（5 纹理 4096） | 上游条款 · **禁止再分发** | ❌ | — | `metadata-only` |
| [`deepseek-chan-langcore`](assets/deepseek-chan-langcore/) | **Live2D LangCore** 拆层包（39 部件 PNG） | CC BY-NC-SA 4.0 | ❌ | 1.9 MB | `full`（文件入库） |

> 📄 **想了解 Live2D（Cubism 2D）资产怎么管？** 见
> [`docs/LIVE2D-ASSETS.md`](docs/LIVE2D-ASSETS.md)
> —— 为什么 Live2D 需要独立子系统、两种容器格式的差异、三种清单形态的坑、
> 引用闭合与孤儿判定、逐角色许可分级。
> 候选台账见 [`live2d_candidates.json`](live2d_candidates.json)
> （含 AI 品牌覆盖矩阵、被否决候选与 12 条通道可达性实测）。


完整清单见 [`catalog/index.json`](catalog/index.json)（**生成物**，勿手改）。

> 📄 **想了解「AI 助手 3D 资产」生态全貌？** 见
> [`docs/AI-3D-ASSET-ECOSYSTEM.md`](docs/AI-3D-ASSET-ECOSYSTEM.md)
> —— 覆盖 Codex 3D 桌宠技术栈、VRM 生态、许可红线与实测下载通道。
>
> 📥 **想直接下载模型文件？** 见
> - [`docs/DOWNLOAD-LINKS.md`](docs/DOWNLOAD-LINKS.md) —— 上游 catalog 自动交叉校验的直链清单
> - [`docs/VERIFIED-DOWNLOADS.md`](docs/VERIFIED-DOWNLOADS.md) —— **本轮实际下载并做过字节级解析**的资产与 SHA-256
>
> `DOWNLOAD-LINKS.md` 由 `tools/gen_download_links.py` 从上游 `catalog.json` + `SHA256SUMS` 自动生成，
> 上游数据自相矛盾时它会拒绝生成而不是输出占位值。
>
> GitHub Release 在部分网络下会被限速到 ~10 KB/s。用 `tools/resume_fetch.py`
> 拉大文件（自动探测直连/镜像并选实测最快的通道，下载后校验 sha256）：
>
> ```bash
> python3 tools/resume_fetch.py \
>   "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/grok-classic.glb" \
>   grok-classic.glb --sha256 08c3bfd6...
> ```

### 入库级别（`assetLevel`）

本仓收录资产时区分两个级别，消费端务必按 `assetLevel` 判断文件是否存在：

| 级别 | 含义 | 消费端行为 |
|---|---|---|
| `full` | 文件本体已入库，许可允许再分发 | 直接从本仓取文件 |
| `metadata-only` | **文件本体不入库**（上游许可禁止再分发或未核实） | 只能读元数据与上游链接，需自行到上游获取并自行确认许可 |

`metadata-only` 资产的 `files[].distributed` 为 `false`，`integrity.notVendored` 为 `true`，
`source.downloadUrl` 给出上游下载地址，`integrity.verificationLevel` 标注证据强度
（`local-byte-verified` = 本机字节级验证；`upstream-declared` = 取自上游权威清单）。

**为什么这么设计**：把上游明确禁止再分发的模型直接打进本仓并对外分发，是合规事故而不是技术问题。
收录元数据既保留了发现与追溯能力，又不越界。

---

## 目录导航

```
CubitPlay_Res/
├── README.md                      # 本文件
├── CONTRIBUTING.md                # 如何加一个资产
├── LICENSE                        # 仓库自身许可（MIT，仅覆盖代码/文档）
├── .gitattributes                 # LFS 追踪规则
├── docs/
│   ├── ARCHITECTURE.md            # 架构设计：为什么这么设计
│   ├── ASSET_CONVENTION.md        # 资产目录约定 + manifest 字段语义
│   ├── LICENSING.md               # 许可分级与合规流程
│   ├── AI-3D-ASSET-ECOSYSTEM.md   # AI 助手 3D/VRM 资产生态调研（含实测数据）
│   ├── LIVE2D-ASSETS.md           # Live2D（Cubism 2D）子系统：独立解析器 / 三种清单形态 / 引用闭合
│   ├── PROMPT-LIBRARY.md          # 提示词库：手绘 / 游戏画面提示词集（用法 + 数据模型）
│   ├── GTA-PROMPT-CANDIDATES.md   # GTA 类公开提示词候选台账（分级 / 去重 / 工具链）
│   ├── GTA-PROMPT-LEDGER.md       # 候选台账可读索引（自动生成）
│   ├── DOWNLOAD-LINKS.md          # 上游直链清单（自动生成）
│   └── VERIFIED-DOWNLOADS.md      # 本轮实测下载记录与 SHA-256
├── prompts/
│   └── <slug>/
│       └── prompt.json            # 提示词条目（原文 / 增强版 / 参数化模板）
├── assets/
│   └── <slug>/
│       ├── manifest.json          # 资产契约（必填）
│       ├── LICENSE                # 上游许可全文（必填）
│       ├── NOTICE.md              # 署名声明（必填）
│       ├── README.md              # 人类可读说明（必填）
│       ├── preview/               # 预览图
│       └── files/                 # 二进制资产本体
├── catalog/
│   ├── index.json                 # 全量索引（生成物）
│   └── schemas/                   # JSON Schema
├── tools/
│   ├── validate.py                # 校验器
│   ├── build_catalog.py           # 索引构建器
│   ├── ingest_asset.py            # 入库器（3D/VRM：候选清单 -> 合规资产目录）
│   ├── ingest_live2d.py           # 入库器（Live2D 模型包：多文件包 -> 合规资产目录）
│   ├── live2d_parser.py           # Live2D 解析器（Cubism 2/3 + 三种清单形态 + 引用闭合）
│   ├── langcore_parser.py         # LangCore 解析器（rig.json + 部件 PNG，与 Cubism 不共用实现）
│   ├── scan_live2d.py             # Live2D 模型包扫描器（本地目录 / 仓库树普查）
│   ├── test_live2d_parser.py      # Live2D 解析器单元测试（28 项）
│   ├── test_live2d_mutations.py   # Live2D 入库器变异测试（39 项，断言真的会失败）
│   ├── test_langcore_parser.py    # LangCore 解析器单元测试（13 项）
│   ├── test_langcore_mutations.py # LangCore 变异测试（25 项，断言真的会失败）
│   ├── validate_vrm.py            # VRM/GLB 解析与验证器（含质量分级）
│   ├── refresh_technical.py       # 用解析器刷新 manifest 的 technical（防漂移）
│   ├── backfill_metadata_technical.py  # 为 metadata-only 资产补实测技术数据
│   ├── test_validate_vrm.py       # VRM 解析器自检（6 种真实导出变体）
│   ├── test_ingest.py             # 入库器变异测试（再分发红线）
│   ├── test_mutations.py          # 校验器变异测试
│   ├── resume_fetch.py            # 大文件下载器（镜像测速 + 续传 + 哈希校验）
│   ├── parallel_fetch.py          # Range 并发分片（受 API 配额限制，备用）
│   ├── fetch_from_tarball.py      # codeload tarball 单文件提取（raw 慢时的通路）
│   ├── vrm_census.py              # GitHub VRM 普查
│   ├── deep_repo_scan.py          # codeload 深扫描
│   ├── scan_repo_assets.py        # 单仓 3D 资产树扫描
│   ├── booth_search.py            # Booth 多语种检索
│   ├── gh_mirror_fetch.py         # raw 镜像探测
│   ├── prompt_lib.py              # 提示词库：加载 / 检索 / 渲染 / 校验
│   ├── bundle_prompts.py          # 提示词库交付归档器（归档内实跑验证 + SHA-256）
│   ├── test_prompts.py            # 提示词库测试（含 14 项变异测试）
│   ├── web_search.py              # 多通道网页搜索（Bing/掘金/360/头条/B站）
│   ├── web_fetch.py               # 网页正文 / 链接 / 图片结构化抓取
│   ├── crawl_astra3d.py           # 批量抓 GPT-6 Astra 提示词库
│   ├── crawl_juejin.py            # 掘金正文 API 抓取
│   └── x_fetch.py                 # 读取 X 推文（经 fxtwitter 镜像）
├── candidates.json                # 3D/VRM 候选清单（入库器的输入）
├── live2d_candidates.json         # Live2D 候选台账（含被否决候选 + 通道可达性）
└── .github/workflows/validate.yml # CI
```

---

## 消费端怎么用

### 1. 拉索引，不拉资产

大部分消费端只需要知道「有什么资产、什么许可、多大」—— 读 `catalog/index.json` 即可，
不必下载几十 MB 的模型本体。

# 本仓为 public，匿名即可访问
curl -sL https://raw.githubusercontent.com/openworldmap/CubitPlay_Res/main/catalog/index.json

# 或 clone
git clone https://github.com/openworldmap/CubitPlay_Res.git
```

> **本仓为 public**（2026-11-28 起）。资产本体受各资产自身许可约束（见
> `assets/*/manifest.json` 的 `license` 字段），但**仓库读取无需认证**。

### 2. 商用 gate（重要）

**必须按 `license.commercialUse` 字段过滤**，不要靠人工判断：

```js
const catalog = await fetch('/catalog/index.json').then(r => r.json());

// 商用构建：只取明确允许商用的
const commercial = catalog.assets.filter(
  a => a.license.commercialUse === true
);

// 消费端判断
for (const asset of catalog.assets) {
  if (!asset.license.commercialUse) {
    console.warn(`跳过 ${asset.slug}：${asset.license.spdxId} 禁止商用`);
    continue;
  }
  renderAttribution(asset.attributionText);   // 必须展示
}
```

### 3. 按需取单个资产

```bash
# 只下载一个资产目录（--filter + --sparse 让 clone 不拖全部 LFS 对象）
git clone --filter=blob:none --sparse \
  git@openworldmap-github:openworldmap/CubitPlay_Res.git
cd CubitPlay_Res
git sparse-checkout set assets/deepseek-chan
git lfs pull          # 还原该目录下的 LFS 对象
```

**注意**：`git lfs pull` 需网络带宽 ≈ 资产体积（当前单个资产 33.6 MB）。

> ⚠️ **带宽提示**：实测从 GitHub 拉 LFS 对象（62 MB）在本机出口只有 ~6–30 KB/s，
> 需要数十分钟。若 clone 卡住或超时，改用：
>
> ```bash
> GIT_LFS_SKIP_SMUDGE=1 git clone <url>      # 先只取 git 树，秒级完成
> cd <repo> && git lfs fetch --all origin    # 再拉 LFS 对象
> git lfs checkout                          # 还原到工作区
> ```
>
> **不要**把「文件仍是 133 字节的 LFS 指针」误判为资产损坏 —— 那是没下载完。
> 本仓校验器 E 组会明确报出 `仍是 LFS 指针（未 checkout 还原）`。

### ⚠️ LFS 拉取方式

**消费端（public，匿名）** —— 用标准 HTTPS 端点即可，无需任何凭据：

```bash
git clone https://github.com/openworldmap/CubitPlay_Res.git
cd CubitPlay_Res && git lfs pull
```

匿名 LFS batch 端点 `https://lfs.github.com/openworldmap/CubitPlay_Res/objects/batch`
已验证可用（无需 token，返回 HTTP 200 + 三个对象的下载链接）。
若 clone 时 LFS 拉取失败，走「先 git 树后拉对象」两步法：

```bash
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/openworldmap/CubitPlay_Res.git
cd CubitPlay_Res && git lfs fetch --all origin && git lfs checkout
```

**贡献端（多账户机器 / SSH 推送）** —— git-lfs 3.x 有两处不兼容会让推送
**静默失败**（报 `Uploading 100% done` 但对象其实没上传）：

1. git-lfs 拼出的 repo 参数带前导 `/` 和 `.git` 后缀，GitHub 认不出 → `Repository not found`
2. `ssh://git@github.com` 在多账户机器上会挑错 SSH key → `Repository not found`

本仓提供适配器 [`tools/ssh/git-ssh-lfs-fix`](tools/ssh/README.md) 一次解决两者：

```bash
GIT_SSH_COMMAND=./tools/ssh/git-ssh-lfs-fix \
  git clone ssh://git@github.com/openworldmap/CubitPlay_Res.git
```

详见 [`tools/ssh/README.md`](tools/ssh/README.md)。

---

## 校验器做了什么

`python3 tools/validate.py` 跑 7 组检查：

| 组 | 检查 |
|---|---|
| **A** 结构 | 每个资产目录的必备文件与目录齐备；slug 全局唯一 |
| **B** Schema | manifest 通过 JSON Schema 校验（内置轻量校验器，零依赖） |
| **C** 引用完整性 | manifest 引用的每个路径真实存在，且未越出资产目录 |
| **D** 校验和 | 重新计算每个文件的 size 与 checksum 并比对 |
| **E** LFS | 大文件（≥8MB）必须走 LFS；检出后不得仍是 LFS 指针 |
| **F** 许可 | NC 许可必须 `commercialUse:false`；要求署名时 credits 不得为空 |
| **G** 目录卫生 | 无临时/隐藏文件、无超大普通文件、无密钥形态字符串 |

**这些断言经过变异测试验证** —— 18 类注入故障（删字段、改 checksum、目录穿越、
NC 标成可商用、混入密钥等）全部能被检出，修复后全部恢复全绿。

---

## CI

`.github/workflows/validate.yml` 在 push / PR 时自动跑三个 job：

| Job | 作用 |
|---|---|
| `validate` | `tools/validate.py --strict`（警告也视为失败）+ `tools/build_catalog.py --check`（索引必须与 `assets/` 同步）+ LFS 还原检查 + 工作区干净检查 |
| `mutation-test` | `tools/test_mutations.py` —— 防止校验器退化成恒真断言 |
| `prompt-library` | `tools/prompt_lib.py verify`（Schema / 原文完整性 / 可渲染性）+ `tools/test_prompts.py`（含变异测试）+ 全条目渲染冒烟 |
| `json-lint` | 所有 `.json` 可解析 |

**`validate` 是本仓防腐化的核心** —— 它保证「manifest 说的」和「仓库里有的」永远一致。
**`mutation-test` 保证校验器本身不退化** —— 一个永远返回 true 的断言等于没有断言。

---

## 贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。核心是三步：

1. 在 `assets/<slug>/` 放齐 5 个必备文件
2. 填 `manifest.json`（schema 会告诉你缺什么）
3. `python3 tools/validate.py` 通过后提 PR

---

## 相关

- **OWMap 地球故事平台** —— 姊妹项目（3D 地球仪 × AI 地理故事 × TTS），
  VRM 角色可直接用作地球向导/故事叙述者形象
- **CubitPlay 接入路径**（AgentSync `007_gamedev_agent_skills/03-playbooks/`）——
  本仓与 CubitPlay Agent 能力底座的衔接设计

---

## 许可

| 范围 | 许可 |
|---|---|
| 代码、工具、文档（`tools/`、`docs/`、`catalog/schemas/`） | MIT |
| **资产**（`assets/`） | **各自独立**，见各资产目录的 `LICENSE` 与 `NOTICE.md` |

⚠️ 根目录 MIT **不适用于** `assets/` 下的第三方资产。详见
[docs/LICENSING.md](docs/LICENSING.md)。
