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

## 当前资产

| slug | 类型 | 许可 | 商用 | 体积 |
|---|---|---|:---:|---:|
| [`deepseek-chan`](assets/deepseek-chan/) | VRM 1.0 角色模型 | CC BY-NC-SA 4.0 | ❌ | 33.6 MB |

完整清单见 [`catalog/index.json`](catalog/index.json)（**生成物**，勿手改）。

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
│   └── LICENSING.md               # 许可分级与合规流程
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
│   └── build_catalog.py           # 索引构建器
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
