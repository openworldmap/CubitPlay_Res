# 本轮实测下载清单（2026-12-19）

> 与 `DOWNLOAD-LINKS.md` 互补：那份是 `ai-girls-3d` 上游 catalog 的自动交叉校验结果，
> 这份是**本轮实际下载并做过字节级解析**的资产记录（SHA-256 由本地文件算出）。

## ⚠️ GitHub 下载通道（本机实测）

| 通道 | 速度 | 可用 |
|---|---:|---|
| `gh-proxy.com` + Release 整文件 | **~9.7 MB/s** | ✅ 最快 |
| `gh-proxy.com` + codeload tarball | ~123 KB/s | ✅ 取单文件最稳 |
| `gh-proxy.com` + raw 整文件 | ~83–130 KB/s | ✅ 可用 |
| `gh-proxy.com` + Range 分片 | ~70 KB/s | ❌ Range 被限速 |
| GitHub Release 直连 | ~10 KB/s | ❌ 本 IP 被限速 |
| GitHub API asset 端点 | ~22 KB/s | ❌ 60 次/小时配额 |
| `ghproxy.net` | 拦截 HTML | ❌ |

推荐：单文件 → `gh-proxy.com` + codeload tarball 提取；Release 大文件 → `gh-proxy.com` 整文件（**不要用 Range**）。

---

## 已入库本体（仓内 `assets/<slug>/files/`）

### 1. pixiv VRM 1.0 Constraint/Twist Sample ⭐ 唯一许可完全干净

| 项 | 值 |
|---|---|
| 文件 | `vrm1-constraint-twist-sample.vrm` |
| 体积 | 10,776,032 B |
| sha256 | `12c2b97e95e700783a6a550dc0eee2d7880aeedccef9ae67bc4c5a2f0f2631a2` |
| 来源 | https://github.com/BaltoonInc/gpt-live-3d · `src/renderer/public/models/sample.vrm` |
| 下载 | `https://gh-proxy.com/https://raw.githubusercontent.com/BaltoonInc/gpt-live-3d/HEAD/src/renderer/public/models/sample.vrm` |
| 许可 | VRM 1.0 / avatarPermission=everyone / **commercialUsage=corporation** / modification=allowModificationRedistribution / **allowRedistribution=true** |
| 实测 | VRM 1.0 · 24,951 verts · 36,470 tris · 54 humanoid 骨骼 · 18 表情 · 22 组 springBone / 79 关节 / 13 碰撞器 · 18 贴图 · 13 材质 |

**这是本仓唯一许可完全干净（可商用 + 可改 + 可再分发）的人形 VRM。**

### 2. Cyber Cat（Codex 3D 桌宠）

| 项 | 值 |
|---|---|
| 文件 | `cyber-cat.glb` |
| 体积 | 694,524 B |
| sha256 | `7903a33b97dad1360de03e0da0a62b535dbb48f73450eb5dd5471442cb31ee6b` |
| 来源 | https://github.com/Igloo302/codex-pet-3d · `assets/cyber-cat/model.glb` |
| 许可 | MIT |
| 实测 | GLB 长度校验 694,524 == 694,524 · 5,547 verts · 9,146 tris · skin 5 关节（Root/Head/LeftArm/RightArm/Tail）· **9 个动画 clip**：Idle, Wave, Jump, Run_Right, Run_Left, Work, Waiting, Review, Failed · 5 材质 / 2 贴图 |

### 3. Naiwa（KuroCat 3D）

| 项 | 值 |
|---|---|
| 文件 | `naiwa.glb` |
| 体积 | 509,852 B |
| sha256 | `9e7c9c3b132a3a7ce5da95abf8460b9837d9ead1f2147aa0a0bec5929d6e9d5b` |
| 来源 | https://github.com/qianyiai/KuroCat · `src/assets/naiwa/naiwa.glb` |
| 许可 | MIT |
| 实测 | GLB 长度校验通过 · 14,387 verts · 18,482 tris · **31 根 VRM 标准 humanoid 骨骼** · 3 贴图 / 2 材质 · 无内嵌动画 |

