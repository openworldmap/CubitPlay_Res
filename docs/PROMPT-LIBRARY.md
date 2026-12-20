# 提示词库（Prompt Library）

> 面向**高品质手绘 / 游戏画面**生成的公开提示词集。
> 每条条目都保留**来源原文**、**来源元数据**与**本地参数化增强**三层，且三者严格分离。

---

## 1. 这个库解决什么问题

做游戏画面时，提示词散落在各种博客、视频简介、第三方提示词站里，缺三样东西：

1. **可核验的出处** —— 哪条来自哪里、谁写的、什么时候、能不能公开看到；
2. **原文不被篡改** —— 二次编辑后仍能区分「作者原话」和「我的改写」；
3. **可参数化复用** —— 换模型、换渲染器、换画风、换角色时不用重抄一遍。

本库把这三件事做成数据模型与工具约束。

---

## 2. 目录结构

```
prompts/
  astra-isometric-fantasy-game-scene/          # 等距幻想游戏画面
    prompt.json                       # 条目定义（唯一数据源）
  astra-retro-rpg-voxel-bonfire/                # 复古 RPG 美术规格
    prompt.json
  fable-52-handpainted-art-history-speedrun/    # 手绘画风连续重绘
    prompt.json
  astra-handdrawn-vector-explainer/            # 手绘矢量插画动画
    prompt.json
  astra-6-3-gt-race-stunning-visuals/          # GT 赛车级惊艳画面
    prompt.json
  astra-6-3-naval-battle-cinematic-visuals/     # 电影感海战 + 自试玩
    prompt.json
  astra-6-3-yuanming-realism-iteration/         # 两轮式画质迭代
    prompt.json
  astra-6-3-pixel-miniature-world-webgl/         # 3D 像素微缩世界（图片 OCR）
    prompt.json
catalog/
  schemas/
    prompt.schema.json                # 条目 Schema（校验器读它）
tools/
  prompt_lib.py                       # 加载 / 检索 / 渲染 / 校验
  test_prompts.py                     # 39 项测试（含 14 项变异测试）
```

设计原则：**新增条目只需放一个目录写 `prompt.json`，不必改任何代码。**

---

## 3. 三段核心提示词

### 3.1 等距幻想游戏画面

- **条目**：`astra-isometric-fantasy-game-scene`
- **模型**：GPT-6.3 Astra（**已由 OpenAI 官方页独立确认**）
- **来源**：<https://astra3d.app/prompts/isometric-fantasy-graphics-demo>
- **粒度**：`full-scene`

一句话把镜头、画风、光照、性能、交互、资产边界、终止条件全部写定：

> Build me a graphics demo: isometric camera, voxel-ish art style with realistic shading
> and reflective wet floors, a character in an interesting scene. Fantasy setting
> (think Elden Ring, Diablo). Three.js in browser, >60fps. Don't download assets.
> Time limit of 1 hour. Controls: click to move the character, camera lazy-follows;
> drag to rotate camera; scroll to zoom in/out. No gameplay for now. World should feel
> alive: motion, animations, subtle environmental behaviors. Area around player should
> look expansive, but only allow movement in a limited space. No need to confirm the
> art with me or ask questions, just go!

**可替换参数**：`camera` / `artStyle` / `shading` / `floorMaterial` / `settingReference`
/ `renderer` / `fps` / `timeLimit` / `controls` / `gameplayScope` / `worldExtent`

### 3.2 复古 RPG 游戏画面美术规格

- **条目**：`astra-retro-rpg-voxel-bonfire`
- **模型**：GPT-6.3 Astra（同上，**已独立确认**）
- **来源**：<https://astra3d.app/prompts/interactive-voxel-knight-campfire-scene>
- **粒度**：`full-scene`

六节结构，是**游戏画面统一美术规范**的标准形态：

