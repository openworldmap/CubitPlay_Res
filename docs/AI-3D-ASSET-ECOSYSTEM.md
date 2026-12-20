# AI 编程助手 3D / VRM 资产生态调研

> 调研日期：2026-12-19　方法：GitHub tree API 扫描 + codeload tarball 提取 + 字节级 GLB/VRM 解析
> 全部数据来自实际下载并解析的文件，不是 README 描述。

## TL;DR

**社区确实在做 3D 的 AI 助手桌宠，而且已经形成生态**——但绝大多数形态是 **GLB + 自研运行时**，不是 VRM。

| 结论 | 证据 |
|---|---|
| Codex 有**专门的开源 3D 桌宠技术栈**（MIT） | `Igloo302/codex-pet-3d` |
| Codex 有**实时 3D 桌宠**（Windows D3D11） | `Sun-Lebs-For-DeepOM/Codex-3D-Pet` |
| Codex 生态有**完整图鉴**（★1.3k，792 个宠物） | `legeling/awesome-codex-pet` |
| 通用 AI 桌宠用 **VRM**（真人级 3D） | `LEOSOLAR8/webwaifu-ai-assistant` |
| **大肥鱼真正上游是 MIT**（不是 CC BY-NC-SA） | `PC2005-cloud/dsh-pet` |
| 唯一许可干净、可自由再分发的 production VRM | pixiv `VRM1_Constraint_Twist_Sample` |
| ⭐ **AI agent 桌宠项目自带 76 个 VRMA 动作** | `yw0nam/YUI`（PolyForm Noncommercial） |
| ⭐ **本仓新增动画资产维度**（此前只能表达"模型"） | VRMA 解析 + 多文件入库 + `animation-clip` 质量档 |
| ⭐ **CC0 公有领域资产**（+14 动画 clip） | `RobotExpressive.glb`（Quaternius） |
| ⭐ **许可最宽松的人形基底**（可商用+免署名+可改可再分发） | pixiv `AvatarSample_A` |
| 社区的资产许可方法论值得直接抄 | andropia：「**验证文件，不信任徽章**」 |

---

## 一、Codex 3D 桌宠（最直接的答案）

### 1. `Igloo302/codex-pet-3d` ★ MIT ⭐ 首选

