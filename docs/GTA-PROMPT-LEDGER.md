# GTA 类大型 web/3D 虚拟世界 — 公开 AI 提示词与工程指令集候选台账

> 本台账是**候选清单**，不是正式入库条目。正式入库仍走 `catalog/schemas/prompt.schema.json` 与 `prompts/`。
>
> 由 `tools/build_gta_prompt_ledger.py` 从候选池确定性重建；当前 **1648** 条，更新于 2026-12-22。

## TL;DR

- 🟢 **1648** 条候选，SHA-256 去重后
- 分级：**T1 41** · T2 242 · T3 1365
- 内容形态：真实提示词 **781** · 节选 6 · 作品描述 2 · agent 指令集 182 · agent 协议 0 · 技术/方法论 677

## 语义边界（重要）

| `promptShape` | 含义 | 可否直接投喂 AI |
|---|---|---|
| `prompt` | 公开逐字原文提示词 | ✅ 可以 |
| `prompt-partial` | 节选 / OCR 复原，可能有损 | ⚠️ 需核对 |
| `description` | 开发者作品自述，**不是提示词** | ❌ 不可以 |
| `agent-skill` | 给 AI 的工程技能指令集（SKILL.md 等） | ✅ 可以（作为 agent 上下文） |
| `agent-protocol` | 运行时协议 / 系统提示词 | ✅ 可以 |
| `technique-doc` / `methodology` | 方法论与设计参考 | ⚠️ 作为知识输入 |

`tier` 只表达**主题相关度**，与内容形态解耦：T1 才是最贴近 GTA-like 的那批。

## 模型覆盖

| 模型 | 条数 |
|---|---:|
| Claude Code / Codex（agent skill） | 548 |
| GPT-6 Astra | 386 |
| GPT-6.3 Astra | 170 |
| Claude Fable 5.2 | 126 |
| Claude Fable 5.1 | 77 |
| Claude Opus 5.5 | 76 |
| Claude Code / Cursor / Codex（AI 导演工作流） | 74 |
| 未指明 | 45 |
| 未指明（图像生成工作流） | 28 |
| Gemini 4 Neon | 19 |
| GPT-6.2 Astra | 15 |
| Kimi K3 | 15 |
| Claude Fable 5 | 14 |
| Gemini 4 Neon / Carbon | 12 |
| Claude Opus 5 | 10 |
| Fable 5.1 / GPT Image 2.5 / Tripo / Opus 5.5 / Astra（文中流水线条目） | 5 |

## 来源通道

| 通道 | 条数 | 说明 |
|---|---:|---|
| TripoGrowthLab/awesome-3d-prompts | 492 | 3D 提示词目录，493 条提取，含模型归属 |
| BeatAPI/awesome-ai-games | 270 | 277 条浏览器游戏提示词，模型/技术栈/作者齐备 |
| momozi1996/awesome-gpt-6.3-astra-games | 170 | GPT-6.3 Astra 公开提示词大表，170 条逐字 |
| agent skill (Claude Code / Codex 指令集) | 157 |  |
| bindaksu/gamedev-skills | 138 | 41 个游戏开发 agent skills（含 live-service） |
| abagames/agentic-gamedev-skills | 129 | 250 个 agentic gamedev skill 文档 |
| scottstts/Threejs-Awesome-Graphics-Agent-Skills | 96 | 29 个 three.js 图形 skill（程序化建筑/地形/植被/VFX） |
| ygstudio-game/awesome-cinematic-web-dev | 74 | AI 导演工作流，含 R3F/WebGPU/Blender 管线与提示词 |
| astra3d.app | 41 | 公开提示词站点，229 页全量抓取 |
| PlevanTem/awesome-game-prompt | 31 | 中文游戏美术提示词 28 条 + 工作流 |
| ndragun92/gamedev-craft | 28 | 游戏开发 skills + 审计/导演方法论 |
| 掘金 juejin.cn | 14 |  |
| Cryptopiy/Vecta-Sonnet-5.5-vs-Opus-5.5-AI-Games | 2 |  |
| sumitaich1998/ai-game-engine | 2 |  |
| nexu-io/opengame | 2 | OpenGame 平台 agent skills（含原创重制 IP 合规流程） |
| charlesbalcony/vibe-code-games-companion | 2 |  |