| 节 | 内容 |
|---|---|
| 1 | Visual Theme & Art Direction —— 氛围 / Aesthetic / Shading & Post-Processing |
| 2 | Scene Geometry & Assets —— 100% 程序化，零外部 `.gltf/.obj` |
| 3 | Interactive State Machine —— 6 个可切换状态与程序化动画 |
| 4 | Camera System —— 4 个相机预设与插值切换 |
| 5 | UI & Audio —— 8-bit HUD 与 Web Audio 程序化音效 |
| 6 | Technical Specifications —— 单文件、ES Module CDN、模块化、响应式 |

**参数化要点**：`aesthetic` 可整体换成手绘绘本 / 赛璐璐 / 水彩 / 油画 / 黏土定格；
第 2–6 节用 `section` 参数从原文自动抽节，改 `aesthetic` 时原文分节不受影响。

### 3.3 Fable 5.2 手绘画风连续重绘

- **条目**：`fable-52-handpainted-art-history-speedrun`
- **模型**：Claude Fable 5.2（Anthropic，**模型名与发布日 2026-11-09 均已由官方页独立确认**）
- **来源**：<https://www.163.com/dy/article/LBDBC6QO0511CSAO.html>（爱范儿 / ifanr，转载 APPSO 整理的社区提示词）
- **粒度**：`style-and-look`

15 秒内横跨四万年画风连续重绘，天然覆盖手绘体系：

> Create a 15-second high-speed art history speedrun animation.Show a person sitting at a
> small table with a drink, and a cat nearby, continuously repainted in rapid succession
> through major art styles across 40,000 years.Each style transition is very fast.
> Corner text labels the year/era.Throughout the video, the cat is doing its own little
> subplot, and in the final 2026 frame the cat knocks over or breaks the cup.Keep it
> playful, fluid, and cinematic.

画风序列：洞穴壁画 → 古埃及壁画 → 阿提卡黑绘陶 → 哥特手抄本 → 文艺复兴 →
浮世绘巨浪 → 印象派 → 立体主义 → 早期光线追踪 CGI → 扁平现代矢量插画。

### 3.4 来源补充：掘金《复原了圆明园！16 个神仙玩法，提示词全在这了》

- **URL**：<https://juejin.cn/post/7718219697041113124>
- **作者**：AI信息Gap ｜ **发布**：2026-12-13 ｜ **取回**：2026-12-20
- **提取方式**：`POST api.juejin.cn/content_api/v1/article/detail`
  （`article_id` + `client_type: 2608`），正文在 **`data.article_info.mark_content`**；
  提示词以 **4 空格缩进引用块**呈现（不是代码块）。
- **限流**：同一端点连续请求会返回 `Access Denied` / `HTTP 444`；
  逐篇间隔 3.5s 可稳定通过。

该文含 16 段公开提示词原文，覆盖 GT 赛车 / 海战 / 地铁模拟器 / 3D 圣诞树 /
圆明园复原 / 噪点字视频等。本库从中收了其中**画面类**的三段（3.4.1–3.4.3）。

### 3.4.1 GPT-6.3 Astra：两句话做出《GT 赛车》级惊艳画面

- **条目**：`astra-6-3-gt-race-stunning-visuals`
- **模型**：GPT-6.3 Astra（**已由 OpenAI 官方页独立确认**）
- **来源**：<https://juejin.cn/post/7718219697041113124>（掘金 / AI信息Gap，2026-12-13）
- **粒度**：`full-scene`

> 给我做一款类似《GT 赛车》的游戏，画面效果要足够惊艳，所有游戏素材都用 Blender 制作。
> 别满足于追平目前的行业最高水平，你的任务是超越它。

**为什么值得单独收**：这是**两句话**级别的极简指令 —— 游戏类型、画面质量目标、
素材管线、质量基线，四件事一次说清，没有任何冗余。原文记录该提示词由
GPT-6.3 Astra 持续模式实际完成（自述工作 24 小时，产出 8 车 8 赛道、雨刷动画、
轮胎水花、车身变形、双人同屏）。

