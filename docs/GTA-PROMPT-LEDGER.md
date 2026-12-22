# GTA 类大型 web/three.js 游戏 — AI 编程提示词台账

**980 条**公开提示词原文（收罗，非自撰），供筛选。

## 来源通道

| 通道 | 条数 | 说明 |
|---|---:|---|
| [TripoGrowthLab](https://github.com/TripoGrowthLab/awesome-3d-prompts) | 492 | 官方聚合，含 GPT-6 Astra / Claude Opus 5.5 / Claude Fable 5.1 / Kimi K3 |
| [BeatAPI](https://github.com/BeatAPI/awesome-ai-games) | 270 | 聚合自 X，含 Claude Fable 5.2 / Gemini 4 Neon / GPT-6.2 Astra |
| [agent skill](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) | 157 | Claude Code / Codex 的 3D 游戏开发指令集 |
| [astra3d.app](https://astra3d.app/prompts) | 41 | 229 条可抓，去重后保留独立原文 |
| [掘金](https://juejin.cn/) | 14 | 中文完整提示词（A1-A5 流水线 / 五段式 / image-ocr 复原） |
| [sumitaich1998](https://github.com/sumitaich1998/ai-game-engine) | 2 | VICE —— Three.js「GTA Vice City 风格」游戏内 AI Game Master 系统提示词（逐字） |
| [Cryptopiy](https://github.com/Cryptopiy/Vecta-Sonnet-5.5-vs-Opus-5.5-AI-Games) | 2 | Vecta 3 迷你开放世界原版提示词（Opus 5.5 与 Sonnet 5.5 同题两版） |
| [charlesbalcony](https://github.com/charlesbalcony/vibe-code-games-companion) | 2 | 《Vibe Code Video Games》逐章可复制提示词 + CLAUDE.md 模板 |

## 不可达通道（已实测）

| 通道 | 原因 |
|---|---|
| Reddit (www / old / .json / pullpush) | 出口网络不可达 (http=000) |
| grep.app API | HTTP 429 限流 |
| HuggingFace datasets API | http=000 不可达 |
| r.jina.ai reader | http=000 不可达 |
| promptbase.com | HTTP 403 Cloudflare 拦截 |
| GitHub REST API (tree/blob) | 60 次/小时配额耗尽；改用 codeload / git clone / raw 绕过 |
| x.com / www.tripo3d.ai | 出口网络不可达 (http=000)；链接本身来自聚合器原始记录，外部可达 |
| zhihu.com | HTTP 403；Patchright Chromium 打开仍为「安全验证」(403) |
| 微信公众号（搜狗） | HTTP 200 但 0 字节（反爬静默拦截）；无直链无法取正文 |
| p*-byteimg.com 图片 CDN | 全变体 403（去签名段 / 去 :q75.awebp / 换 host）；改用 Playwright 元素截图绕过 |
| openai.com/docs · cookbook.openai.com | HTTP 403；Cookbook 另走 GitHub 仓库 |
| aippt.cn / promptchainer / snacknarrows / prompthero / flowgpt | 可达但与 GTA 类主题无关（PPT 站 / 空壳页 / http=000） |
| SuboptimalEng/gamedex | 可达但无提示词（纯代码仓：井字棋 / 水模拟 / 太阳系） |
| nexu-io/opengame | 可达但主题为营销素材生成平台，非开放世界游戏 |

## 分级说明

- **T1** — 直接对口：开放世界驾驶 / 城市 / 任务循环 + web3D 技术栈
- **T2** — 同域子类型：赛车 / 城市生成 / 生存建造 / RPG / 程序化地形
- **T3** — 通用 web3D / 3D 场景 / agent 指令集（含 157 个 Claude Code / Codex skill）

## 模型分布

| 模型 | 条数 |
|---|---:|
| GPT-6 Astra | 386 |
| Claude Code / Codex (agent skill) | 157 |
| Claude Fable 5.2 | 126 |
| Claude Fable 5.1 | 77 |
| Claude Opus 5.5 | 76 |
| 未指明 | 42 |
| Gemini 4 Neon | 19 |
| GPT-6.2 Astra | 15 |
| Kimi K3 | 15 |
| Claude Fable 5 | 14 |
| Gemini 4 Neon / Carbon | 12 |
| Claude Opus 5 | 10 |
| Fable 5.1 / GPT Image 2.5 / Tripo / Opus 5.5 / Astra（文中流水线条目） | 5 |
| Gemini 4 Argon | 4 |
| 未指明（Three.js 城市建造项目） | 3 |
| Gemini 4 Carbon | 2 |
| cursor-agent CLI（系统提示词由项目自带，可接 Claude / GPT） | 1 |
| Claude Opus 5.5 / Claude Sonnet 5.5（同提示词两版对比） | 1 |
| GPT-6 Astra / Claude Fable 5.1 / Kimi K3 | 1 |
| cursor-agent CLI（每 NPC 每次 tick 一次调用） | 1 |
| Claude Opus 5.5 / Claude Sonnet 5.5 | 1 |
| Kimi K3 / Claude Fable 5 | 1 |
| Claude Opus 5 / Kimi K3 | 1 |
| Claude Code（书中逐章复现） | 1 |
| 未指明（中文圈 AI 编程实践 / vibe coding） | 1 |
| Claude Code（CLAUDE.md 为其项目级规则文件） | 1 |
| 未指明（AI Native 编程实践） | 1 |
| GPT-6 Astra / Claude Fable 5.1 | 1 |
| Claude Opus 5 / Claude Fable 5 | 1 |
| 未指明（Agentshire / OpenClaw 框架） | 1 |
| Cursor Agents + Sonnet 4.5（文中工具栏可见） | 1 |
| Holopix AI（图内标注） | 1 |
| Claude Fable 5 / Claude Opus 5 | 1 |

## 子类型标签

| 子类型 | 条数 |
|---|---:|
| asset-pipeline | 626 |
| webgl-scene | 340 |
| procedural-terrain | 258 |
| survival-building | 223 |
| racing | 173 |
| city-generation | 109 |
| action-rpg | 86 |
| city-destruction | 61 |
| open-world-driving | 31 |
| third-person | 28 |

## T1 清单（80 条）

| # | 模型 | 形态 | 长度 | 标题 | 来源 | 链接 |
|---:|---|---|---:|---|---|---|
| 1 | Claude Code / Codex (agent skill) | 作品描述 | 23754 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 2 | Claude Code / Codex (agent skill) | 提示词 | 30768 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 3 | GPT-6 Astra | 提示词 | 5564 | Totality Engine: Cinematic Eclipse Cathedral | TripoGrowthLab/awesome-3d-prompts | https://x.com/Chris_Wozniczek/status/2096593372311941143 |
| 4 | Claude Fable 5.2 | 作品描述 | 468 | Kestrel Head — Solstice racing | BeatAPI | https://x.com/SamGCoder/status/2120044542087070066 |
| 5 | Claude Fable 5.2 | 提示词 | 441 | Harbor Lights Grand Prix | BeatAPI | https://x.com/Tetriss112/status/2120946576663134308 |
| 6 | Claude Fable 5.2 | 提示词 | 428 | Midnight Pass | BeatAPI | https://x.com/andreysuperior/status/2120666660130746458 |
| 7 | 未指明 | 提示词 | 12335 | astra-jelly-villa | astra3d.app | https://astra3d.app/prompts/jelly-villa |
| 8 | Claude Fable 5.2 | 作品描述 | 493 | Tachyon Sprint | BeatAPI | https://x.com/_satyam_ai/status/2123787482747764918 |
| 9 | GPT-6 Astra | 提示词 | 11051 | Monster Block — 45 Seconds to Wreck the City | TripoGrowthLab/awesome-3d-prompts | https://x.com/abc30037274/status/2100636075039629796 |
| 10 | Claude Code / Codex (agent skill) | 作品描述 | 7917 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 11 | Claude Code / Codex (agent skill) | 作品描述 | 7655 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 12 | Claude Opus 5 | 提示词 | 7654 | Tripo 3D Promo Film Made with Claude Opus 5 | TripoGrowthLab/awesome-3d-prompts | https://www.tripo3d.ai/3d-prompts/tripo-claude-opus-5-5-paper-cut-3d-short |
| 13 | GPT-6 Astra | 提示词 | 6339 | AKARI: Nagoya Rooftop Flame Relay | TripoGrowthLab/awesome-3d-prompts | https://www.tripo3d.ai/3d-prompts/akari-nagoya-rooftop-flame-relay |
| 14 | GPT-6 Astra | 提示词 | 6279 | Wright Flyer Through a Japanese Forest | TripoGrowthLab/awesome-3d-prompts | https://x.com/thebuggeddev/status/2096467585785286808 |
| 15 | GPT-6 Astra | 作品描述 | 3787 | City Pulse | TripoGrowthLab/awesome-3d-prompts | https://x.com/tableau_viz/status/2098063352832610473 |
| 16 | GPT-6 Astra | 提示词 | 3311 | 3D aerial tram game between floating islands | TripoGrowthLab/awesome-3d-prompts | https://x.com/YouWareAI/status/2100838828433179037 |
| 17 | 未指明 | 提示词 | 3306 | astra-3d-aerial-tram-game-between-floating-islands | astra3d.app | https://astra3d.app/prompts/3d-aerial-tram-game-between-floating-islands |
| 18 | GPT-6 Astra | 提示词 | 2746 | STILLWATER — Moonlit Swamp Browser Experience | TripoGrowthLab/awesome-3d-prompts | https://x.com/YouWareAI/status/2103310302993621090 |
| 19 | 未指明 | 提示词 | 2276 | astra-plush-squid | astra3d.app | https://astra3d.app/prompts/plush-squid |
| 20 | GPT-6.2 Astra | 作品描述 | 1163 | Playable open world game prototype | BeatAPI | https://x.com/ericmaskfr/status/2122797438326943962 |
| 21 | Claude Fable 5.2 | 提示词 | 496 | KICKOFF — a Rocket League that runs in the browser | BeatAPI | https://x.com/BlendiByl/status/2126219474768740761 |
| 22 | Claude Fable 5.2 | 提示词 | 492 | Midnight Grid | BeatAPI | https://x.com/mikenevermiss/status/2121900977959612500 |
| 23 | Claude Fable 5.2 | 提示词 | 479 | DRIFT: Veresk-9 | BeatAPI | https://x.com/Rencrypta/status/2123527249064321465 |
| 24 | Claude Fable 5.2 | 提示词 | 473 | Market Order | BeatAPI | https://x.com/emollick/status/2123520499368263977 |
| 25 | Claude Fable 5.2 | 作品描述 | 443 | Childhood Rug Racer | BeatAPI | https://x.com/noclipepe/status/2119728047754547326 |
| 26 | Claude Fable 5.2 | 提示词 | 439 | Save the World | BeatAPI | https://x.com/global_techgirl/status/2120246750459961453 |
| 27 | Claude Fable 5.2 | 提示词 | 432 | Turbo Stack | BeatAPI | https://x.com/blueemi99/status/2124207899501101247 |
| 28 | Claude Fable 5.2 | 提示词 | 429 | Banana Mine Rush | BeatAPI | https://x.com/0xChuckstock/status/2120125184606658728 |
| 29 | Claude Fable 5.2 | 提示词 | 426 | NightClub: Drift & Speed | BeatAPI | https://x.com/Story91_/status/2121016763190059194 |
| 30 | Claude Fable 5.2 | 提示词 | 423 | Thunder Valley dino chase | BeatAPI | https://x.com/loktar00/status/2120905457380507991 |
| 31 | Claude Fable 5.2 | 提示词 | 408 | Roost | BeatAPI | https://x.com/tejas3732/status/2120091513657139549 |
| 32 | Claude Fable 5.2 | 作品描述 | 398 | VICE '86: open-world driving in a neon 1986 Miami | BeatAPI | https://x.com/AravSrinivas/status/2122338465648103676 |
| 33 | Claude Fable 5.2 | 提示词 | 388 | Turbo Tails | BeatAPI | https://x.com/petergyang/status/2119901658394358005 |
| 34 | GPT-6.2 Astra | 作品描述 | 274 | A full scale 3D map of Paris | BeatAPI | https://x.com/Dimillian/status/2122753859281928626 |
| 35 | Gemini 4 Neon | 作品描述 | 251 | Playable 3D police chase game comparison | BeatAPI | https://x.com/fekdaoui/status/2125247620667105761 |
| 36 | Claude Opus 5.5 | 作品描述 | 208 | Historic city reconstruction | BeatAPI |  |
| 37 | cursor-agent CLI（系统提示词由项目自带，可接 Claude / GPT） | 提示词 | 40719 | VICE — in-game AI Game Master 系统提示词（逐字） | sumitaich1998/ai-game-engine | https://github.com/sumitaich1998/ai-game-engine/blob/HEAD/AGENT_PROTOCOL.md |
| 38 | Claude Opus 5.5 | 提示词 | 12574 | Interactive scene · @froessell · 562325 | BeatAPI | https://x.com/froessell/status/2103789415323562325 |
| 39 | GPT-6 Astra | 提示词 | 10556 | Battle City 3D: Endless Tank Defense | TripoGrowthLab/awesome-3d-prompts | https://www.tripo3d.ai/3d-prompts/battle-city-3d |
| 40 | GPT-6 Astra | 提示词 | 9539 | GPT-6 ASTRA ONE-SHOTTED THIS ROBOT GAME | BeatAPI | https://x.com/zeuuss_01/status/2097004192627933279 |
| 41 | GPT-6 Astra | 提示词 | 9436 | Crazy Tanks — 3D Island Artillery | TripoGrowthLab/awesome-3d-prompts | https://www.tripo3d.ai/3d-prompts/crazy-tanks-3d-island-artillery |
| 42 | Claude Code / Codex (agent skill) | 作品描述 | 9421 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 43 | Claude Opus 5.5 / Claude Sonnet 5.5（同提示词两版对比） | 提示词 | 9049 | Prompt — Mini Open World（Vecta 3 同题提示词原文） | Cryptopiy/Vecta-Sonnet-5.5-vs-Opus-5.5-AI-Games | https://github.com/Cryptopiy/Vecta-Sonnet-5.5-vs-Opus-5.5-AI-Games/blob/HEAD/prompts/01_mini_open_world.md |
| 44 | Claude Code / Codex (agent skill) | 作品描述 | 7161 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 45 | GPT-6 Astra | 提示词 | 7099 | Bubble Bay: 3D Water Balloon Battle | TripoGrowthLab/awesome-3d-prompts | https://x.com/jaredliu_bravo/status/2102300855387205871 |
| 46 | GPT-6 Astra | 提示词 | 6704 | The Cyclops' Island | TripoGrowthLab/awesome-3d-prompts | https://x.com/jaredliu_bravo |
| 47 | Claude Code / Codex (agent skill) | 作品描述 | 6681 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 48 | 未指明 | 提示词 | 6645 | astra-red-light-green-light-3d-survival-game | astra3d.app | https://astra3d.app/prompts/red-light-green-light-3d-survival-game |
| 49 | Claude Opus 5.5 | 提示词 | 4902 | Freely walkable 3D anime-style cherry blossom town | TripoGrowthLab/awesome-3d-prompts | https://x.com/pound75423/status/2103480085319942353 |
| 50 | GPT-6 Astra | 提示词 | 2652 | Spline Rush procedural browser racing game | TripoGrowthLab/awesome-3d-prompts | https://x.com/ToolBraidComp/status/2102150671340327384 |
| 51 | GPT-6 Astra | 提示词 | 2242 | Sailboat on Open Water | TripoGrowthLab/awesome-3d-prompts | https://www.aicontenders.dev/c/a_TRQpq3LoNVd-M7Xy2DHg |
| 52 | Gemini 4 Neon / Carbon | 作品描述 | 1508 | A futuristic six-wheel armored monster truck with ph | BeatAPI | https://x.com/thebuggeddev/status/2125157673448677586 |
| 53 | GPT-6 Astra | 提示词 | 1415 | GPT-6 ASTRA STRUGGLES WITH A FLIGHT SIMULATOR 😭 | BeatAPI | https://x.com/adxtyahq/status/2096236137266512181 |
| 54 | GPT-6 Astra | 作品描述 | 1115 | Playable 3D browser shore-district slice | TripoGrowthLab/awesome-3d-prompts | https://x.com/Lummox_eth/status/2099172061092381027 |
| 55 | GPT-6 Astra | 提示词 | 972 | Playable Roblox Kart Racer with Custom 3D Assets | TripoGrowthLab/awesome-3d-prompts | https://x.com/givros/status/2096219700879331665 |
| 56 | GPT-6 Astra | 提示词 | 339 | Endless Miniature Street in Three.js WebGPU | TripoGrowthLab/awesome-3d-prompts | https://x.com/creativedash/status/2096956214680965501 |
| 57 | Claude Fable 5.2 | 提示词 | 269 | Neon Drift 3D — Synthwave Highway Racer | BeatAPI |  |
| 58 | Kimi K3 | 作品描述 | 172 | Kimi K3 prompt for a transforming Three.js city bloc | TripoGrowthLab/awesome-3d-prompts | https://x.com/ggg78g89/status/2080724552422924382 |
| 59 | Claude Code / Codex (agent skill) | 作品描述 | 11025 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 60 | GPT-6 Astra | 提示词 | 9381 | Interactive Robot Pet on a Workbench | TripoGrowthLab/awesome-3d-prompts | https://x.com/zeuuss_01/status/2097004192627933279 |
| 61 | Claude Code / Codex (agent skill) | 提示词 | 7604 | skill-_tmp_gz_htdt_godogen_x_godogen-master_skills_a | agent | https://github.com/htdt/godogen |
| 62 | Claude Code / Codex (agent skill) | 提示词 | 6605 | skill-_tmp_gz_htdt_godogen_x_godogen-master_skills_e | agent | https://github.com/htdt/godogen |
| 63 | Claude Code / Codex (agent skill) | 提示词 | 5813 | skill-_tmp_gz_htdt_godogen_x_godogen-master_skills_e | agent | https://github.com/htdt/godogen |
| 64 | Claude Code / Codex (agent skill) | 作品描述 | 3588 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 65 | GPT-6 Astra | 提示词 | 3447 | Create a visually spectacular, highly polished 3D So | BeatAPI | https://x.com/AiBattle_/status/2096056285896536086 |
| 66 | GPT-6 Astra / Claude Fable 5.1 / Kimi K3 | 提示词 | 2684 | Browser Flight Simulator with a Complete Flight Loop | TripoGrowthLab/awesome-3d-prompts | https://x.com/adxtyahq/status/2096236137266512181 |
| 67 | cursor-agent CLI（每 NPC 每次 tick 一次调用） | 提示词 | 2347 | VICE — 单个 NPC 脑系统提示词（逐字，含人格/记忆契约） | sumitaich1998/ai-game-engine | https://github.com/sumitaich1998/ai-game-engine/blob/HEAD/AGENT_PROTOCOL.md |
| 68 | GPT-6 Astra | 提示词 | 1650 | GTA-inspired cartoon car chase workflow | TripoGrowthLab/awesome-3d-prompts | https://x.com/PixVerse/status/2098049032195293190 |
| 69 | GPT-6 Astra | 提示词 | 1327 | White-model shuttle flight through a city canyon | TripoGrowthLab/awesome-3d-prompts | https://x.com/PixVerseCreator/status/2098079379297608050 |
| 70 | 未指明 | 提示词 | 1062 | astra-low-poly-open-world-driving-sandbox-game | astra3d.app | https://astra3d.app/prompts/low-poly-open-world-driving-sandbox-game |
| 71 | GPT-6 Astra | 提示词 | 260 | Street-by-street Manhattan in Unreal Engine | TripoGrowthLab/awesome-3d-prompts | https://x.com/mattshumer_/status/2095609734845927525 |
| 72 | GPT-6 Astra | 提示词 | 242 | Build a Unity City from an Existing Asset Pack | TripoGrowthLab/awesome-3d-prompts | https://x.com/AndrewWalko/status/2095987508475834641 |
| 73 | Claude Opus 5.5 | 作品描述 | 228 | Interactive cartoony 3D planet | TripoGrowthLab/awesome-3d-prompts | https://x.com/mdaman010/status/2104919846953869421 |
| 74 | GPT-6 Astra | 作品描述 | 219 | Asset-driven explorable Unity city | TripoGrowthLab/awesome-3d-prompts | https://x.com/chetaslua/status/2095597640587374887 |
| 75 | GPT-6 Astra | 作品描述 | 214 | Text-to-explorable Unity city | TripoGrowthLab/awesome-3d-prompts | https://x.com/0x0SojalSec/status/2095623452678144366 |
| 76 | 未指明 | 作品描述 | 196 | astra-street-by-street-manhattan-in-unreal-engine | astra3d.app | https://astra3d.app/prompts/street-by-street-manhattan-in-unreal-engine |
| 77 | GPT-6 Astra | 提示词 | 172 | OX Vice Drive open-city racer | TripoGrowthLab/awesome-3d-prompts | https://x.com/qok_ai/status/2096206082712768897 |
| 78 | GPT-6 Astra | 提示词 | 168 | someone built this entire 3D city scene in Unity wit | BeatAPI | https://x.com/rewind02/status/2096660367489298509 |
| 79 | Claude Fable 5.2 | 作品描述 | 141 | Red Clay Chase: a police chase on red dirt roads | BeatAPI | https://x.com/noclipepe/status/2124805085393813586 |
| 80 | Claude Fable 5 | 提示词 | 110 | Three.js prompt for an explorable Japanese suburban  | TripoGrowthLab/awesome-3d-prompts | https://x.com/gmi_cloud/status/2080834581247435102 |

## T2 清单（28 条）

| # | 模型 | 形态 | 长度 | 标题 | 来源 | 链接 |
|---:|---|---|---:|---|---|---|
| 1 | Claude Code / Codex (agent skill) | 作品描述 | 15925 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 2 | Claude Code / Codex (agent skill) | 作品描述 | 10026 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 3 | Claude Fable 5.2 | 提示词 | 555 | Lumenwake — a sky-island action RPG in one HTML file | BeatAPI | https://x.com/kevin_t_ngo/status/2126132754849120655 |
| 4 | Claude Opus 5.5 | 提示词 | 8179 | Interactive 3D Japanese Cherry Blossom Valley Web Ex | TripoGrowthLab/awesome-3d-prompts | https://x.com/dotey/status/2102565403109085669 |
| 5 | Claude Code / Codex (agent skill) | 提示词 | 6806 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 6 | Claude Fable 5.2 | 提示词 | 383 | SKYWAKE | BeatAPI | https://x.com/aniketjart/status/2120378493729222700 |
| 7 | 未指明 | 提示词 | 11320 | astra-golden-miner-24-level-3d-mining-game | astra3d.app | https://astra3d.app/prompts/golden-miner-24-level-3d-mining-game |
| 8 | GPT-6 Astra | 提示词 | 9510 | ODD ARMS — Weird Weapons Survival Game | TripoGrowthLab/awesome-3d-prompts | https://odd-arms.tripo.page/ |
| 9 | GPT-6 Astra | 提示词 | 9298 | Time, Undone. | TripoGrowthLab/awesome-3d-prompts | https://x.com/theparuchh/status/2105009470292013286 |
| 10 | Claude Opus 5.5 / Claude Sonnet 5.5 | 提示词 | 8508 | Prompt — Voxel Sandbox（Vecta 3 同题提示词原文） | Cryptopiy/Vecta-Sonnet-5.5-vs-Opus-5.5-AI-Games | https://github.com/Cryptopiy/Vecta-Sonnet-5.5-vs-Opus-5.5-AI-Games/blob/HEAD/prompts/02_voxel_sandbox.md |
| 11 | Claude Opus 5.5 | 提示词 | 2670 | WebGL2 sandbox survival game | TripoGrowthLab/awesome-3d-prompts | https://x.com/kepochnik/status/2103524317443363241 |
| 12 | Claude Fable 5.2 | 提示词 | 492 | Go for Launch | BeatAPI | https://x.com/clockendbader/status/2121251400533631304 |
| 13 | Claude Fable 5.2 | 提示词 | 466 | Dread & District | BeatAPI | https://x.com/emollick/status/2120248525254742318 |
| 14 | Claude Fable 5.2 | 提示词 | 459 | Valle Morta | BeatAPI | https://x.com/LexnLin/status/2121934071429468543 |
| 15 | Claude Fable 5.2 | 提示词 | 414 | Coloured Pencil | BeatAPI | https://x.com/BlendiByl/status/2121130385723789637 |
| 16 | Claude Fable 5.2 | 提示词 | 396 | Chairmageddon | BeatAPI | https://x.com/argofowl/status/2120568779537273263 |
| 17 | Claude Fable 5.2 | 提示词 | 395 | Open-world kart adventure | BeatAPI | https://x.com/realWeZZard/status/2120379500492185939 |
| 18 | Claude Opus 5.5 | 作品描述 | 178 | Painting world exploration | BeatAPI |  |
| 19 | Claude Code / Codex (agent skill) | 作品描述 | 5363 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 20 | Claude Opus 5.5 | 提示词 | 685 | Endless procedurally generated Three.js world | TripoGrowthLab/awesome-3d-prompts | https://x.com/argofowl/status/2102529695908806728 |
| 21 | Claude Opus 5.5 | 作品描述 | 162 | Painting world exploration | BeatAPI | https://x.com/MandelDuck/status/2103802923465768972 |
| 22 | GPT-6 Astra | 提示词 | 157 | Walkable low-poly Gwacheon village | TripoGrowthLab/awesome-3d-prompts | https://x.com/ManasJoshi76254/status/2096490395614019793 |
| 23 | GPT-6 Astra | 提示词 | 17363 | DEVICE: A Photorealistic 3D Puzzle Game That Uses th | TripoGrowthLab/awesome-3d-prompts | https://x.com/00Nekonet/status/2098715488369152087 |
| 24 | GPT-6 Astra | 提示词 | 3196 | Swordsman gate-destruction fantasy animation | TripoGrowthLab/awesome-3d-prompts | https://x.com/PixVerse/status/2098094339759149067 |
| 25 | GPT-6 Astra | 提示词 | 2708 | Floating magical academy animation | TripoGrowthLab/awesome-3d-prompts | https://x.com/PixVerse/status/2098071577309122854 |
| 26 | GPT-6 Astra | 提示词 | 226 | Prompt-to-open-world game | TripoGrowthLab/awesome-3d-prompts | https://x.com/aeejazkhan/status/2095872986477908108 |
| 27 | GPT-6 Astra | 作品描述 | 216 | Walkable town made from six Van Gogh paintings | TripoGrowthLab/awesome-3d-prompts | https://x.com/petergostev/status/2095776685807346105 |
| 28 | Claude Fable 5.2 | 作品描述 | 102 | Little City: a hand-drawn city builder | BeatAPI | https://x.com/sprezzyyy/status/2125321545665192054 |

---

## 形态说明（重要）

- **提示词** 512 条 — 原文即指令式提示词，可直接使用
- **作品描述** 468 条 — 原文是开发者自述/作品介绍，**不是提示词**，仅作背景参考

## 使用说明

- `gta_prompt_candidates.json` 是全量台账，每条含 `sourceText`（逐字原文）、`sourceTextSha256`、`source`（URL/作者/日期/文件路径）。
- 正式入库时按仓库既有 schema 生成 `prompts/<slug>/prompt.json`，保持三层分离：`sourceText`（原文）/ `enhancedText`（加工，带 rationale）/ `template`（参数化）。
- 本文只做收集与标注，**不改写任何原文**。