---

## metadata-only（授权不明 / 禁止再分发，**不入库本体**）

### 4. WEBWAIFU 默认形象（物理质量最强）

| 项 | 值 |
|---|---|
| 体积 | 17,543,716 B |
| sha256 | `6bc8c212f01ff2cd1be8f8f02271d5ba8e58ca7a7d3a6994cce56db0e0664927` |
| 来源 | https://github.com/LEOSOLAR8/webwaifu-ai-assistant · `1768080537824958249.vrm` |
| 下载 | `https://gh-proxy.com/https://raw.githubusercontent.com/LEOSOLAR8/webwaifu-ai-assistant/HEAD/1768080537824958249.vrm` |
| ⚠️ 许可 | 上游无 LICENSE，VRM 内嵌许可字段全空，作者信息缺失 → 仅收录元数据 |
| 实测 | VRM 0.0 · 217,959 verts · 64,921 tris · **33 贴图 / 19 材质** · **53 组 springBone / 53 关节 / 28 碰撞器** · 14 表情 · UniGLTF 2.44.0 |

### 5. Iris（ChatGPT 测试用 VRM）

| 项 | 值 |
|---|---|
| 体积 | 15,191,096 B |
| sha256 | `322f71a6da79d589cbd6d87c667597b0d80f486bd3d0a750a3f54195bcfe479f` |
| 来源 | https://github.com/GlockTian/test-vrm-with-chatgpt-prompt · `public/Iris.vrm` |
| ⚠️ 许可 | 同上，授权不明 → 仅收录元数据 |
| 实测 | VRM 0.0 · 86,100 verts · 37,448 tris · 26 贴图 / 14 材质 · 36 组 springBone / 36 关节 / 28 碰撞器 · 14 表情 |

### 6. Claude_Toon（Claudesona）—— 已量化确认是水货

| 项 | 值 |
|---|---|
| 体积 | 848,636 B |
| sha256 | `883eb1d6c63c7409e1cbebb335509af346e92d046c4c9916ebc7695da4c64073` |
| 来源 | https://github.com/SkyeShark/claudes-body · `models/Claude_Toon.vrm`（与 `assets/claude.vrm` 同内容） |
| ⚠️ 许可 | VRM 内嵌 meta：avatarPermission=**onlyAuthor** / modification=**prohibited** / allowRedistribution=**false** |
| 实测 | VRM 1.0 · 9,889 verts · 17,598 tris · **0 贴图** · 22 骨骼 · 19 表情 · **1 组 springBone / 10 关节 / 0 碰撞器** · 缺 leftEye/rightEye |

**水货量化依据**：0 贴图（纯色材质）、0 碰撞器（物理全失效）、仅 1 组 springBone、缺眼球骨、面数仅为 DeepSeek 大肥鱼的 19%。

### 7–8. ai-girls-3d 的 Claude / Grok GLB（静态网格）

见 `DOWNLOAD-LINKS.md`（含完整 29 条 + SHA256SUMS 交叉校验）。
⚠️ 全部 `rigged=false`、0 动画 —— **不可驱动**。

---

## 附带发现：大肥鱼的真正上游是 MIT

`qianyiai/KuroCat` 仓内 `src/assets/dafeiyu/LICENSE-MIT.txt` 原文：

> BigFish (大肥鱼 / 鲸鱼娘) sprite frames in this directory are derived exclusively from
> the **MIT-licensed** runtime pet assets of `PC2005-cloud/dsh-pet`
> (repackaged in `QCYTSN/dsh-dafeiyu` under `assets/pet/`).
> No restricted `legacy/` frames are used.

即：本仓原先登记的 CC BY-NC-SA **不准确**，真正的上游是 MIT。

---

## 第二轮新增（本轮实测，2026-12-19 晚）

### `yw0nam/YUI` —— 76 个 VRMA 动画 + 2 个 VRM