**参数化**：`gameType` / `visualGoal` / `assetTool` / `standard` —— 换成任何类型
（竞速 / 射击 / 解谜）只需改四个值。

### 3.4.2 GPT-6.3 Astra：电影感 3D 海战 + 交付前自试玩

- **条目**：`astra-6-3-naval-battle-cinematic-visuals`
- **来源**：同上
- **粒度**：`full-scene`

> 做一款 3D 海战游戏，让海盗船在遍布岩石岛屿的海面上用大炮展开激战。天气晴朗，
> 海浪汹涌，画面要有电影般的真实感和视觉冲击力。核心玩法是操控船只，抢占有利的
> 炮击位置。游戏还要支持切换视角。做完后自己运行并试玩一遍，确保游戏真的能玩。

**结构拆解**（可直接套用到任何画面类任务）：
场景 → 天气 → **画面质量目标** → 核心玩法 → 视角要求 → **交付前自验证**。

最后一句是整条提示词的关键：它把「模型自己验收」写进了指令，
原文明确标注「划重点，最后一句千万别删」。

### 3.4.3 GPT-6.3 Astra：圆明园复原 —— 两轮式画质迭代（`pipeline-refine`）

- **条目**：`astra-6-3-yuanming-realism-iteration`
- **来源**：同上
- **粒度**：`pipeline-refine`

**第一轮**（目标 + 参考来源 + 工具 + 时间盒 + 自查）：

> 把圆明园大水法复原成 1860 年被毁前的样子，记得让喷泉喷出水来。先去查找历史铜版画、
> 老照片和测绘图，参考这些资料在 Blender 中建模，再渲染一段 20 秒的视频。画面要逼真到
> 像用摄像机现场拍摄的一样。你有 45 分钟，拿出你的最高水平。做完后自己从头到尾看一遍
> 视频，哪里看着假，就修哪里。

**第二轮**（具体缺陷 + 子智能体判定 + 终止条件）：

> 看起来还是像电子游戏。室内假，室外假，周围的环境也假。我要的是实拍般的效果，
> 一点渲染味都不要有。先去研究如何让场景看起来足够真实，再动手重新渲染。派几个
> 子智能体，让它们分别检查视频的不同片段，判断画面是否像实拍的，并说明理由。
> 根据它们的反馈反复修改，直到它们一致认为画面足够以假乱真。过不了它们这关，
> 就不许停。

**这是本库最值得学的结构**：返修提示词不泛泛说「再改好一点」，而是
**指名具体缺陷（室内假/室外假/环境假）→ 换一套研究方法 → 引入独立判定者
（子智能体）→ 设置不可绕过的终止条件**。把「我觉得不够好」变成可执行的验收流程。

### 3.5 3D 像素微缩世界（WebGL2 三段式）—— **图片 OCR 来源**

- **条目**：`astra-6-3-pixel-miniature-world-webgl`
- **模型**：GPT-6.3 Astra（已由 OpenAI 官方页确认）
- **来源**：<https://news.qq.com/rain/a/20261213A065US00>（腾讯新闻 / 藏师傅，2026-12-13）
- **取得方式**：**`image-ocr`** —— 该提示词在原文里是**一张图**，不是 HTML 正文
- **粒度**：`full-scene`

原文图是 **1920×1080 原图，三栏并列版式**：

| 栏 | 标题 | 内容 |
|---|---|---|
| 01 | 场景设计与建模 | 场景（**方括号内可替换主题**）、任务、构图、造型 |
| 02 | 光照与像素渲染 | 延迟渲染 G-buffer、光照、SSAO、体积光、像素合成、移轴 |
| 03 | 动态、镜头与验收 | 模拟、Boids 群体、互动、运镜、性能、验收 |