**这是本次调研最有价值的发现。** 它把社区通用的
[awesome-codex-pet](https://github.com/legeling/awesome-codex-pet) 2D 格式**扩展到 3D**，
并保证 100% 向后兼容（3D 模型可烘焙成 2D sprite 给现有客户端用）。

```
Model.glb (rigged + 9 动画)
   ├── 3D 运行时: Three.js 查看器 / Electron 桌宠（30Hz 光标轮询 + LookAt 头骨跟随）
   └── 2D 烘焙:   Puppeteer + Three.js 无头渲染 → 1536×2288 lossless WebP → 任何现有 2D 客户端
```

**已验证资产：`assets/cyber-cat/model.glb`**

| 指标 | 值 |
|---|---|
| GLB 长度校验 | ✅ 694,524 == 694,524 |
| 顶点 / 三角面 | 5,547 / 9,146 |
| 骨骼 | 5（Root / Head / LeftArm / RightArm / Tail） |
| 动画 clip | **9 个**：Idle, Wave, Jump, Run_Right, Run_Lest, Work, Waiting, Review, Failed |
| 材质 / 贴图 | 5 / 2 |
| 许可 | **MIT**（2026 Codex Pet 3D Contributors） |

`assets/cyber-cat/pet-3d.json` 声明作者 **jyshen**，描述
"A charming, richly detailed stylized cyber cat companion **for Codex**"。

> **注意**：这是猫不是人，骨骼只有 5 根（猫用不着人形骨架）。
> 形态对、交互完整，但**不是可换装的通用角色**。

仓库还包含 **`packages/spec`** —— 一套 3D 宠物资产规格校验器
（顶点/三角面/贴图尺寸/文件大小/骨架/clip 预算），以及
**Web Studio**（浏览器里拖 .glb 进来实时预览 + 校验）。

### 2. `Sun-Lebs-For-DeepOM/Codex-3D-Pet` ★ MIT —— Windows 实时 3D

给 Codex 桌面版做**实时 3D 桌宠**，Direct3D 11 + .NET Framework 4.x。

- 原创角色 **「芽芽·3D」**（MIT）
- 通过 Windows UI Automation 检测 Codex 桌宠窗口并叠加 D3D 画面
- 只读查询 `thread_history_1.sqlite` / `state_5.sqlite` 判断任务状态
- 行为映射：开始任务→展开终端打字；多任务完成→逐个庆祝；任务失败→跌坐；等待回复→每 20s 挥手
- 姊妹仓库 `SilverWolf-Codex-Pet`（银狼角色独立包）

**已验证资产：`examples/sprout/pet.bin`**（自定义二进制格式，非通用 VRM）

| 字段 | 值 |
|---|---|
| 容器校验 | ✅ 32 + PNG + 12,590×28 + 66,606×2 == 485,833 |
| 顶点 / 索引 | 12,590 / 66,606（≈22,202 面） |
| 渲染批次 | 5（身体 / 待机手臂 / 工作手臂 / 终端 / 提示特效） |
| 骨骼权重槽 | 19（身体、衣装、头部、贴图脸、发束、头饰、镜片、左右臂×2、终端特效、头发细节×3、双腿、提示特效） |
| 顶点范围 | Y 0～5.47（脚底 y=0），X ±1.45 |

格式由 `docs/packs.md` 完整定义，**是 D3D11 私有格式**，无法直接喂给通用 VRM 运行时。

### 3. `DarkSlaayer/3D-Codex-Pets` —— 纯程序化生成

macOS 专用，**明确不使用任何导入的 GLB/OBJ/FBX/STL/贴图**——
只用 JSON 图元（box / wedge / pyramid / 低模圆形 / chamfer）程序化拼装，
带 5 种身体原型和 9 状态预览。自带 `hatch-3d-pet` Codex skill。

> 思路很聪明（安全、无素材依赖），但**产物不是可复用的模型资产**，无法入库。

### 4. `legeling/awesome-codex-pet` ★1362 MIT —— 生态索引

**792 个宠物**（`pets/<name>--<author>/pet.json` + `submission.json`），
394 张 webp 预览，含 `categories.json` / `collections.json` / 多语言 README。
还带两个 Codex skill：`hatch-pet-v1`（生成宠物）和 `submit-codex-pet`（提交）。

> 全部是 2D sprite。**但它是「社区怎么把 Codex 拟人化」的最佳一手资料**——
> `pet-quality-tracker.md`（28KB）记录了质量评审标准。

---

## 二、通用 AI 桌宠的 VRM（真人级 3D）

| VRM | 仓库 | VRM 版本 | 顶点 | 面 | 骨骼 | 表情 | springBone | 贴图 | 许可 |
|---|---|---|---:|---:|---:|---:|---|---:|---|
| `webwaifu.vrm` | `LEOSOLAR8/webwaifu-ai-assistant` | 0.0 | 217,959 | 64,921 | 20 | 14 | **53组/28碰撞** | **33** | ⚠️ 无 |
| `Iris.vrm` | `GlockTian/test-vrm-with-chatgpt-prompt` | 0.0 | 86,100 | 37,448 | 20 | 14 | 36组/28碰撞 | 26 | ⚠️ 无 |
| `gpt-live-sample.vrm` | `BaltoonInc/gpt-live-3d` | 1.0 | 24,951 | 36,470 | **54** | 18 | 22组/13碰撞 | 18 | ✅ **允许商用+可改可再分发** |
| `AvatarSample_VRM1.0.vrm` | `Kirakun0328/text-to-vrma` | 1.0 | 94,016 | 29,542 | **54** | 14 | 12组/22碰撞 | 27 | ⚠️ 禁止修改 |

### `gpt-live-sample.vrm` = 唯一许可干净的高质量 VRM ⭐

VRM 内嵌 meta：

```json
{
  "name": "VRM1_Constraint_Twist_Sample",
  "authors": ["pixiv Inc."],
  "avatarPermission": "everyone",
  "commercialUsage": "corporation",
  "creditNotation": "unnecessary",
  "modification": "allowModificationRedistribution",
  "allowRedistribution": true,
  "licenseUrl": "https://vrm.dev/licenses/1.0/"
}
```

→ **可商用、可修改、可再分发**，是唯一能进主仓的 production 级 VRM。

### `webwaifu.vrm` —— 最高物理质量，但授权不明

WEBWAIFU 是浏览器端 AI VTuber 平台（Whisper 语音识别 + OpenAI/Gemini/Ollama 多provider
+ Azure TTS + Twitch 聊天接入），自带这个 VRM 作为默认形象。

**53 组 springBone / 28 个碰撞器 / 33 张贴图 / 19 材质** —— 物理表现是所有候选里最好的。
但：仓库**无 LICENSE 文件**，VRM 内嵌许可字段**全空**，作者信息也缺失。
→ 只能 metadata-only 登记，**不能入库本体**。

---

## 三、Claude / Anthropic 方向

| 资产 | 状态 | 说明 |
|---|---|---|
| `SkyeShark/claudes-body` → `Claude_Toon.vrm` | 已验证 | **用户判定为「水货」，本轮数据支持这个判断** |
| `nanocle/Charakuru` | ✗ | 框架本身不含目标 VRM |
| `kokushin/charakuru-claude-code` | ✗ | 是 Claude Code skill，角色以 Codex 为核心 |

### `Claude_Toon.vrm` 逐项体检（修正解析器 bug 后的真实数据）

| 指标 | Claude_Toon | DeepSeek 大肥鱼 | webwaifu |
|---|---:|---:|---:|
| 三角面 | 17,598 | 92,344 | 64,921 |
| 顶点 | 9,889 | 63,544 | 217,959 |
| 贴图 | **0** | 8 | 33 |
| 材质 | 9 | 10 | 19 |
| springBone 组 | **1** | 40 | 53 |
| springBone 关节 | 10 | 167 | 53 |
| **碰撞器** | **0** | 11 | 28 |
| 骨骼 | 22 | 53 | 20 |
| 表情 | 19 | 41 | 14 |
| humanoid 骨骼 | 缺 leftEye/rightEye | 完整 | 完整 |
| 文件内动画 | 无 | 无 | 无 |

**水货的具体原因（不是"水"，是缺关键要素）：**
1. **0 张贴图** —— 全部纯色 MToon 材质，没有任何纹理细节
2. **0 个碰撞器** —— springBone 会穿过身体，头发/裙摆物理直接失效
3. **只有 1 组 springBone** —— 仅尾巴，全头发/裙摆无物理
4. **缺 leftEye/rightEye 骨骼** —— 无眼球控制，眼型靠贴图/形态切换
5. 22 根骨骼是**简化人形**（VRM 标准 25 根里缺 3 根）
6. 上游 meta 的 `name`/`version`/`authors` 被导出器写成字面量 `"undefined"`

→ 评级 `simplified`（原判定 experimental 是解析器 bug 导致，见下）。

---

## 四、重大发现：大肥鱼的真正上游是 MIT ⭐

`qianyiai/KuroCat` 仓内 `src/assets/dafeiyu/LICENSE-MIT.txt` 明确：

> BigFish (大肥鱼 / 鲸鱼娘) sprite frames in this directory are derived exclusively from
> the **MIT-licensed** runtime pet assets of `PC2005-cloud/dsh-pet`
> (repackaged in `QCYTSN/dsh-dafeiyu` under `assets/pet/`).
> No restricted `legacy/` frames are used.

**即：之前登记的 CC BY-NC-SA 是错的，真正的上游是 MIT。**
这直接影响「能否再分发」—— MIT 允许。

---

## 五、KuroCat（★3521 MIT，真正的 3D 桌宠）

```
qianyiai/KuroCat — Free open-source 3D/2D desktop typing cat pet & AI companion
                   (Bongo Cat alternative, Rust/Tauri, Win/Mac/Linux/Android)
```

| 资产 | 指标 |
|---|---|
| `src/assets/naiwa/naiwa.glb` | ✅ 509,852 字节，GLB 长度校验通过 |
| 顶点 / 面 | 14,387 / 18,482 |
| **骨骼** | **31 根完整 VRM 标准人形**（hips/spine/chest/neck/head/shoulder/upperArm/lowerArm/hand/upperLeg/lowerLeg/foot/digit） |
| 材质 / 贴图 | 2 / 3 |
| 动画 | 0（运行时程序化驱动） |
| 许可 | MIT |

完整 VRM 标准骨骼名 —— **这是本次找到的唯一「非猫非头雕」的完整人形 3D 模型**。

---

## 六、Codex 仍无成品 VRM

搜索覆盖：GitHub code search / tree API、codeload tarball 全树扫描、
Booth、VRoid Hub、charakuru、模之屋、petdex.dev、awesome-codex-pet 全量 792 条。

**Codex 社区的实际形态：**
- **2D sprite**：awesome-codex-pet 的 792 个、petdex 的 `jokebear-codexpet`、
  crosspet、LLMPET、clawd —— 主流形态
- **3D GLB + 自研运行时**：codex-pet-3d、Codex-3D-Pet、VibePaw、codex-companion
- **程序化生成**：DarkSlaayer/3D-Codex-Pets

**没有任何一个 Codex 角色做成 VRM。** VRM 是「绑定 + 表情 + 物理」的动画标准，
而桌宠场景只需要剪影 + 几个动作，GLB + 5 根骨骼就够用，成本更低。

---

## 七、顺带修正的一个解析器 bug（重要）

`tools/validate_vrm.py` 统计面数时，**把 glTF accessor 索引当成了元素个数**：

```python
# 错误：POSITION 存的是 accessor 索引，不是 count
pos = (pr.get("attributes") or {}).get("POSITION")
n = pos.get("count") if isinstance(pos, dict) else (pos or 0)
```

正确做法要回 `accessors[]` 取 `count`：

```python
def _count(ref):
    if isinstance(ref, dict): return int(ref.get("count") or 0)
    if isinstance(ref, int) and 0 <= ref < len(accessors):
        return int(accessors[ref].get("count") or 0)
    return 0
```

**影响**：Claude_Toon 曾被误判为「171 面 / experimental」，
实际是 **17,598 面 / simplified**。质量分级阈值已按修正后的真实数据重新校准。

---

## 九、⭐ `yw0nam/YUI` —— 本轮最大发现：AI agent 桌宠 + 76 个 VRMA 动画

**这是唯一一个把「AI agent ↔ 3D 角色 ↔ 动画资产」三者串起来的项目。**

仓库：`https://github.com/yw0nam/YUI`
- 描述直白写着：`Desktop pet for AI agents. Supports Claude Code, Codex, Gemini CLI, Hermes Agent...`
- 许可：**PolyForm Noncommercial 1.0.0**（源码）
- 截至 2026-12-19，仓库当天仍有 push

### 9.1 它带了什么

| 类别 | 内容 | 说明 |
|---|---|---|
| 默认角色 | `resources/vrms/AvatarSample_A.vrm` (26.8 MB) | pixiv 官方示例角色 |
| 落地页角色 | `docs/landing/assets/yui-landing.vrm` (5.2 MB) | 同角色的压缩版（顶点完全相同） |
| **动画库** | `public/motions/*.vrma` **× 76**（14.3 MB） | idle / dance / climb / peek / tool / emotion |
| 运行时 | Three.js + VAD（Silero VAD, ISC/MIT） | 语音活动检测驱动口型 |

### 9.2 动画库许可分三档（这是最值得学的地方）

上游 README 用 `### Credits` 折叠块逐条交代了每个动作的来源与条款：

| 来源 | 数量 | 条款 | 本仓处理 |
|---|---:|---|---|
| **Adobe Mixamo** | 8 | royalty-free，允许商用与再分发 | ✅ `full` 入库 |
| **EmoteSet_Free_v130**（necocoya） | 17 | 允许修改/转换/捆绑，**须署名**产品名+社团名+Booth 链接；禁止单独转售原始文件 | ✅ `full` 入库（已写 attribution） |
| **Mate Engine**（Shiny） | 51 | 非商业免费使用，**需署名 Shiny**，商用需单独授权；**再分发范围未明确** | ⚪ `metadata-only`（已登记全部哈希，文件未入库） |

> **方法论要点**：仓库级 LICENSE 只覆盖源码，`public/motions/` 是第三方资产，**各自遵循原作者许可**。
> 这与本仓「仓级 MIT 不能覆盖文件内嵌更严格授权」是同一条原则的两个方向。

### 9.3 VRMA 格式实测

VRMA 是 VRM 1.0 标准的动画容器（GLB + `VRMC_vrm_animation` 扩展）：

```
格式校验   : GLB 长度头 == 实际文件长度  ✅ 76/76
扩展       : VRMC_vrm_animation
目标骨骼   : 51 根 humanoid
动画通道   : 52 / clip
时长       : 1.2 – 27.3 秒
```

⚠️ **踩坑**：VRMA 导出器常常**不写** `accessor.min/max`，只看这两个字段会把所有动画时长读成 `0.0s`。
必须解 BIN chunk 拿时间戳数组的真实末值。详见 `tools/validate_vrm.py::_read_scalar_times`。

### 9.4 pixiv AvatarSample_A —— 许可最宽松的人形基底

`resources/vrms/AvatarSample_A.PROVENANCE.md` 是上游自带的逐条许可摘录：

- ✅ 免费使用，**含商业用途**
- ✅ 无需署名
- ✅ 允许修改与再分发
- ❌ 禁止设为 CC0
- ❌ 禁止无故收费再分发
- ❌ 禁止搭建"角色生成服务"
- ❌ 禁止暗示 pixiv 背书

模型实测：VRM 0.0 / 40,406 顶点 / 29,221 面 / 13 贴图 / 20 骨骼 / 14 表情 / 12 组 springBone（22 碰撞器）。

---

## 十、`LuisCarlosOrobio/andropia` —— 「验证文件，不信任徽章」

许可：代码 Apache-2.0，资产各自条款。

它的 `ASSET-LICENSES.md` 值得直接抄作业：

> **Policy: verify the file, not the badge.**
> 在为本项目挑选资产时，发现了三个声称某种许可、但文件自身却矛盾的来源 —— 仓库徽章、文件名后缀、精选注册表索引。
> 每个资产进入仓库前，先 dump 出其内嵌元数据并人工阅读。

它收录的 `avatars/robot/RobotExpressive.glb`：
- **CC0 1.0 公有领域**（作者 Tomás Laulhé / Quaternius）
- 463,988 B，7,214 顶点 / 3,237 面，3 材质，**43 关节 skin**，**14 个动画 clip**，头部 3 个表情 morph target
- FBX2glTF 转换，Don McCurdy 添加了 morph target
- ⚠️ **0 贴图** —— 刻意低模，适合做程序化动画/表情演示载体，不是精细角色

本仓独立解析结果与该文档**完全一致**，已按 CC0 入库。

---

## 十一、本轮新增的能力维度：VRMA 动画资产

在扩展 `tools/validate_vrm.py` 之前，本仓只能表达「模型」。

新增后：

| 字段 | 含义 |
|---|---|
| `is_vrma` | 是否为 VRMA 容器 |
| `vrma_clips` | 动画片段数 |
| `vrmaChannels` | 动画通道数 |
| `vrmaDurationSeconds` | 片段时长（秒） |
| `vrmaTargetBones` | 可驱动的 humanoid 目标骨骼数 |
| `qualityLevel = animation-clip` | 新的质量档位 |

同时 `tools/ingest_asset.py` 扩展为支持**多文件资产**（候选给 `extraFiles` 列表），
一个资产目录下可落地 N 个动画文件（如 17 个 EmoteSet 动作）。

---

## 十二、检索结论汇总（第二轮）

| 问题 | 结论 |
|---|---|
| 有没有 Claude/Codex/Grok 的**官方** VRM？ | ❌ 至今没有 |
| 有没有 Claude/Codex/Grok 的**可用** 3D？ | ✅ 有（多为二创静态 GLB 或 GLB+动画），见第一、三节 |
| Codex 有完整 3D 桌宠技术栈吗？ | ✅ `Igloo302/codex-pet-3d`（MIT，GLB+9动画+Three.js/Electron 运行时） |
| Codex 有**动画资产**吗？ | ✅ 本轮新增：YUI 的 8 个 Mixamo 移动动作 + 17 个 EmoteSet 表情动作 |
| 有没有许可干净的高质量 VRM？ | ✅ `gpt-live-sample.vrm`、`pixiv-avatarsample-a`、`pixiv-vrm1-constraint-twist-sample` |
| 有没有 CC0 的资产？ | ✅ `RobotExpressive.glb`（+14 动画 clip） |
| 最大收获 | ⭐ **YUI**：AI agent 桌宠项目 + 76 个 VRMA 动作 + 最宽松的 pixiv 人形基底 |

## 八、下载通道实测（本轮踩坑记录）

| 通道 | 实测速度 | 结论 |
|---|---:|---|
| GitHub Release 直连 | ~10 KB/s | 本 IP 被限速 |
| GitHub API asset 端点 | ~22 KB/s | 未认证 60 次/小时配额 |
| `gh-proxy.com` + Release 整文件 | **~9.7 MB/s** | ✅ 最快 |
| `gh-proxy.com` + Range 分片 | ~70 KB/s | ❌ Range 被限速 |
| `gh-proxy.com` + raw 整文件 | ~83–130 KB/s | ✅ 可用 |
| `gh-proxy.com` + codeload tarball | ~123 KB/s | ✅ 可用，取单文件最稳 |
| `ghproxy.net` | 返回拦截 HTML | ❌ 不可用 |

**推荐组合**：
- 单文件 → `gh-proxy.com` + codeload tarball 提取
- Release 大文件 → `gh-proxy.com` 整文件（不要 Range）
- 仓库树扫描 → GitHub tree API（不受 tarball 大小限制）

### 9.3 同一模型的两种体量：`AvatarSample_A` 原版 vs 落地页压缩版

| 变体 | 大小 | 路径 | 结构 |
|---|---:|---|---|
| 原版 | 26,781,812 B | `resources/vrms/AvatarSample_A.vrm` | 29,221 面 / 40,406 顶点 / 13 贴图 / 20 骨骼 / 14 表情 / 12 组 springBone |
| **落地页压缩版** | **9,684,112 B** | `docs/landing/assets/yui-landing.vrm` | **完全相同**（仅网格压缩） |

两者模型结构逐项一致，压缩版省约 64% 体积 —— 对网页端首屏加载很有价值，已作为独立资产入库（`pixiv-avatarsample-a-landing`）。许可与原版相同（pixiv 示例条款，允许商用+免署名+可改可再分发）。

> ⚠️ 实测踩坑：同一路径的**并发**下载曾得到 5,160,942 B 的截断文件。GLB 容器长度头检查能立即发现这种截断，但只有 `git blob SHA-1` 比对能确认字节与上游 Git 对象**完全**一致 —— 本轮 76 个 VRMA 全部通过该校验。

### 9.4 许可分级的一个新维度：条款「已识别」≠「可再分发」

Mate Engine 的条款属于典型的「识别得出来，但覆盖不到本仓用途」：

- 应用层：AGPL v3 + MateProv2（开源软件许可，与动作文件无关）
- 默认角色：All Rights Reserved by Yorshka Shop
- **动作文件本身：未公开独立条款**

上游 YUI 的声明是「非商业免费使用 + 需署名 Shiny + 商用需单独授权」。这既不是 `NOASSERTION`（许可完全未知），也不是 MIT（可自由再分发）—— 它落在中间地带：**再分发范围未明确**。

因此本仓为入库器新增了 `redistributable: false` + `redistributionBlockReason` 显式开关，用来表达这种「许可已识别但不足以入库」的状态，而不是硬塞进 `NOASSERTION` 兜底。相应地，`metadata-only` 模式下**每个文件**都要标记 `distributed: false` 与未入库原因（多文件资产此前只标记了主文件）。

## 远端 LFS 实体校验（2026-12-20）

`git lfs pull` 与 GitHub LFS batch 端点在本机极慢/超时；改用 LFS 的 CDN 通道
`media.githubusercontent.com/media/<owner>/<repo>/<branch>/<path>` 直接取实体，
下载后计算 SHA-256 与本地比对。

```bash
python3 tools/verify_remote_lfs.py --repo openworldmap/CubitPlay_Res \
    --branch main --workers 5 --json-out /tmp/lfs_remote_verify.json
```

**结果：9 / 9 全部通过，合计 110,022,776 字节**

| 文件 | 远端字节 |
|---|---|
| `assets/codex-pet-3d-cyber-cat/files/cyber-cat.glb` | 694,524 |
| `assets/deepseek-chan/files/deepseek-chan-blend1.blend` | 26,536,472 |
| `assets/deepseek-chan/files/deepseek-chan-vrm1.vrm` | 33,616,628 |
| `assets/deepseek-chan/preview/preview-01.png` | 959,356 |
| `assets/kurocat-naiwa-3d/files/naiwa.glb` | 509,852 |
| `assets/pixiv-avatarsample-a-landing/files/avatarsample-a-landing.vrm` | 9,684,112 |
| `assets/pixiv-avatarsample-a/files/avatarsample-a.vrm` | 26,781,812 |
| `assets/pixiv-vrm1-constraint-twist-sample/files/vrm1-constraint-twist-sample.vrm` | 10,776,032 |
| `assets/quaternius-robot-expressive/files/robot-expressive.glb` | 463,988 |

### 两个坑

1. **串行下载不可行** —— 本机到 GitHub 带宽约 350 KB/s，单个 694 KB 文件都能耗尽
   900s 超时。必须线程池并发（4~5 路）。
2. **Range 续传不能叠加 `curl -C -`** —— 服务端在收到 `Range` 时返回 `206`，
   但叠加 `-C -` 后 curl 会以 33/36 报错并**覆盖**已下载的 `.part`，
   导致文件反复从头下载。正确做法：只用 `Range` 头 + 写 `.seg` 分片，
   **读到 `206` 才追加，`200` 必须覆盖**。