## 不可达通道（已实测）

| 通道 | 原因 |
|---|---|
| Reddit（r/LocalLLaMA 等） | 当前出口不可达（HTTP 000） |
| x.com | 当前出口不可达；原文 URL 由聚合器保留，未据此判定失效 |
| tripo3d.ai | 当前出口不可达；同上 |
| 知乎 | HTTP 403 反爬 |
| 微信公众号（搜狗） | 返回 0 字节 |
| grep.app | HTTP 429 限流 |
| HuggingFace | 当前出口不可达 |
| cookbook.openai.com/examples | HTTP 403（GitHub raw 通道可达） |
| GitHub REST API（tree/blob） | 匿名 60 次/小时配额；改用 codeload / git clone / raw 绕过 |
| 掘金图片 CDN（curl） | HTTP 403；改用 Playwright 元素截图绕过 |
| codeload tarball（大仓库） | 偶发 gzip 截断；改用断点续传或 git clone |

## 排除的来源（证伪 / 不相关）

| 来源 | 原因 |
|---|---|
| gamevibe.us（205 条记录） | API 仅含游戏元数据描述，无可提取的提示词正文 |
| anshuldhawan.com GTA-like 文章 | base/camera/movement/pursuit/event 分层方法论，非可复制提示词原文 |
| SuboptimalEng/gamedex | 纯 Three.js 代码集合，无提示词、无直接 GTA 类项目 |
| nexu-io/opengame 主体 | 营销素材生成模板与开发者协作指南，非 GTA 开放世界提示词 |
| aippt.cn | PPT 工具站，与游戏提示词无关 |
| AllSpark-Research/GameAtlas | 3D 资产评测集（91 任务），agent 系统提示词在 HF dataset，本机不可达，不得冒充 |
| ironvale / starter-pack / guizang 等 agent skill | 已作为 agent-skill 层收录，非用户提示词 |

## T1 全部条目