**结构亮点**：
- `场景` 段落用**方括号**包住可替换主题 —— 原图明确写「只需替换方括号 [ ] 内的场景描述」
- 02 段给出**可执行的渲染规格**：`gl.drawBuffers` 写 G-buffer、`DEPTH_COMPONENT24` 存深度、
  SSAO 邻域 12 点、Blinn-Phong 高光指数 64→8、体积光 16 步 Ray Marching、
  4×4 Bayer 抖动锁像素格、最终 `gl.NEAREST` 放大 4 倍到 1920×1080
- 03 段的**验收**段要求「实际运行并截取四幅全景、主体近景与夜景，逐张检查遮挡、穿模、
  空背面和过曝，回放查闪烁」—— 把 QA 写进提示词本身

**参数化**：三栏分别对应 `sceneDesign` / `rendering` / `dynamics` 三个参数。

> ⚠️ 本条 `quoteMethod` 标记为 **`image-ocr`**，与文字版条目严格区分；
> OCR 结果经人工校正噪声，但个别技术名词（如材质段）可能有 OCR 偏差。

### 3.6 补充：手绘矢量插画科普动画

- **条目**：`astra-handdrawn-vector-explainer`
- **模型**：GPT-6.3 Astra（**已由 OpenAI 官方页独立确认**；原文同时注明「Fable 5.2 应该也行」）
- **来源**：<https://www.woshipm.com/ai/6509676.html>（人人都是产品经理，@歸藏的AI工具箱 原创）

中文原文，含分层构图（前景错落探入 / 中景留互动空间 / 远景两三层明暗）、
三次贝塞尔自然轮廓、沿曲线按弧长排布的重复细节，以及「关字幕自检 → 慢放检查接缝」
的自验证流程。

---

## 4. 用法

```bash
# 列出全部条目
python3 tools/prompt_lib.py list

# 检索
python3 tools/prompt_lib.py search --tag astra --granularity full-scene
python3 tools/prompt_lib.py search --model fable
python3 tools/prompt_lib.py search --query 手绘

# 渲染参数化版本
python3 tools/prompt_lib.py render astra-isometric-fantasy-game-scene \
    --set artStyle=hand-painted --set renderer="WebGPU + Three.js"

# 只取来源原文（逐字保留）
python3 tools/prompt_lib.py render fable-52-handpainted-art-history-speedrun --original

# 校验（CI 用；错误退出码 1）
python3 tools/prompt_lib.py verify
```

### 消费端：从任意目录调用

`--prompts-dir` 是**全局参数**，所有子命令共用。消费端只下载需要的文件时：

```bash
# 只拉 schema + 库 + 需要的条目，然后从任意 cwd 调用
curl -sLO https://raw.githubusercontent.com/openworldmap/CubitPlay_Res/main/tools/prompt_lib.py
curl -sLO https://raw.githubusercontent.com/openworldmap/CubitPlay_Res/main/catalog/schemas/prompt.schema.json
curl -sLO https://raw.githubusercontent.com/openworldmap/CubitPlay_Res/main/prompts/<slug>/prompt.json

python3 tools/prompt_lib.py --prompts-dir ./prompts verify
python3 tools/prompt_lib.py --prompts-dir ./prompts render <id>
```

> ⚠️ `raw.githubusercontent.com` 有速率限制。批量拉取时请在请求之间加 2–3 秒间隔，
> 否则会静默返回空响应（本机实测：连续 6 个请求无间隔只成功 1 个）。

代码内调用：

```python
from prompt_lib import render_prompt, search

text = render_prompt(
    "astra-retro-rpg-voxel-bonfire",
    overrides={"aesthetic": "hand-painted storybook / gouache"},
)
hits = search(tag="astra", granularity="full-scene")
```

---

## 5. 数据模型要点

条目 Schema 见 `catalog/schemas/prompt.schema.json`。三个硬约束：

### 5.1 原文与增强版严格分离

- `sourceText.text` —— **来源原文，逐字保留**，不做任何改写；
- `enhancedText` —— 本地参数化产物，必须带 `rationale` 说明增量来自哪里；
- 校验器**拒绝** `enhancedText.text == sourceText.text`（那不是增强，是复制）；
- 校验器还要求增强版**必须包含原文主干句**，防止「改写」把原意改没了。

