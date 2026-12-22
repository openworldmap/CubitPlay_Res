# GTA 类公开提示词候选台账

> **候选台账**，不是正式入库条目 —— 与 `prompts/`（正式提示词库）是两个不同层次的东西。
> 本文件说明这套台账的数据模型、构建流程与工具用法。

---

## 1. 它和 `prompts/` 的关系

| | 正式提示词库 | 候选台账（本文件） |
|---|---|---|
| 位置 | `prompts/<slug>/prompt.json` | `gta_prompt_candidates.json` |
| 契约 | `catalog/schemas/prompt.schema.json` | `catalog/schemas/gta-prompt-candidate.schema.json` |
| 条目数 | 47（手工策展、逐条测试） | 1,648（全量收罗、分级待筛） |
| 正文 | 逐字原文 + 本地参数化增强 | 逐字原文（存于候选池） |
| 用途 | 直接消费 | 供人工筛选 → 再转正式条目 |

**候选台账不要求逐条转为正式 `prompts/` 条目。** 它的价值是「把公开原文集中收罗、
标注来源、分级」，由人决定挑哪些进正式库。

---

## 2. 三层数据模型

```
catalog/gta_prompt_pool.json.gz     ← 唯一事实源：抓取原文 + 元数据（gzip，~2.7MB）
        │
        │  tools/build_gta_prompt_ledger.py
        ▼
gta_prompt_candidates.json          ← 结构化台账（不含正文，只含元数据 + 摘要 + 校验位）
        │
        │  同一次构建
        ▼
docs/GTA-PROMPT-LEDGER.md           ← 人类可读索引
```

**为什么台账不存正文**：正文只在候选池里存一份。台账保存
`sha256`（去重键）、`textBytes`（长度）、`textPreview`（前 280 字符）。
需要全文时用 CLI 按 ID 取：

```bash
python3 tools/build_gta_prompt_ledger.py --show <id-or-sha256>
```

---

## 3. 条目字段

```json
{
  "id": "vecta-prompt-mini-open-world",
  "title": "Prompt — Mini Open World（Vecta 3 同题提示词原文）",
  "model": { "name": "Claude Opus 5.5 / Claude Sonnet 5.5", "vendor": "Anthropic" },
  "source": {
    "kind": "repo",
    "url": "https://github.com/.../blob/HEAD/prompts/01_mini_open_world.md",
    "publisher": "Cryptopiy",
    "creator": "Cryptopiy",
    "channel": "Cryptopiy/Vecta-Sonnet-5.5-vs-Opus-5.5-AI-Games",
    "publishedAt": "2026-11-20",
    "retrievedAt": "2026-12-21",
    "file": "prompts/01_mini_open_world.md",
    "quoteMethod": "verbatim"
  },
  "promptShape": "prompt",
  "quoteMethod": "verbatim",
  "sha256": "…",
  "textBytes": 9057,
  "textPreview": "You are an autonomous senior game engineer…",
  "tier": "T1",
  "axes": { "drive": true, "city": true, "open": true, "crime": true, "npc": true },
  "subtypes": ["traffic", "npc-ai", "police-chase"],
  "declaredStack": "Three.js, WebGL",
  "stackHits": ["three.js", "webgl"],
  "linkReachability": { "reachable": true, "httpStatus": "200", "checkedAt": "2026-12-22" }
}
```

### 3.1 `promptShape` —— 内容形态（这是什么）

| 值 | 含义 | 能否直接投喂模型 |
|---|---|---|
| `prompt` | 祈使句式的可复制提示词原文 | ✅ |
| `prompt-partial` | 图片 OCR 复原，可能有模糊处 | ⚠️ 需核对 |
| `agent-skill` | agent skill 指令集（`SKILL.md` / `AGENTS.md`） | ✅ 是工程指令 |
| `agent-protocol` | 运行时协议（agent protocol） | ✅ 是协议 |
| `technique-doc` | 技术参考文档 / skill 的 references | ❌ 是参考 |
| `methodology` | 方法论 / 说明文档 | ❌ 是参考 |
| `description` | 开发者作品自述（不是提示词） | ❌ |

**这一层与 `tier` 严格解耦** —— 形态回答「这是不是能投喂的原文」，
分级回答「跟 GTA-like 有多相关」。两者互不污染。

### 3.2 `tier` —— 主题相关度分级

| tier | 判据 | 当前条数 |
|---|---|---|
| **T1** | 强主题组合（城市+驾驶 / 驾驶+开放世界或犯罪或 NPC）**且** 形态可投喂 **且** 通过可玩性门槛 | 41 |
| **T2** | 主题相关但形态是参考文档，或主题中等强度 | 242 |
| **T3** | 主题弱 / 纯资产 / 偏题题材 | 1,365 |