| tier | 形态 | 模型 | 字节 | 标题 | 来源 |
|---|---|---|---:|---|---|
| T1 | prompt | 未指明 | 12376 | Build “Jelly Villa”, an interactive miniature tropical paradise on a c | https://astra3d.app/prompts/jelly-villa |
| T1 | prompt | 未指明 | 1068 | Build a complete, polished open-world driving sandbox in a browser. | https://astra3d.app/prompts/low-poly-open-world-driving-sandbox-game |
| T1 | prompt | GPT-6.3 Astra | 885 | SHUTO / EDENFALL · 第1轮（GPT-6.3 Astra 公开提示词） | https://x.com/TokenGremlin/status/2132063169350615307 |
| T1 | prompt | GPT-6.3 Astra | 310 | Vice City驾驶 · 第6步（GPT-6.3 Astra 公开提示词） | https://x.com/EvoLinkAi/status/2131749181270159557 |
| T1 | prompt | GPT-6.3 Astra | 567 | Eat Everything · 作者压缩改写的复用模板（GPT-6.3 Astra 公开提示词） | https://github.com/momozi1996/awesome-gpt-6.3-astra-games/blob/main/02-GPT-6.3-Astra-%E6%8F%90%E |
| T1 | prompt | GPT-6.3 Astra | 1795 | AFTER US指南 · AFTER US主提示词（GPT-6.3 Astra 公开提示词） | https://github.com/momozi1996/awesome-gpt-6.3-astra-games/blob/main/02-GPT-6.3-Astra-%E6%8F%90%E |
| T1 | prompt | GPT-6 Astra | 9539 | GPT-6 ASTRA ONE-SHOTTED THIS ROBOT GAME | https://github.com/BeatAPI/awesome-ai-games/blob/main/prompts/astra-gpt-6-astra-one-shotted-this |
| T1 | prompt | GPT-6 Astra | 168 | someone built this entire 3D city scene in Unity with one prompt to GP | https://github.com/BeatAPI/awesome-ai-games/blob/main/prompts/astra-someone-built-this-entire-3d |
| T1 | prompt | Claude Opus 5.5 | 13105 | Interactive scene · @froessell · 562325 | https://github.com/BeatAPI/awesome-ai-games/blob/main/prompts/claude-opus-5-5-210378941532356232 |
| T1 | prompt | Claude Fable 5.2 | 473 | Market Order | https://github.com/BeatAPI/awesome-ai-games/blob/main/prompts/fable52-market-order.md |
| T1 | prompt | Claude Fable 5.2 | 492 | Midnight Grid | https://github.com/BeatAPI/awesome-ai-games/blob/main/prompts/fable52-midnight-grid.md |
| T1 | prompt | Claude Fable 5.2 | 484 | PaletteRider — cycle through famous paintings | https://github.com/BeatAPI/awesome-ai-games/blob/main/prompts/fable52-paletterider-cycle-through |
| T1 | prompt | Claude Fable 5.2 | 398 | VICE '86: open-world driving in a neon 1986 Miami | https://github.com/BeatAPI/awesome-ai-games/blob/main/prompts/fable52-vice-86-open-world-driving |
| T1 | prompt | GPT-6.2 Astra | 1175 | Playable open world game prototype | https://github.com/BeatAPI/awesome-ai-games/blob/main/prompts/gpt-6-2-astra-2122797438326943962. |
| T1 | agent-skill | Claude Code / Codex（agent skill） | 4969 | running-headless-godot | https://github.com/abagames/agentic-gamedev-skills/blob/main/plugins/godot-mini-game-builder/ski |
| T1 | agent-skill | Claude Code / Codex（agent skill） | 26014 | Analytics Engineer | https://github.com/bindaksu/gamedev-skills/blob/master/skills/gamedev-analytics-engineer/SKILL.m |
| T1 | agent-skill | Claude Code / Codex（agent skill） | 19083 | Game Feel Designer | https://github.com/bindaksu/gamedev-skills/blob/master/skills/gamedev-game-feel-designer/SKILL.m |
| T1 | agent-skill | Claude Code / Codex（agent skill） | 19766 | Level Layout Designer | https://github.com/bindaksu/gamedev-skills/blob/master/skills/gamedev-level-layout-designer/SKIL |
| T1 | agent-skill | Claude Code / Codex（agent skill） | 5222 | Procedural Architecture（three.js 图形 skill） | https://github.com/scottstts/Threejs-Awesome-Graphics-Agent-Skills/blob/main/skills/threejs-proc |
| T1 | agent-skill | Claude Code / Codex（agent skill） | 3744 | Shadow Systems（three.js 图形 skill） | https://github.com/scottstts/Threejs-Awesome-Graphics-Agent-Skills/blob/main/skills/threejs-shad |
| T1 | prompt | Claude Opus 5.5 | 7548 | AI orb UI motion for Claude Code — Opus 5.5 | https://www.tripo3d.ai/3d-prompts/claude-opus-5-5-2104162483888062945 |
| T1 | prompt | GPT-6 Astra | 6372 | AKARI: Nagoya Rooftop Flame Relay | https://www.tripo3d.ai/3d-prompts/akari-nagoya-rooftop-flame-relay |
| T1 | prompt | GPT-6 Astra | 219 | Asset-driven explorable Unity city | https://www.tripo3d.ai/3d-prompts/asset-driven-explorable-unity-city-2095597640587374887 |
| T1 | prompt | GPT-6 Astra | 10556 | Battle City 3D: Endless Tank Defense | https://www.tripo3d.ai/3d-prompts/battle-city-3d |
| T1 | prompt | GPT-6 Astra | 7127 | Bubble Bay: 3D Water Balloon Battle | https://www.tripo3d.ai/3d-prompts/bubble-bay |
| T1 | prompt | GPT-6 Astra | 242 | Build a Unity City from an Existing Asset Pack | https://www.tripo3d.ai/3d-prompts/gpt-6-astra-2095987508475834641 |
| T1 | prompt | Claude Fable 5.1 | 186 | City from an equirectangular panorama | https://www.tripo3d.ai/3d-prompts/city-from-an-equirectangular-panorama-2095159781883597031 |
| T1 | prompt | Claude Opus 5.5 | 4921 | Freely walkable 3D anime-style cherry blossom town | https://www.tripo3d.ai/3d-prompts/claude-opus-5-5-2103480081809346597 |
| T1 | prompt | Claude Opus 5.5 | 8223 | Interactive 3D Japanese Cherry Blossom Valley Web Experience | https://www.tripo3d.ai/3d-prompts/claude-opus-5-5-2102565403109085669 |
| T1 | prompt | GPT-6 Astra | 9381 | Interactive Robot Pet on a Workbench | https://www.tripo3d.ai/3d-prompts/gpt-6-astra-2097004192627933279 |
| T1 | prompt | GPT-6 Astra | 7160 | Jelly Jungle: 3D Platformer | https://www.tripo3d.ai/3d-prompts/jelly-jungle-3d-browser-game-2081024333120733188 |
| T1 | prompt | GPT-6 Astra | 11069 | Monster Block — 45 Seconds to Wreck the City | https://www.tripo3d.ai/3d-prompts/monster-block |
| T1 | prompt | GPT-6 Astra | 172 | OX Vice Drive open-city racer | https://www.tripo3d.ai/3d-prompts/ox-vice-drive-open-city-racer-2096206082712768897 |
| T1 | prompt | GPT-6 Astra | 1115 | Playable 3D browser shore-district slice | https://www.tripo3d.ai/3d-prompts/gpt-6-astra-2099172061092381027 |
| T1 | prompt | GPT-6 Astra | 2668 | Spline Rush procedural browser racing game | https://www.tripo3d.ai/3d-prompts/gpt-6-astra-2102150615635816866 |
| T1 | prompt | GPT-6 Astra | 260 | Street-by-street Manhattan in Unreal Engine | https://www.tripo3d.ai/3d-prompts/street-by-street-manhattan-in-unreal-engine-209560973484592752 |
| T1 | prompt | Claude Opus 5 | 7671 | Tripo 3D Promo Film Made with Claude Opus 5 | https://www.tripo3d.ai/3d-prompts/tripo-claude-opus-5-5-paper-cut-3d-short |
| T1 | prompt | GPT-6 Astra | 6304 | Wright Flyer Through a Japanese Forest | https://www.tripo3d.ai/3d-prompts/wright-flyer-through-a-japanese-forest-2096467585785286808 |
| T1 | prompt | Claude Opus 5.5 / Claude Sonnet 5.5（同提示词两版对比） | 9057 | Prompt — Mini Open World（Vecta 3 同题提示词原文） | https://github.com/Cryptopiy/Vecta-Sonnet-5.5-vs-Opus-5.5-AI-Games/blob/HEAD/prompts/01_mini_ope |
| T1 | prompt | cursor-agent CLI（系统提示词由项目自带，可接 Claude / GPT） | 40833 | VICE — in-game AI Game Master 系统提示词（逐字） | https://github.com/sumitaich1998/ai-game-engine/blob/HEAD/AGENT_PROTOCOL.md |
| T1 | prompt | cursor-agent CLI（每 NPC 每次 tick 一次调用） | 2369 | VICE — 单个 NPC 脑系统提示词（逐字，含人格/记忆契约） | https://github.com/sumitaich1998/ai-game-engine/blob/HEAD/AGENT_PROTOCOL.md |

> 正文本体存于 `catalog/gta_prompt_pool.json.gz`（单一事实来源），台账只存元数据与预览。取全文：
>
> ```bash
> python3 tools/build_gta_prompt_ledger.py --list --tier T1
> python3 tools/build_gta_prompt_ledger.py --show <id>
> ```