### 5.2 版本核验状态显式建模

`model.versionClaim`（来源自述）与 `model.versionVerified`（是否经官方页独立确认）
分开存。

**当前 8 条已全部完成官方核验**（`versionVerified: true`）：

| 模型 | 官方核验页 | 核验到的信息 |
|---|---|---|
| GPT-6.3 Astra | <https://openai.com/index/introducing-gpt-6-3-astra/> | og:title「Introducing GPT‑6.3 Astra」、og:description「our new flagship model for your hardest work」 |
| Claude Fable 5.2 | <https://www.anthropic.com/claude-fable-and-mythos-5-2> | 标题「Introducing Claude Fable 5.2 and Claude Mythos 5.2」、发布日 **November 9, 2026** |

注意两处**刻意的留空**，不填比填错好：

- OpenAI 该页**未暴露发布日期**（页面上唯一匹配的 `2026-04-09` 是导航链接的
  `updatedAt` 时间戳，与发布日无关），因此 `source.publishedAt` 留 `null`；
- astra3d.app 的提示词正文自述模型为「GPT-6 Astra」，本库**按官方名归一为 6.3**
  记在 `model.versionClaim`，但 `sourceText` 保持逐字不变。

新增条目若未核实，就填 `versionVerified: false`，校验器会给 warning ——
**这是提醒，不是错误，不要为了消警告而假装核实过。**

### 5.3 来源可见性必须可公开读到

`source.visibility` 只允许 `public-readable` / `public-preview`；其余值校验器给 warning。
`source.quoteMethod` 记录取得方式（`html-text` / `html-pre` / `image-ocr` / `api-json` /
`manual-transcription`），图片 OCR 的条目必须附 `evidence` 说明。

---

## 6. 可扩展设计

| 扩展点 | 做法 | 需改代码？ |
|---|---|---|
| 新增提示词条目 | 建目录写 `prompt.json` | ❌ |
| 新增可替换参数 | 在 `template.params` 里加一项 | ❌ |
| 引用原文某一段 | 参数写 `{"section": 3}` 自动抽节 | ❌ |
| 新增检索维度 | 在 `prompt_lib._match()` 加规则 | ✅ 一处 |
| 新增渲染目标 | 继承 `PromptRenderer` | ✅ |
| Schema 演进 | 改 `catalog/schemas/prompt.schema.json` | ❌（校验器读它） |

参数类型有两种：

- `default` —— 固定文本，直接替换占位符；
- `section` —— 从 `sourceText` 按 `### N.` 标题抽节，**自动带出真实原文内容**，
  避免模板里出现「(取原文第 3 节)」这种不可直接使用的占位说明。

---

## 7. 兼容性

本库是**独立子系统**，与既有 3D 资产子系统互不干扰：

- 目录隔离：`prompts/` vs `assets/`；
- Schema 隔离：`catalog/schemas/prompt.schema.json` vs `asset-manifest.schema.json`；
- 校验器隔离：`tools/prompt_lib.py verify` vs `tools/validate.py`；
- 资产索引 `catalog/index.json` 不含提示词条目（提示词库不参与资产台账）。

实测基线（新增本库后）：

| 检查 | 结果 |
|---|---|
| `tools/validate.py --strict` | 298 / 298，0 错误 0 警告 |
| `tools/build_catalog.py --check` | ✅ 同步（assets=15） |
| `tools/test_ingest.py` | 40 / 40 |
| `tools/test_mutations.py` | 43 / 43 |
| `tools/test_prompts.py` | 39 / 39（含 14 项变异） |

---

## 8. 抓取工具

搜索与抓取用的工具也已落地，供后续扩充条目复用：