通道：`gh-proxy.com` 镜像 `raw.githubusercontent.com`（12 并发）

| 文件 | 字节 | SHA-256 | 许可档 |
|---|---:|---|---|
| `resources/vrms/AvatarSample_A.vrm` | 26,781,812 | `2a0ccd84880b03d7b65503d8b6287f7a97f3bb4fab70a5fd0a47b433c97827f5` | pixiv 示例条款 |
| `docs/landing/assets/yui-landing.vrm` | 5,160,942 | `384de74b60e4e23a42bcc0dde6806c540852cff111d1de6b461aa7a80388e497` | 同上（压缩版） |
| `public/motions/*.vrma` × 8（Mixamo） | 713,788 | 逐文件见 `assets/yui-vrma-mixamo-locomotion-pack/manifest.json` | Mixamo royalty-free |
| `public/motions/*.vrma` × 17（EmoteSet） | 3,289,484 | 逐文件见 `assets/yui-vrma-neco-emote-pack/manifest.json` | EmoteSet 免费版 · 需署名 |
| `public/motions/*.vrma` × 51（Mate Engine） | 10,272,356 | **未入库**（非商业 + 需署名 Shiny） | metadata-only |

### `LuisCarlosOrobio/andropia`

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| `avatars/robot/RobotExpressive.glb` | 463,988 | `047f5e5fb3bb6d378bd1df16ca6137f2a596c99b3a1b5690b4020c05aaf6f319` |

CC0 1.0。43 关节 skin / 14 动画 clip / 3 材质 / 0 贴图 / 3,237 面。

### ⚠️ VRMA 解析注意

VRMA 导出器常不写 `accessor.min/max` —— 只看这两个字段会把动画时长读成 `0.0s`。
必须解 BIN chunk 的时间戳数组。已实现在 `tools/validate_vrm.py::_read_scalar_times`。
实测时长区间 1.2–27.3 秒，76/76 通过字节级校验。

---

## 第三轮新增（2026-12-19 深夜）：YUI 剩余资产 + Git blob 级校验

### 77 个文件全部通过 **Git blob SHA-1** 比对

比 SHA-256 更强：Git blob hash = `sha1("blob " + len + "\0" + content)`，可直接与上游
`/git/trees/HEAD?recursive=1` 返回的 `sha` 字段逐一比对 —— 字节与上游 Git 对象**完全一致**。

| 资产 | 文件数 | 总大小 | git blob 校验 |
|---|---:|---:|---|
| Mate Engine 动作片段 | 51 | 10,272,356 B | 51/51 ✅ |
| Mixamo 移动动作（已入库） | 8 | — | 8/8 ✅ |
| EmoteSet 表情动作（已入库） | 17 | — | 17/17 ✅ |
| `AvatarSample_A.vrm`（已入库） | 1 | 26,781,812 B | ✅ `2ab43eef01826a3f93ab92e4174473efd473ae98` |
| `yui-landing.vrm` | 1 | 9,684,112 B | ✅ `31c9d9e54e6a59093261ac9bb1363fa992cd744f` |

**合计 78/78 字节级一致。**

### ⚠️ 并发下载截断（重要教训）

同一路径 `docs/landing/assets/yui-landing.vrm`：

| 下载方式 | 结果 |
|---|---|
| 并发批量下载 | 5,160,942 B ❌ **截断**（GLB 容器长度头不符） |
| 单文件串行重下 | 9,684,112 B ✅ 与 tree API 一致 |

**教训**：批量并发下载必须逐个做「GLB 容器长度头 == 实际文件大小」校验，并最好再用 git blob SHA-1 复核。截断文件在只做 sha256 记录（无参照值）时**无法被发现** —— 哈希只是记录，不是证明。

### 镜像通道实测

```
gh-proxy.com/https://raw.githubusercontent.com/yw0nam/YUI/HEAD/public/motions/<file>.vrma
```
51 个并发下载全部成功，无一失败。