**可玩性门槛**：T1 要求「玩家能操控或探索的世界」，而不是纯视觉呈现。
判定用**非玩法信号 vs 玩法信号的相对强弱**（`nonplay >= play` 则降级），
这样既能剔除「Spotify 主题动效」「白模穿梭动画」「爆炸图动画」，
又能保留 `Market Order` 这类既写了 motion graphics 又是真游戏的条目。

**偏题题材**用**词边界正则**匹配 —— 避免 `orbit` 误命中 `orbit camera`、
`ski` 误命中 `skip` 这种子串陷阱误杀正确条目。

---

## 4. 工具

### 4.1 构建台账

```bash
# 从仓库内候选池重建（幂等）
python3 tools/build_gta_prompt_ledger.py

# 从外部池重建并回写仓库池
python3 tools/build_gta_prompt_ledger.py --pool /tmp/prompt_pool.json --write-pool

# 只校验台账是否与池同步（CI 用；不一致返回非零）
python3 tools/build_gta_prompt_ledger.py --check
```

### 4.2 检索与取全文

```bash
# 列出 T1 条目
python3 tools/build_gta_prompt_ledger.py --list --tier T1

# 按形态过滤
python3 tools/build_gta_prompt_ledger.py --list --shape agent-skill

# 取全文（按 id 或 sha256）
python3 tools/build_gta_prompt_ledger.py --show vecta-prompt-mini-open-world
```

### 4.3 链接自检

```bash
# 按 repo/host 分层抽样（每组 4 条），GitHub 优先走 raw 端点
python3 tools/check_gta_prompt_links.py

# 加大样本并把结果回填进候选池
python3 tools/check_gta_prompt_links.py --sample 8 --write-back
```

输出 `catalog/gta_prompt_link_check.json`。

**当前出口不可达的来源**（属环境限制，不是来源失效）：
`x.com`、`www.tripo3d.ai` —— 台账保留其 URL 与 X 原帖链接，
`linkReachability.reachable` 记为 `false` 并附 HTTP 状态。

### 4.4 测试

```bash
python3 tools/test_gta_prompt_ledger.py
```

41 项测试，含变异测试（篡改台账必须被检出）。覆盖：

- Schema 一致性（1,648 条全部通过，0 失败）
- SHA-256 与候选池双向校验
- 构建幂等（build → 相同输出）
- 分级逻辑单元测试（可玩性门槛、词边界、路径语义、形态降级）
- Markdown 索引与台账一致
- 变异测试

---

## 5. 去重规则

去重键是**正文的 SHA-256**，不是标题 / slug / 镜像 URL。

同一条提示词在多个来源出现时（例如 Tripo 与 BeatAPI 镜像同一段原文），
保留第一条，其余并入 `extraChannels` 字段，并记录合并条数。

---

## 6. 当前覆盖

| 渠道 | 条数 | 说明 |
|---|---:|---|
| TripoGrowthLab/awesome-3d-prompts | 492 | 3D 提示词聚合，含 X 原帖链接 |
| BeatAPI/awesome-ai-games | 277 | 逐条含 `~~~~text` 提示词块 |
| abagames/agentic-gamedev-skills | 129 | agent skill 工程指令集 |
| bindaksu/gamedev-skills | 138 | 游戏开发 skill 集 |
| scottstts/Threejs-Awesome-Graphics-Agent-Skills | 96 | 程序化建筑/地形/材质 skill |
| ygstudio-game/awesome-cinematic-web-dev | 74 | 3D 网页与 AI 导演指令 |
| momozi1996/awesome-gpt-6.3-astra-games | 197 | 中文逐字提示词表 |
| 其他 12 个来源 | 245 | Vecta / ai-game-engine / juejin / astra3d 等 |

模型分布以 **Claude**（Opus 5.5 / Fable 5.x）与 **OpenAI**
（GPT-6 Astra / GPT-6.3 Astra）为主，另有 Gemini 4、Kimi K3、Grok。

---

## 7. 边界声明

- 只收录**公开存在**的提示词原文、公开工程指令集与已有实现；
  不把助手设计或改写内容冒充公开提示词。
- OCR 复原的条目标为 `prompt-partial`，模糊部分不补写。
- `linkReachability` 反映**本机出口**的探测结果，不是来源永久可用性的断言。
- 候选台账**不等于**正式提示词库；入库需人工筛选并补 `prompt.json`。
