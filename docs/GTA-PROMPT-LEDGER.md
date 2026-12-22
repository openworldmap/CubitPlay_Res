# GTA 类大型 web/three.js 游戏 — AI 编程提示词台账

**940 条**公开提示词原文（收罗，非自撰），供筛选。

## 来源通道

| 通道 | 条数 | 说明 |
|---|---:|---|
| [TripoGrowthLab/awesome-3d-prompts](https://github.com/TripoGrowthLab/awesome-3d-prompts) | 492 | 496 条官方聚合，含 GPT-6 Astra / Claude Opus 5.5 / Claude Fable 5.1 / Kimi K3 |
| [BeatAPI/awesome-ai-games](https://github.com/BeatAPI/awesome-ai-games) | 249 | 278 个 prompts/ 文件，聚合自 X，含 Claude Fable 5.2 / Gemini 4 Neon / GPT-6.2 Astra |
| [agent skill 集合](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) | 157 | Claude Code / Codex 的 3D 游戏开发指令集（含 threejs-* / web-game-playtest / godot-3d-essentials） |
| [astra3d.app](https://astra3d.app/prompts) | 41 | 229 条可抓，去重后保留 41 条独立原文 |
| [掘金 juejin.cn](https://juejin.cn/post/7647052363697831986) | 1 | 中文完整提示词五段式（功能/技术约束/视觉/UI/实现） |

## 不可达通道（已实测）

| 通道 | 原因 |
|---|---|
| Reddit (www / old / .json / pullpush) | 出口网络不可达 (http=000) |
| grep.app API | HTTP 429 限流 |
| HuggingFace datasets API | http=000 不可达 |
| r.jina.ai reader | http=000 不可达 |
| promptbase.com | HTTP 403 Cloudflare 拦截 |
| GitHub REST API (tree/blob) | 60 次/小时配额耗尽；改用 codeload / git clone / raw 绕过 |

## 分级说明

- **T1** — 直接对口：开放世界驾驶 / 城市 / 任务循环 + web3D 技术栈
- **T2** — 同域子类型：赛车 / 城市生成 / 生存建造 / RPG / 程序化地形
- **T3** — 通用 web3D / 3D 场景 / agent 指令集（含 157 个 Claude Code / Codex skill）

## 模型分布

| 模型 | 条数 |
|---|---:|
| GPT-6 Astra | 369 |
| Claude Code / Codex (agent skill) | 157 |
| Claude Fable 5.2 | 125 |
| Claude Fable 5.1 | 77 |
| Claude Opus 5.5 | 76 |
| 未指明 | 41 |
| Gemini 4 Neon | 19 |
| Kimi K3 | 15 |
| GPT-6.2 Astra | 15 |
| Claude Fable 5 | 14 |
| Gemini 4 Neon / Carbon | 11 |
| Claude Opus 5 | 10 |
| Gemini 4 Argon | 2 |
| Gemini 4 Carbon | 2 |
| GPT-6 Astra / Claude Fable 5.1 / Kimi K3 | 1 |
| Kimi K3 / Claude Fable 5 | 1 |
| Claude Opus 5 / Kimi K3 | 1 |
| 未指明（中文圈 AI 编程实践 / vibe coding） | 1 |
| GPT-6 Astra / Claude Fable 5.1 | 1 |
| Claude Opus 5 / Claude Fable 5 | 1 |
| Claude Fable 5 / Claude Opus 5 | 1 |

## 子类型标签

| 子类型 | 条数 |
|---|---:|
| asset-pipeline | 617 |
| webgl-scene | 336 |
| procedural-terrain | 255 |
| survival-building | 216 |
| racing | 169 |
| city-generation | 101 |
| action-rpg | 86 |
| city-destruction | 60 |
| third-person | 27 |
| open-world-driving | 27 |

## T1 清单（73 条）

| # | 模型 | 形态 | 长度 | 标题 | 来源 | 链接 |
|---:|---|---|---:|---|---|---|
| 1 | Claude Code / Codex (agent skill) | 作品描述 | 23754 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 2 | Claude Code / Codex (agent skill) | 提示词 | 30768 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 3 | GPT-6 Astra | 提示词 | 5564 | Totality Engine: Cinematic Eclipse Cathedral | TripoGrowthLab/awesome-3d-prompts | https://x.com/Chris_Wozniczek/status/2096593372311941143 |
| 4 | Claude Fable 5.2 | 作品描述 | 468 | beat-fable52-kestrel-head-solstice-racing | BeatAPI | https://x.com/SamGCoder/status/2120044542087070066 |
| 5 | Claude Fable 5.2 | 提示词 | 441 | beat-fable52-harbor-lights-grand-prix | BeatAPI | https://x.com/Tetriss112/status/2120946576663134308 |
| 6 | Claude Fable 5.2 | 提示词 | 428 | beat-fable52-midnight-pass | BeatAPI | https://x.com/andreysuperior/status/2120666660130746458 |
| 7 | 未指明 | 提示词 | 12335 | astra-jelly-villa | astra3d.app | https://astra3d.app/prompts/jelly-villa |
| 8 | Claude Fable 5.2 | 作品描述 | 493 | beat-fable52-tachyon-sprint | BeatAPI | https://x.com/_satyam_ai/status/2123787482747764918 |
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
| 20 | Claude Fable 5.2 | 提示词 | 496 | beat-fable52-kickoff-a-rocket-league-that-runs-in-th | BeatAPI | https://x.com/BlendiByl/status/2126219474768740761 |
| 21 | Claude Fable 5.2 | 提示词 | 492 | beat-fable52-midnight-grid | BeatAPI | https://x.com/mikenevermiss/status/2121900977959612500 |
| 22 | Claude Fable 5.2 | 提示词 | 479 | beat-fable52-drift-veresk-9 | BeatAPI | https://x.com/Rencrypta/status/2123527249064321465 |
| 23 | Claude Fable 5.2 | 提示词 | 473 | beat-fable52-market-order | BeatAPI | https://x.com/emollick/status/2123520499368263977 |
| 24 | Claude Fable 5.2 | 作品描述 | 443 | beat-fable52-childhood-rug-racer | BeatAPI | https://x.com/noclipepe/status/2119728047754547326 |
| 25 | Claude Fable 5.2 | 提示词 | 439 | beat-fable52-save-the-world | BeatAPI | https://x.com/global_techgirl/status/2120246750459961453 |
| 26 | Claude Fable 5.2 | 提示词 | 432 | beat-fable52-turbo-stack | BeatAPI | https://x.com/blueemi99/status/2124207899501101247 |
| 27 | Claude Fable 5.2 | 提示词 | 429 | beat-fable52-banana-mine-rush | BeatAPI | https://x.com/0xChuckstock/status/2120125184606658728 |
| 28 | Claude Fable 5.2 | 提示词 | 426 | beat-fable52-nightclub-drift-speed | BeatAPI | https://x.com/Story91_/status/2121016763190059194 |
| 29 | Claude Fable 5.2 | 提示词 | 423 | beat-fable52-thunder-valley-dino-chase | BeatAPI | https://x.com/loktar00/status/2120905457380507991 |
| 30 | Claude Fable 5.2 | 提示词 | 408 | beat-fable52-roost | BeatAPI | https://x.com/tejas3732/status/2120091513657139549 |
| 31 | Claude Fable 5.2 | 作品描述 | 398 | beat-fable52-vice-86-open-world-driving-in-a-neon-19 | BeatAPI | https://x.com/AravSrinivas/status/2122338465648103676 |
| 32 | Claude Fable 5.2 | 提示词 | 388 | beat-fable52-turbo-tails | BeatAPI | https://x.com/petergyang/status/2119901658394358005 |
| 33 | Claude Opus 5.5 | 提示词 | 12574 | beat-claude-opus-5-5-2103789415323562325 | BeatAPI | https://x.com/froessell/status/2103789415323562325 |
| 34 | GPT-6 Astra | 提示词 | 10556 | Battle City 3D: Endless Tank Defense | TripoGrowthLab/awesome-3d-prompts | https://www.tripo3d.ai/3d-prompts/battle-city-3d |
| 35 | GPT-6 Astra | 提示词 | 9436 | Crazy Tanks — 3D Island Artillery | TripoGrowthLab/awesome-3d-prompts | https://www.tripo3d.ai/3d-prompts/crazy-tanks-3d-island-artillery |
| 36 | Claude Code / Codex (agent skill) | 作品描述 | 9421 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 37 | Claude Code / Codex (agent skill) | 作品描述 | 7161 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 38 | GPT-6 Astra | 提示词 | 7099 | Bubble Bay: 3D Water Balloon Battle | TripoGrowthLab/awesome-3d-prompts | https://x.com/jaredliu_bravo/status/2102300855387205871 |
| 39 | GPT-6 Astra | 提示词 | 6704 | The Cyclops' Island | TripoGrowthLab/awesome-3d-prompts | https://x.com/jaredliu_bravo |
| 40 | Claude Code / Codex (agent skill) | 作品描述 | 6681 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 41 | 未指明 | 提示词 | 6645 | astra-red-light-green-light-3d-survival-game | astra3d.app | https://astra3d.app/prompts/red-light-green-light-3d-survival-game |
| 42 | Claude Opus 5.5 | 提示词 | 4902 | Freely walkable 3D anime-style cherry blossom town | TripoGrowthLab/awesome-3d-prompts | https://x.com/pound75423/status/2103480085319942353 |
| 43 | GPT-6 Astra | 提示词 | 2652 | Spline Rush procedural browser racing game | TripoGrowthLab/awesome-3d-prompts | https://x.com/ToolBraidComp/status/2102150671340327384 |
| 44 | GPT-6 Astra | 提示词 | 2242 | Sailboat on Open Water | TripoGrowthLab/awesome-3d-prompts | https://www.aicontenders.dev/c/a_TRQpq3LoNVd-M7Xy2DHg |
| 45 | GPT-6 Astra | 作品描述 | 1115 | Playable 3D browser shore-district slice | TripoGrowthLab/awesome-3d-prompts | https://x.com/Lummox_eth/status/2099172061092381027 |
| 46 | GPT-6 Astra | 提示词 | 972 | Playable Roblox Kart Racer with Custom 3D Assets | TripoGrowthLab/awesome-3d-prompts | https://x.com/givros/status/2096219700879331665 |
| 47 | GPT-6 Astra | 提示词 | 339 | Endless Miniature Street in Three.js WebGPU | TripoGrowthLab/awesome-3d-prompts | https://x.com/creativedash/status/2096956214680965501 |
| 48 | Gemini 4 Neon | 作品描述 | 251 | beat-gemini4-playable-3d-police-chase-game-compariso | BeatAPI | https://x.com/fekdaoui/status/2125247620667105761 |
| 49 | Kimi K3 | 作品描述 | 172 | Kimi K3 prompt for a transforming Three.js city bloc | TripoGrowthLab/awesome-3d-prompts | https://x.com/ggg78g89/status/2080724552422924382 |
| 50 | Claude Code / Codex (agent skill) | 作品描述 | 11025 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 51 | GPT-6 Astra | 提示词 | 9539 | beat-astra-gpt-6-astra-one-shotted-this-robot-game | BeatAPI | https://x.com/zeuuss_01/status/2097004192627933279 |
| 52 | GPT-6 Astra | 提示词 | 9381 | Interactive Robot Pet on a Workbench | TripoGrowthLab/awesome-3d-prompts | https://x.com/zeuuss_01/status/2097004192627933279 |
| 53 | Claude Code / Codex (agent skill) | 提示词 | 7604 | skill-_tmp_gz_htdt_godogen_x_godogen-master_skills_a | agent | https://github.com/htdt/godogen |
| 54 | Claude Code / Codex (agent skill) | 提示词 | 6605 | skill-_tmp_gz_htdt_godogen_x_godogen-master_skills_e | agent | https://github.com/htdt/godogen |
| 55 | Claude Code / Codex (agent skill) | 提示词 | 5813 | skill-_tmp_gz_htdt_godogen_x_godogen-master_skills_e | agent | https://github.com/htdt/godogen |
| 56 | Claude Code / Codex (agent skill) | 作品描述 | 3588 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 57 | GPT-6 Astra | 提示词 | 3447 | beat-astra-create-a-visually-spectacular-highly-poli | BeatAPI | https://x.com/AiBattle_/status/2096056285896536086 |
| 58 | GPT-6 Astra / Claude Fable 5.1 / Kimi K3 | 提示词 | 2684 | Browser Flight Simulator with a Complete Flight Loop | TripoGrowthLab/awesome-3d-prompts | https://x.com/adxtyahq/status/2096236137266512181 |
| 59 | GPT-6 Astra | 提示词 | 1650 | GTA-inspired cartoon car chase workflow | TripoGrowthLab/awesome-3d-prompts | https://x.com/PixVerse/status/2098049032195293190 |
| 60 | GPT-6 Astra | 提示词 | 1415 | beat-astra-gpt-6-astra-struggles-with-a-flight-simul | BeatAPI | https://x.com/adxtyahq/status/2096236137266512181 |
| 61 | GPT-6 Astra | 提示词 | 1327 | White-model shuttle flight through a city canyon | TripoGrowthLab/awesome-3d-prompts | https://x.com/PixVerseCreator/status/2098079379297608050 |
| 62 | 未指明 | 提示词 | 1062 | astra-low-poly-open-world-driving-sandbox-game | astra3d.app | https://astra3d.app/prompts/low-poly-open-world-driving-sandbox-game |
| 63 | Claude Fable 5.2 | 提示词 | 269 | beat-play-neon-drift-3d | BeatAPI |  |
| 64 | GPT-6 Astra | 提示词 | 260 | Street-by-street Manhattan in Unreal Engine | TripoGrowthLab/awesome-3d-prompts | https://x.com/mattshumer_/status/2095609734845927525 |
| 65 | GPT-6 Astra | 提示词 | 242 | Build a Unity City from an Existing Asset Pack | TripoGrowthLab/awesome-3d-prompts | https://x.com/AndrewWalko/status/2095987508475834641 |
| 66 | Claude Opus 5.5 | 作品描述 | 228 | Interactive cartoony 3D planet | TripoGrowthLab/awesome-3d-prompts | https://x.com/mdaman010/status/2104919846953869421 |
| 67 | GPT-6 Astra | 作品描述 | 219 | Asset-driven explorable Unity city | TripoGrowthLab/awesome-3d-prompts | https://x.com/chetaslua/status/2095597640587374887 |
| 68 | GPT-6 Astra | 作品描述 | 214 | Text-to-explorable Unity city | TripoGrowthLab/awesome-3d-prompts | https://x.com/0x0SojalSec/status/2095623452678144366 |
| 69 | 未指明 | 作品描述 | 196 | astra-street-by-street-manhattan-in-unreal-engine | astra3d.app | https://astra3d.app/prompts/street-by-street-manhattan-in-unreal-engine |
| 70 | GPT-6 Astra | 提示词 | 172 | OX Vice Drive open-city racer | TripoGrowthLab/awesome-3d-prompts | https://x.com/qok_ai/status/2096206082712768897 |
| 71 | GPT-6 Astra | 提示词 | 168 | beat-astra-someone-built-this-entire-3d-city-scene-i | BeatAPI | https://x.com/rewind02/status/2096660367489298509 |
| 72 | Claude Fable 5.2 | 作品描述 | 141 | beat-fable52-red-clay-chase-a-police-chase-on-red-di | BeatAPI | https://x.com/noclipepe/status/2124805085393813586 |
| 73 | Claude Fable 5 | 提示词 | 110 | Three.js prompt for an explorable Japanese suburban  | TripoGrowthLab/awesome-3d-prompts | https://x.com/gmi_cloud/status/2080834581247435102 |

## T2 清单（25 条）

| # | 模型 | 形态 | 长度 | 标题 | 来源 | 链接 |
|---:|---|---|---:|---|---|---|
| 1 | Claude Code / Codex (agent skill) | 作品描述 | 15925 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 2 | Claude Code / Codex (agent skill) | 作品描述 | 10026 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 3 | Claude Fable 5.2 | 提示词 | 555 | beat-fable52-lumenwake-a-sky-island-action-rpg-in-on | BeatAPI | https://x.com/kevin_t_ngo/status/2126132754849120655 |
| 4 | Claude Opus 5.5 | 提示词 | 8179 | Interactive 3D Japanese Cherry Blossom Valley Web Ex | TripoGrowthLab/awesome-3d-prompts | https://x.com/dotey/status/2102565403109085669 |
| 5 | Claude Code / Codex (agent skill) | 提示词 | 6806 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 6 | Claude Fable 5.2 | 提示词 | 383 | beat-fable52-skywake | BeatAPI | https://x.com/aniketjart/status/2120378493729222700 |
| 7 | 未指明 | 提示词 | 11320 | astra-golden-miner-24-level-3d-mining-game | astra3d.app | https://astra3d.app/prompts/golden-miner-24-level-3d-mining-game |
| 8 | GPT-6 Astra | 提示词 | 9510 | ODD ARMS — Weird Weapons Survival Game | TripoGrowthLab/awesome-3d-prompts | https://odd-arms.tripo.page/ |
| 9 | GPT-6 Astra | 提示词 | 9298 | Time, Undone. | TripoGrowthLab/awesome-3d-prompts | https://x.com/theparuchh/status/2105009470292013286 |
| 10 | Claude Opus 5.5 | 提示词 | 2670 | WebGL2 sandbox survival game | TripoGrowthLab/awesome-3d-prompts | https://x.com/kepochnik/status/2103524317443363241 |
| 11 | Claude Fable 5.2 | 提示词 | 492 | beat-fable52-go-for-launch | BeatAPI | https://x.com/clockendbader/status/2121251400533631304 |
| 12 | Claude Fable 5.2 | 提示词 | 466 | beat-fable52-dread-district | BeatAPI | https://x.com/emollick/status/2120248525254742318 |
| 13 | Claude Fable 5.2 | 提示词 | 459 | beat-fable52-valle-morta | BeatAPI | https://x.com/LexnLin/status/2121934071429468543 |
| 14 | Claude Fable 5.2 | 提示词 | 414 | beat-fable52-coloured-pencil | BeatAPI | https://x.com/BlendiByl/status/2121130385723789637 |
| 15 | Claude Fable 5.2 | 提示词 | 396 | beat-fable52-chairmageddon | BeatAPI | https://x.com/argofowl/status/2120568779537273263 |
| 16 | Claude Fable 5.2 | 提示词 | 395 | beat-fable52-open-world-kart-adventure | BeatAPI | https://x.com/realWeZZard/status/2120379500492185939 |
| 17 | Claude Code / Codex (agent skill) | 作品描述 | 5363 | skill-_tmp_gz_gamedev-skills_awesome-gamedev-agent-s | agent | https://github.com/gamedev-skills/awesome-gamedev-agent-skills |
| 18 | Claude Opus 5.5 | 提示词 | 685 | Endless procedurally generated Three.js world | TripoGrowthLab/awesome-3d-prompts | https://x.com/argofowl/status/2102529695908806728 |
| 19 | GPT-6 Astra | 提示词 | 157 | Walkable low-poly Gwacheon village | TripoGrowthLab/awesome-3d-prompts | https://x.com/ManasJoshi76254/status/2096490395614019793 |
| 20 | GPT-6 Astra | 提示词 | 17363 | DEVICE: A Photorealistic 3D Puzzle Game That Uses th | TripoGrowthLab/awesome-3d-prompts | https://x.com/00Nekonet/status/2098715488369152087 |
| 21 | GPT-6 Astra | 提示词 | 3196 | Swordsman gate-destruction fantasy animation | TripoGrowthLab/awesome-3d-prompts | https://x.com/PixVerse/status/2098094339759149067 |
| 22 | GPT-6 Astra | 提示词 | 2708 | Floating magical academy animation | TripoGrowthLab/awesome-3d-prompts | https://x.com/PixVerse/status/2098071577309122854 |
| 23 | GPT-6 Astra | 提示词 | 226 | Prompt-to-open-world game | TripoGrowthLab/awesome-3d-prompts | https://x.com/aeejazkhan/status/2095872986477908108 |
| 24 | GPT-6 Astra | 作品描述 | 216 | Walkable town made from six Van Gogh paintings | TripoGrowthLab/awesome-3d-prompts | https://x.com/petergostev/status/2095776685807346105 |
| 25 | Claude Fable 5.2 | 作品描述 | 102 | beat-fable52-little-city-a-hand-drawn-city-builder | BeatAPI | https://x.com/sprezzyyy/status/2125321545665192054 |

---

## 形态说明（重要）

- **提示词** 506 条 — 原文即指令式提示词，可直接使用
- **作品描述** 434 条 — 原文是开发者自述/作品介绍，**不是提示词**，仅作背景参考

## 使用说明

- `gta_prompt_candidates.json` 是全量台账，每条含 `sourceText`（逐字原文）、`sourceTextSha256`、`source`（URL/作者/日期/文件路径）。
- 正式入库时按仓库既有 schema 生成 `prompts/<slug>/prompt.json`，保持三层分离：`sourceText`（原文）/ `enhancedText`（加工，带 rationale）/ `template`（参数化）。
- 本文只做收集与标注，**不改写任何原文**。