| 工具 | 用途 | 备注 |
|---|---|---|
| `tools/web_search.py` | 多通道搜索 | Bing HTML / Bing RSS / 掘金 / 360 / 头条 / B 站 |
| `tools/web_fetch.py` | 正文 + 链接 + 图片抓取 | 结构化输出 |
| `tools/crawl_astra3d.py` | 批量抓 GPT-6 Astra 提示词库 | 实测 229 / 229 成功 |
| `tools/crawl_juejin.py` | 掘金正文 API 抓取 | 需 `article_id` + `client_type` |
| `tools/x_fetch.py` | 读取 X 推文 | 经 fxtwitter 镜像（本机直连 X 不可达） |

本机网络实测结论（写在这里避免重复踩坑）：

- ✅ 可达：`astra3d.app`、`news.qq.com`、`woshipm.com`、`163.com`、`api.bilibili.com`、
  `api.juejin.cn`、`api.fxtwitter.com`、`raw.githubusercontent.com`、`codeload.github.com`
- ❌ 不可达：`x.com`、`twitter.com`、`nitter.net`、`itch.io`、`claude.com/arcade`、
  `sogou.com`（反爬）、`github.com` 的 git 协议（限流超时，改用 codeload tarball）

---

## 8.5 抓取通道：浏览器兜底（`tools/browser_fetch.py`）

纯 HTTP 抓取在中文站点上经常拿到空壳页。实测：

| 站点 | curl | Patchright 浏览器 |
|---|---|---|
| 腾讯新闻文章 | 0 字（正文在 JS） | ✅ 6,272 字 + 42 张图 |
| 掘金文章 | 14 字 | ✅（但 API 更直接） |
| 百度移动版 | 403 | ✅ 1,695 字 |
| 头条搜索 | 403 | ✅ 2,093 字 |
| Sogou | anticaptcha | 仍被拦 |

```bash
python3 tools/browser_fetch.py --url <URL> --images --json-out /tmp/page.json
```

解释器自动探测顺序：`$SCRAPLING_PYTHON` → `~/Projects/Scrapling/.venv/bin/python` → 当前解释器。

**配合图片 OCR**：腾讯新闻那篇的关键提示词只在**图片**里，正文 HTML 拿不到。
做法是 `--images` 取到正文图 → 去掉 URL 尾部的 `/641` 拿**原图**（1440~1920px 宽）
→ tesseract `chi_sim+eng`，**三栏并列版式必须先按栏裁切再 OCR**，否则串栏。

---

## 9. 打包与交付

```bash
python3 tools/bundle_prompts.py --out /home/ubuntu/Projects/_bundles/cubitplay_prompts.tar.gz
```

打包器会在归档副本内**实跑**一轮完整验证（verify / 测试 / 语法 / JSON lint / 渲染冒烟），
把结果写进 `VERIFICATION-REPORT.json`，并打印 SHA-256。任一项失败即中止打包。

实测产出：

| 项 | 值 |
|---|---|
| 文件数 | 57 |
| 字节数 | 205,469 |
| SHA-256 | `0b11beaabf1b30557525af3a56b4b2e4e6f33d94d66a517049bc206a5eaeffdc` |
| 归档内验证 | 5 / 5 通过 |

归档内容包含 `reports/remote-lfs-verify.json` —— GitHub 上 9 个 LFS 对象的
**内容级 SHA-256 校验报告**（9/9 通过，合计 110,022,776 字节），
随归档一起交付，便于复核远端实体与仓内资产逐字节一致。

归档是**确定性**的：文件按路径排序、`mtime` 归零、`uid/gid` 归零，
所以同样内容重复打包得到同样的字节流（gzip 头仍可能带时间戳，
需要严格可复现时用 `gzip -n`）。

---

## 10. 许可与引用

- 本库收录的是**第三方公开提示词**，`sourceText` 原样保留，版权归原作者。
- 每条条目都记录了作者 / 站点、URL、可见性与取得方式，便于回溯与致谢。
- 二次分发前请自行确认来源站点的使用条款。
- `astra3d.app` 条目的版权与再分发条款未公开，**按「仅引用原文 + 标注出处」处理**。
