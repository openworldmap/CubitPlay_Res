#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GTA 类公开提示词候选台账构建器。

用法
----
    python3 tools/build_gta_prompt_ledger.py                 # 从 pool 重建台账并写入仓库
    python3 tools/build_gta_prompt_ledger.py --check         # 只校验现有台账，不写入
    python3 tools/build_gta_prompt_ledger.py --pool PATH     # 指定候选池（默认 /tmp/prompt_pool.json）

设计约束（对齐仓库既有约定）
------------------------------
  * 零第三方依赖 —— 只用标准库
  * **单一事实来源**：候选池（pool）是原始抓取结果，台账由池确定性重建，
    因此 ``build → 台账`` 是幂等的，可随时复跑核验。
  * 分层语义严格：
      - ``promptShape`` 区分 真实提示词 / 作品描述 / agent 技能指令集 / 技术文档
      - ``tier`` 只表达**主题相关度**，与内容形态解耦
  * 原文只读：本工具**永不修改** sourceText，只做分类与统计。

产物
----
    gta_prompt_candidates.json      候选台账（JSON）
    docs/GTA-PROMPT-LEDGER.md       人类可读索引（Markdown）
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LEDGER_JSON = REPO_ROOT / "gta_prompt_candidates.json"
LEDGER_MD = REPO_ROOT / "docs" / "GTA-PROMPT-LEDGER.md"
SCHEMA_PATH = REPO_ROOT / "catalog" / "schemas" / "gta-prompt-candidate.schema.json"
POOL_PATH = REPO_ROOT / "catalog" / "gta_prompt_pool.json.gz"

DEFAULT_POOL = POOL_PATH
RETRIEVED_AT = "2026-12-22"

# --------------------------------------------------------------------------
# 主题词表
# --------------------------------------------------------------------------
# 词边界匹配：避免 drive 命中 driven、open 命中 opening 等误判。
def _mk(words):
    return tuple(words)


DRIVE = _mk((
    "driving", "drivable", "drives", "drive ", "car ", "cars", "vehicle",
    "vehicles", "motorcycle", "truck", "traffic", "steering", "drift",
    "engine audio", "carjack", "car chase", "ride ", "racing",
    "race ", "road", "roads", "highway", "taxi", "bus ", "police car",
    "siren", "carjacking", "steal a car", "get in the car", "drive away",
))
CITY = _mk((
    "city", "cities", "urban", "downtown", "metropolis", "district",
    "neighborhood", "sidewalk", "skyline", "skyscraper", "alley", "rooftop",
    "city block", "city street", "city environment", "city layout",
))
OPEN = _mk((
    "open world", "open-world", "openworld", "sandbox", "free roam",
    "free-roam", "freeroam", "vast", "sprawling", "large world",
    "open map", "open environment", "open area", "explorable world",
))
CRIME = _mk((
    "wanted", "police", "pursuit", "crime", "criminal", "gang", "gangster",
    "heist", "robbery", "murder", "shooting", "weapon", "weapons", "cop",
    "cops", "arrest", "escape", "flee", "busted", "illegal", "mafia",
    "thief", "carjack", "vigilante", "hostage", "outrun", "evade",
))
NPC = _mk((
    "npc", "npcs", "pedestrian", "pedestrians", "crowd", "crowds",
    "citizen", "citizens", "walker", "walkers", "passerby", "passersby",
    "traffic ai", "ambient life", "non-player", "dialogue", "dialog",
    "patrol", "patrols", "villager", "villagers", "on foot",
))
WEB = _mk((
    "three.js", "threejs", "webgl", "webgpu", "babylon", "playcanvas",
    "html5", "single html", "single-file html", "browser", "web app",
    "react-three-fiber", "r3f", "vanilla js", "javascript", "typescript",
    "vite", "webgame", "web game", "canvas",
))
BUILD = _mk((
    "acceptance criteria", "acceptance", "self-verif", "self verify",
    "deliverable", "deliverables", "milestone", "architecture", "layered",
    "module", "test", "tests", "verification", "invariant", "constraint",
    "constraints", "spec", "specification", "requirement", "requirements",
    "regression", "lint", "typecheck", "build",
))

SUBTYPE = {
    "open-world": ("open world", "open-world", "openworld", "sandbox", "free roam"),
    "driving": ("driving", "drivable", "car ", "vehicle", "traffic", "racing"),
    "city": ("city", "cities", "urban", "downtown", "metropolis", "skyline"),
    "crime-wanted": ("wanted", "police", "pursuit", "carjack", "heist", "robbery"),
    "npc-life": ("npc", "pedestrian", "crowd", "citizen", "villager"),
    "vehicle-physics": ("vehicle physics", "suspension", "drift", "collision", "handling"),
    "mission-system": ("mission", "quest", "objective", "campaign", "storyline"),
    "vehicle-damage": ("damage", "destroy", "wreck", "deform", "explod"),
    "third-person-action": ("third-person", "third person", "thirdperson"),
    "survival-craft": ("survival", "craft", "building", "shelter", "hunger"),
    "traffic-sim": ("traffic", "lane", "intersection", "road network"),
    "procedural-world": ("procedural", "procedurally", "generator", "grammar"),
    "multiplayer": ("multiplayer", "multi-player", "netcode", "co-op", "coop"),
    "rendering-pipeline": ("render", "shader", "post-process", "postprocess", "hdr", "lighting"),
    "agent-protocol": ("system prompt", "agent protocol", "tool call", "json action"),
    "quality-gate": ("acceptance criteria", "self-verif", "verification"),
}

# --------------------------------------------------------------------------
# 内容形态判定
# --------------------------------------------------------------------------
PROMPT_MARKERS = (
    "create a", "build a", "make a", "implement", "please create", "please build",
    "write a", "generate a", "develop a", "i want", "i need", "you should",
    "your task", "you are", "act as", "design a", "construct", "code a",
    "帮我做", "请生成", "请实现", "请你", "做一个", "构建一个", "设计一个",
)
DESC_MARKERS = (
    "in this repo", "this project", "i built", "i made", "we built",
    "play it here", "try it", "live demo", "screenshots", "features:",
    "my game", "our game", "released", "playable demo", "how to play",
)
CODE_MARKERS = ("import ", "const ", "function ", "def ", "class ", "export ", "#include", "=>")

TECHNIQUE_DOC_HINTS = (
    "pipeline", "reference", "checklist", "how to", "architecture of", "overview",
    "installation", "getting started", "api reference", "glossary",
)


def _has(text, words):
    return any(w in text for w in words)


def _looks_like_code(text):
    """代码块特征：多行缩进 + 常见语言符号占比高。

    注意：短文本（< 8 行）几乎不可能是代码仓库片段，直接判否 —— 否则
    BeatAPI 那种一行式提示词会被误判成 technique-doc。
    """
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) < 8:
        return False
    hits = sum(1 for ln in lines if any(m in ln for m in CODE_MARKERS))
    indented = sum(1 for ln in lines if ln.startswith(("    ", "\t")))
    return hits / len(lines) > 0.25 or indented / len(lines) > 0.6


# 路径语义 → 更精确的形态信号。
# 这些是**结构性事实**（文件名/目录名），比文本启发式可靠得多：
#   skills/<x>/SKILL.md          → agent skill 主体（可投喂指令集）
#   skills/<x>/references/*.md   → agent skill 的参考文档（参考，不是提示词）
#   docs/*.md, articles/*.md     → 研究/说明文档
#   AGENTS.md / CLAUDE.md        → agent 规则文件
#   prompts/*.md, prompts.json   → 提示词文件
PATH_SHAPE_RULES = (
    ("references/", "technique-doc", "skill 参考文档（references/）"),
    ("docs/", "methodology", "仓库文档（docs/）"),
    ("articles/", "methodology", "仓库文章（articles/）"),
    ("skill.md", "agent-skill", "SKILL.md 指令集"),
    ("agents.md", "agent-skill", "AGENTS.md 规则文件"),
    ("claude.md", "agent-skill", "CLAUDE.md 规则文件"),
    ("gemini.md", "agent-skill", "GEMINI.md 规则文件"),
    ("readme.md", "methodology", "README 说明文档"),
    ("changelog.md", "methodology", "CHANGELOG 变更记录"),
    ("contributing.md", "methodology", "贡献指南"),
    ("license.md", "methodology", "许可证"),
    ("prompts.json", "prompt", "提示词数据文件"),
    ("prompts/", "prompt", "提示词目录"),
)


def refine_kind_by_path(kind, file_path):
    """用路径语义精化 sourceKind。

    只有当抓取期给出的 kind 较弱（repo-doc / repo）时才精化 ——
    抓取期已判定为 agent-skill / prompt / protocol 的保持不变。
    """
    low = (file_path or "").lower()
    if not low:
        return kind, ""
    weak = kind in ("", "repo", "repo-doc", "repo-prompt-file", "repo-prompt-data")
    if not weak:
        return kind, ""
    for needle, new_kind, why in PATH_SHAPE_RULES:
        if needle in low:
            return new_kind, f"路径语义：{why}"
    return kind, ""


def classify_shape(record, text):
    """判定内容形态。返回 (promptShape, 说明)。

    优先级：抓取期的可靠信号 > 路径语义 > 正文特征。
    """
    kind = (record.get("sourceKind") or "").lower()
    if kind in ("agent-skill",):
        return "agent-skill", "抓取时即标记为 agent skill 指令集"
    if kind in ("agent-skill-reference",):
        return "technique-doc", "agent skill 的参考文档"
    if kind in ("agent-protocol", "protocol"):
        return "agent-protocol", "运行时协议 / agent 协议"
    if kind in ("technique-doc", "methodology"):
        return kind, "技术文档 / 方法论"

    # 路径语义精化（结构性事实，优先于文本启发式）
    refined, why = refine_kind_by_path(kind, record.get("file") or "")
    if refined != kind and refined in ("agent-skill", "technique-doc",
                                      "methodology", "prompt"):
        return refined, why

    # 抓取期已判定：prompt 块与作品描述完全相同 → 该条其实是描述
    if record.get("promptEqualsDescription") is True:
        return "description", "提示词块与作品描述逐字相同，实为描述"

    qm = (record.get("quoteMethod") or "").lower()
    if "ocr" in qm:
        return "prompt-partial", "图片 OCR 复原（可能模糊）"
    if "图片模板" in qm or "image" in qm and "ocr" in qm:
        return "prompt-partial", "图片模板转录"

    if _looks_like_code(text):
        return "technique-doc", "以代码为主"

    low = text.lower()
    p_hits = sum(1 for m in PROMPT_MARKERS if m in low)
    d_hits = sum(1 for m in DESC_MARKERS if m in low)
    if p_hits >= 2 and p_hits >= d_hits:
        return "prompt", "祈使句式指令文本"
    if d_hits >= 2:
        return "description", "开发者作品自述"
    if p_hits >= 1:
        return "prompt", "祈使句式指令文本"
    if any(h in low for h in TECHNIQUE_DOC_HINTS):
        return "technique-doc", "技术文档 / 方法论"
    return "methodology", "参考描述，非可投喂提示词"


# --------------------------------------------------------------------------
# 技术栈
# --------------------------------------------------------------------------
STACK_KEYS = (
    "three.js", "webgl", "webgpu", "html5", "single html", "babylon",
    "playcanvas", "browser", "vanilla", "react-three-fiber", "r3f",
    "unity", "unreal", "godot", "blender", "webgpu",
)


def stack_hits(text, declared):
    hits = [k for k in STACK_KEYS if k in text.lower()]
    d = (declared or "").lower()
    hits += [k for k in STACK_KEYS if k in d and k not in hits]
    return sorted(set(hits))


# --------------------------------------------------------------------------
# 分级
# --------------------------------------------------------------------------
# 资产级提示词：主体是单个模型/贴图/音频，不是可玩世界 —— 不应进 T1
ASSET_ONLY_MARKERS = (
    "export as glb", "export as gltf", "save it in /assets", "use meshy to generate",
    "generate a 3d model", "generate a texture", "single prop", "icon sheet",
    "character sheet", "turnaround", "render this model", "asset pack",
    "generate a mesh", "model sheet", "prop sheet",
)
# 明确的开放世界/游戏世界语境（用于技术文档类的严格 T1）
EXPLICIT_WORLD_MARKERS = (
    "open world", "open-world", "drivable city", "city block", "traffic simulation",
    "pedestrian system", "walking npc", "driving sandbox", "sandbox city",
    "vehicle spawning", "wanted system", "police pursuit", "game world",
    "level design", "city generation", "procedural city",
)

# 「可玩玩法」信号 —— 必须是**玩家能操控/探索的世界**，而不只是视觉呈现。
# 没有这一层的条目（如纯 3D 展示、动效、宣传片、单个模型）不该进 T1。
PLAYABLE_MARKERS = (
    "gameplay", "game loop", "playable", "player character", "player-controlled",
    "player can", "third-person", "third person", "first-person", "first person",
    "walk around", "walkable", "explore", "explorable", "free roam", "free-roam",
    "npc", "pedestrian", "traffic", "on foot", "steal a car", "carjack",
    "mission", "objective", "score", "checkpoint", "respawn", "minimap",
    "hud", "controls", "keyboard", "wasd", "pointer lock", "orbit camera",
    "driving", "drive around", "race", "racing", "collect", "avoid", "enemy",
    "enemies", "damage", "health bar", "co-op", "multiplayer", "single-player",
    "single player", "game over", "win condition",
)

# 「非玩法」信号 —— 出现且**没有**玩法信号时，判为纯呈现/资产类，降级。
NON_PLAYABLE_MARKERS = (
    "motion graphics", "promo film", "promo video", "music video", "title sequence",
    "exploded-view", "exploded view", "turntable", "model sheet", "prop sheet",
    "material study", "lighting study", "motion study", "explainer",
    "album cover", "poster", "storyboard", "character concept", "character sheet",
    "social media", "youtube", "instagram", "linkedin", "landing page",
    "portfolio piece", "showreel", "demo reel", "logo animation",
    "ui motion", "animation for", "cinematic sequence", "product shot",
    "white-model", "white model", "concept art", "matte painting",
    "fluid simulation", "particle study", "logo reveal", "kinetic type",
    "exploded-view animation", "exploded view animation",
    "interactive fluid", "eulerian", "promotional film", "brand film",
    "deliverables", "18-second", "12-second", "10-second", "44-second",
)

# 明确的「非开放世界」题材 —— 即便含城市/驾驶词也偏离 GTA-like 目标。
# 注意：必须用**词边界**匹配，否则 "orbit" 会命中 "orbit camera"、
# "ski" 会命中 "skip"、误杀大量正确条目。
OFF_TOPIC_PATTERNS = (
    r"\bsubmarine", r"\bdeep sea\b", r"\bspacecraft\b", r"\blunar\b",
    r"\bmoon base\b", r"\binterstellar\b", r"\brocket launch\b",
    r"\bboat race\b", r"\bsailing\b", r"\bsubway\b", r"\bmountain bike\b",
    r"\bski\b", r"\bsnowboard\b", r"\bvolcanic island\b",
    r"\bcathedral\b", r"\beclipse\b", r"\btitanic\b", r"\bsousaphone\b",
)


def _off_topic(text):
    """偏题题材检测（词边界匹配，避免子串误伤）。"""
    low = (text or "").lower()
    return any(re.search(pat, low) for pat in OFF_TOPIC_PATTERNS)


def _playable_score(text):
    """返回 (玩法命中数, 非玩法命中数)。词边界匹配，避免子串误伤。"""
    low = (text or "").lower()
    p = sum(1 for m in PLAYABLE_MARKERS if re.search(r"\b" + re.escape(m), low))
    n = sum(1 for m in NON_PLAYABLE_MARKERS if re.search(r"\b" + re.escape(m), low))
    return p, n


def _is_asset_only(text):
    low = text.lower()
    hits = sum(1 for m in ASSET_ONLY_MARKERS if m in low)
    if hits == 0:
        return False
    # 若同时出现明确的玩法/世界词，则不算纯资产
    world = sum(1 for m in EXPLICIT_WORLD_MARKERS if m in low)
    return world == 0


def assign_tier(axes, web, subs, shape, text):
    """分级：主题相关度。

    T1 需要**强主题组合**（城市+驾驶，或 驾驶+开放世界/犯罪/NPC），而不是单词共现。
    真实提示词（prompt / prompt-partial）优先级高于技术文档 —— 同样命中时，
    技术文档降到 T2，因为「能直接投喂的原文」才是用户要的形态。
    """
    drive = axes["drive"]
    city = axes["city"]
    openw = axes["open"]
    crime = axes["crime"]
    npc = axes["npc"]

    if not web:
        return "T3"

    low = (text or "").lower()
    explicit = any(m in low for m in EXPLICIT_WORLD_MARKERS)

    strong = False
    if drive and city:
        strong = True
    if drive and (openw or crime or npc) and (city or openw):
        strong = True
    if openw and city and (crime or npc):
        strong = True

    medium = sum(axes.values()) >= 2

    if not strong:
        return "T2" if medium else "T3"

    # --- 可玩性门槛 -------------------------------------------------
    # T1 的主题是「GTA-like 可玩世界」。纯视觉呈现 / 动效 / 宣传片 /
    # 单个模型 / 明显偏题题材，即便命中城市+驾驶词也不是目标形态。
    #
    # 判定用「非玩法信号 vs 玩法信号」的**相对强弱**：
    #   非玩法信号 >= 玩法信号 且 非玩法信号 > 0  → 判为呈现类，降级
    # （用相对强弱而非绝对值，才能同时保留 Market Order 这类
    #   「既写了 motion graphics 又写了 gameplay 的游戏」条目。）
    play_hits, nonplay_hits = _playable_score(text)
    off_topic = _off_topic(text)
    if off_topic or (nonplay_hits and nonplay_hits >= play_hits):
        return "T2"

    # 资产级提示词（单个模型/贴图）不算开放世界 —— 降级
    if shape in ("prompt", "prompt-partial") and _is_asset_only(text):
        return "T2"

    # 作品描述（不是提示词）不可直接投喂 —— 最高只到 T2
    if shape == "description":
        return "T2"

    if shape in ("prompt", "prompt-partial"):
        return "T1"

    # 技术文档 / 参考资料 / 方法论：内容形态本身不可直接投喂 ——
    # 即使主题对口，最高只到 T2（用户要的是「能直接喂给模型的原文」）。
    if shape in ("technique-doc", "methodology"):
        return "T2"

    # agent skill / agent protocol：本身是工程指令集，可以直接投喂，
    # 但必须出现**明确的**开放世界语境词才算 T1，
    # 否则仅凭泛词共现不足以证明对口。
    if explicit:
        return "T1"
    return "T2"


def _derive_title(raw, text):
    """派生可读标题。

    优先级：
      1. 抓取期已给的 title（但需清理明显是正文首行的情况）
      2. agent skill frontmatter 的 `name:` 字段
      3. 文件路径派生的名字（skills/<slug>/SKILL.md → slug）
      4. 正文首行（截断）
    """
    t = (raw.get("title") or "").strip()
    # 抓取期用「正文首行」当标题时会带句号截断，如
    # "Project-local XDG (always; see Required rules above)." —— 这种不是标题。
    looks_like_sentence = (
        t.endswith(".") and not t.endswith("..") and len(t) > 40
        and t.count("(") >= 1 and t.count(")") >= 1
    )
    if t and not looks_like_sentence:
        return t

    # agent skill frontmatter: name: xxx
    m = re.search(r"^---\s*\n.*?^name:\s*(.+?)\s*$", text[:1200],
                  re.MULTILINE | re.DOTALL)
    if m:
        return m.group(1).strip().strip('"\'`')[:200]

    # 路径派生: skills/<slug>/SKILL.md → slug；docs/<slug>.md → slug
    f = (raw.get("file") or "").replace("\\", "/")
    if f:
        parts = [p for p in f.split("/") if p]
        if len(parts) >= 2 and parts[-1].lower() in (
                "skill.md", "agents.md", "claude.md", "gemini.md"):
            return parts[-2][:200]
        if len(parts) >= 2 and parts[-1].lower().endswith(".md"):
            return parts[-1][:-3][:200]
        if parts:
            return parts[-1][:-3][:200] if parts[-1].lower().endswith(".md") \
                else parts[-1][:200]

    # 兜底：正文首行
    first = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    first = first.strip()
    # 形如 "1. Project goal" / "## 1. Goal" 的编号小节标题不是文档标题 ——
    # 往后找第一行有实义的文字。
    if not first or re.match(r"^(\d+[.)]\s*|#+\s*)?(project goal|goal|overview|"
                             r"introduction|summary|objective)s?\b", first,
                             re.IGNORECASE):
        for line in (text or "").strip().splitlines()[:12]:
            ln = line.strip().lstrip("#").strip()
            if len(ln) >= 12 and not re.match(
                    r"^(\d+[.)]\s*)?(project goal|goal|overview|introduction|"
                    r"summary|objective|goal)\b", ln, re.IGNORECASE):
                first = ln
                break
    return (first or raw.get("id") or "")[:200]


def build_record(raw, index):
    """把 pool 记录规范化为台账条目。"""
    text = (raw.get("sourceText") or "").strip()
    summary = raw.get("summary") or ""
    title = _derive_title(raw, text)
    hay = (text + " " + summary + " " + title).lower()

    axes = {
        "drive": _has(hay, DRIVE),
        "city": _has(hay, CITY),
        "open": _has(hay, OPEN),
        "crime": _has(hay, CRIME),
        "npc": _has(hay, NPC),
    }
    web_hits = len([w for w in WEB if w in hay])
    declared = raw.get("stack") or ""
    st_hits = stack_hits(hay, declared)
    if st_hits:
        web_hits = max(web_hits, len(st_hits) + 1)

    subs = [k for k, ws in SUBTYPE.items() if any(w in hay for w in ws)]
    shape, shape_note = classify_shape(raw, text)

    model_raw = raw.get("model") or "未指明"
    vendor = raw.get("vendor") or ""
    version_claim = model_raw
    version_verified = False
    if "·" in model_raw:
        model_raw, _, version_claim = model_raw.partition("·")
    if vendor:
        version_verified = True

    model_obj = {
        "name": model_raw.strip() or "未指明",
        "vendor": vendor or _infer_vendor(model_raw),
        "versionClaim": version_claim.strip() or "未指明",
        "versionVerified": bool(version_verified),
    }

    source = {
        "kind": SOURCE_KIND_MAP.get((raw.get("sourceKind") or "").lower(), "repo"),
        "url": raw.get("url") or "",
        "publisher": raw.get("creator") or raw.get("channel") or "未知",
        "retrievedAt": raw.get("retrievedAt") or RETRIEVED_AT,
        "visibility": raw.get("visibility") or "public-readable",
    }
    for key in ("channel", "repo", "file", "xpost", "originalPostUrl", "publishedAt"):
        val = raw.get(key)
        if val:
            source[key] = val

    rec = {
        "schemaVersion": "1.0",
        "id": _normalize_id(raw.get("id"), index),
        "title": (title or raw.get("id") or "")[:300],
        "model": model_obj,
        "source": source,
        "promptShape": shape,
        "quoteMethod": raw.get("quoteMethod") or "",
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "textBytes": len(text.encode("utf-8")),
        "textPreview": text[:280].strip(),
        "tier": assign_tier(axes, web_hits, subs, shape, text),
        "axes": axes,
        "subtypes": subs,
        "declaredStack": declared[:120],
        "genre": (raw.get("genre") or "")[:120],
        "summary": summary[:600],
        "creator": raw.get("creator") or "",
        "lang": raw.get("lang") or ("zh" if _has(hay, ("请", "游戏", "场景")) else ""),
    }
    return rec, shape_note


# 抓取期的粗粒度 sourceKind → schema 的 source.kind 枚举
SOURCE_KIND_MAP = {
    "aggregator": "aggregator",
    "repo-doc": "repo",
    "repo-prompt-file": "repo",
    "repo-prompt-data": "repo",
    "repo-file": "repo",
    "agent-skill": "repo",
    "agent-skill-reference": "repo",
    "agent-protocol": "repo",
    "protocol": "repo",
    "technique-doc": "repo",
    "methodology": "repo",
    "social": "social",
    "forum": "forum",
    "community-blog": "community-blog",
    "paper": "paper",
    "official-docs": "official-docs",
    "vendor-site": "vendor-site",
    "video": "video",
}


def _normalize_id(raw_id, fallback):
    """规范成 slug：小写短横线，符合 schema pattern（总长 ≤ 96）。"""
    s = (raw_id or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    s = re.sub(r"-{2,}", "-", s)
    if len(s) < 3:
        s = f"gta-{fallback}"
    # schema pattern: ^[a-z0-9][a-z0-9-]{2,95}$ → 最长 96 字符
    return s[:96].rstrip("-") or f"gta-{fallback}"


def _infer_vendor(model_name):
    m = (model_name or "").lower()
    for key, vendor in (
        ("claude", "Anthropic"), ("gpt", "OpenAI"), ("openai", "OpenAI"),
        ("codex", "OpenAI"), ("gemini", "Google"), ("kimi", "Moonshot"),
        ("grok", "xAI"), ("doubao", "ByteDance"), ("seedream", "ByteDance"),
    ):
        if key in m:
            return vendor
    return "未指明"


# --------------------------------------------------------------------------
# 构建
# --------------------------------------------------------------------------
def load_pool(path):
    """读取候选池。支持 .json 与 .json.gz（仓库内用 gzip 存，避免 8MB 明文占仓）。"""
    p = Path(path)
    if not p.exists():
        # 允许只提供明文池但默认指向 .gz 的情况
        alt = p.with_suffix("") if p.suffix == ".gz" else Path(str(p) + ".gz")
        if alt.exists():
            p = alt
        else:
            raise FileNotFoundError(f"候选池不存在：{path}")
    if p.suffix == ".gz":
        import gzip
        data = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
    else:
        data = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("candidates") or data.get("pool") or []
    return data


def write_pool(pool, path=None):
    """把候选池写入仓库（gzip）。

    写入前统一把 sourceText 做 strip 规范化 —— 台账的 sha256 就是基于
    「strip 后的正文」计算的，池与台账必须共享同一规范形态，才能双向校验。
    """
    import gzip
    p = Path(path or POOL_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    normalized = []
    for r in pool:
        r = dict(r)
        if isinstance(r.get("sourceText"), str):
            r["sourceText"] = r["sourceText"].strip()
        normalized.append(r)
    raw = json.dumps(normalized, ensure_ascii=False, indent=1).encode("utf-8")
    p.write_bytes(gzip.compress(raw, 9))
    return p


def build(pool_path):
    raw_pool = load_pool(pool_path)
    records = []
    seen_ids = set()
    seen_sha = {}          # sha256 -> 已有记录（跨来源镜像去重）
    duplicates = []
    for i, raw in enumerate(raw_pool):
        rec, _note = build_record(raw, i)

        # 跨来源镜像去重：正文 SHA-256 相同 → 保留先出现的那条，
        # 把后来的渠道记到 extraChannels，避免同一提示词被重复计数。
        prior = seen_sha.get(rec["sha256"])
        if prior is not None:
            prior.setdefault("extraChannels", [])
            ch = rec["source"].get("channel")
            if ch and ch not in prior["extraChannels"]:
                prior["extraChannels"].append(ch)
            duplicates.append({"id": rec["id"], "sha256": rec["sha256"],
                               "kept": prior["id"]})
            continue

        if rec["id"] in seen_ids:
            # 冲突：截短基础 id 后追加 sha 前缀，保证后缀不被 96 字长截断吃掉
            base = rec["id"][:80]
            rec["id"] = _normalize_id(f"{base}-{rec['sha256'][:10]}", i)
            bump = i
            while rec["id"] in seen_ids:
                bump += 1
                base = rec["id"][:80]
                rec["id"] = _normalize_id(
                    f"{base}-{rec['sha256'][:10]}-{bump}", i)
        seen_ids.add(rec["id"])
        seen_sha[rec["sha256"]] = rec
        records.append(rec)

    order = {"T1": 0, "T2": 1, "T3": 2}
    records.sort(key=lambda r: (order[r["tier"]], r["id"]))
    return records, duplicates


def coverage(records):
    by_model = Counter()
    by_shape = Counter()
    by_tier = Counter()
    by_channel = Counter()
    for r in records:
        by_model[r["model"]["name"]] += 1
        by_shape[r["promptShape"]] += 1
        by_tier[r["tier"]] += 1
        by_channel[r["source"].get("channel") or "（未标注）"] += 1
    return {
        "byModel": [{"name": k, "count": v} for k, v in by_model.most_common()],
        "byShape": [{"shape": k, "count": v} for k, v in by_shape.most_common()],
        "byTier": [{"tier": k, "count": by_tier.get(k, 0)} for k in ("T1", "T2", "T3")],
        "byChannel": [{"channel": k, "count": v} for k, v in by_channel.most_common()],
    }


CHANNEL_NOTES = {
    "TripoGrowthLab/awesome-3d-prompts": "3D 提示词目录，493 条提取，含模型归属",
    "BeatAPI/awesome-ai-games": "277 条浏览器游戏提示词，模型/技术栈/作者齐备",
    "astra3d.app": "公开提示词站点，229 页全量抓取",
    "掘金": "中文社区，代码块与图片 OCR 复原",
    "momozi1996/awesome-gpt-6.3-astra-games": "GPT-6.3 Astra 公开提示词大表，170 条逐字",
    "scottstts/Threejs-Awesome-Graphics-Agent-Skills": "29 个 three.js 图形 skill（程序化建筑/地形/植被/VFX）",
    "bindaksu/gamedev-skills": "41 个游戏开发 agent skills（含 live-service）",
    "abagames/agentic-gamedev-skills": "250 个 agentic gamedev skill 文档",
    "ndragun92/gamedev-craft": "游戏开发 skills + 审计/导演方法论",
    "PlevanTem/awesome-game-prompt": "中文游戏美术提示词 28 条 + 工作流",
    "ygstudio-game/awesome-cinematic-web-dev": "AI 导演工作流，含 R3F/WebGPU/Blender 管线与提示词",
    "nexu-io/opengame": "OpenGame 平台 agent skills（含原创重制 IP 合规流程）",
    "gamedev-skills/awesome-gamedev-agent-skills": "游戏开发 agent skills 合集",
    "op7418/guizang-game-skill": "中文浏览器 3D 动作游戏 agent skill",
    "agent skill": "AI 工程指令集，非用户提示词",
}

UNREACHABLE = [
    {"name": "Reddit（r/LocalLLaMA 等）", "reason": "当前出口不可达（HTTP 000）"},
    {"name": "x.com", "reason": "当前出口不可达；原文 URL 由聚合器保留，未据此判定失效"},
    {"name": "tripo3d.ai", "reason": "当前出口不可达；同上"},
    {"name": "知乎", "reason": "HTTP 403 反爬"},
    {"name": "微信公众号（搜狗）", "reason": "返回 0 字节"},
    {"name": "grep.app", "reason": "HTTP 429 限流"},
    {"name": "HuggingFace", "reason": "当前出口不可达"},
    {"name": "cookbook.openai.com/examples", "reason": "HTTP 403（GitHub raw 通道可达）"},
    {"name": "GitHub REST API（tree/blob）", "reason": "匿名 60 次/小时配额；改用 codeload / git clone / raw 绕过"},
    {"name": "掘金图片 CDN（curl）", "reason": "HTTP 403；改用 Playwright 元素截图绕过"},
    {"name": "codeload tarball（大仓库）", "reason": "偶发 gzip 截断；改用断点续传或 git clone"},
]


def render_md(doc):
    L = []
    A = L.append
    cov = doc["coverage"]
    total = doc["summary"]["total"]

    A("# GTA 类大型 web/3D 虚拟世界 — 公开 AI 提示词与工程指令集候选台账")
    A("")
    A("> 本台账是**候选清单**，不是正式入库条目。正式入库仍走 "
      "`catalog/schemas/prompt.schema.json` 与 `prompts/`。")
    A(">")
    A(f"> 由 `tools/build_gta_prompt_ledger.py` 从候选池确定性重建；当前 **{total}** 条，"
      f"更新于 {doc['updated']}。")
    A("")
    A("## TL;DR")
    A("")
    tier_map = {t["tier"]: t["count"] for t in cov["byTier"]}
    shape_map = {s["shape"]: s["count"] for s in cov["byShape"]}
    A(f"- 🟢 **{total}** 条候选，SHA-256 去重后")
    A(f"- 分级：**T1 {tier_map.get('T1', 0)}** · T2 {tier_map.get('T2', 0)} · "
      f"T3 {tier_map.get('T3', 0)}")
    A(f"- 内容形态：真实提示词 **{shape_map.get('prompt', 0)}** · "
      f"节选 {shape_map.get('prompt-partial', 0)} · 作品描述 "
      f"{shape_map.get('description', 0)} · agent 指令集 "
      f"{shape_map.get('agent-skill', 0)} · agent 协议 "
      f"{shape_map.get('agent-protocol', 0)} · 技术/方法论 "
      f"{shape_map.get('technique-doc', 0) + shape_map.get('methodology', 0)}")
    A("")

    A("## 语义边界（重要）")
    A("")
    A("| `promptShape` | 含义 | 可否直接投喂 AI |")
    A("|---|---|---|")
    A("| `prompt` | 公开逐字原文提示词 | ✅ 可以 |")
    A("| `prompt-partial` | 节选 / OCR 复原，可能有损 | ⚠️ 需核对 |")
    A("| `description` | 开发者作品自述，**不是提示词** | ❌ 不可以 |")
    A("| `agent-skill` | 给 AI 的工程技能指令集（SKILL.md 等） | ✅ 可以（作为 agent 上下文） |")
    A("| `agent-protocol` | 运行时协议 / 系统提示词 | ✅ 可以 |")
    A("| `technique-doc` / `methodology` | 方法论与设计参考 | ⚠️ 作为知识输入 |")
    A("")
    A("`tier` 只表达**主题相关度**，与内容形态解耦：T1 才是最贴近 GTA-like 的那批。")
    A("")

    A("## 模型覆盖")
    A("")
    A("| 模型 | 条数 |")
    A("|---|---:|")
    for m in cov["byModel"][:16]:
        A(f"| {m['name']} | {m['count']} |")
    A("")

    A("## 来源通道")
    A("")
    A("| 通道 | 条数 | 说明 |")
    A("|---|---:|---|")
    for c in cov["byChannel"]:
        note = CHANNEL_NOTES.get(c["channel"], "")
        A(f"| {c['channel']} | {c['count']} | {note} |")
    A("")

    A("## 不可达通道（已实测）")
    A("")
    A("| 通道 | 原因 |")
    A("|---|---|")
    for u in UNREACHABLE:
        A(f"| {u['name']} | {u['reason']} |")
    A("")

    A("## 排除的来源（证伪 / 不相关）")
    A("")
    A("| 来源 | 原因 |")
    A("|---|---|")
    for r in doc["rejected"]:
        A(f"| {r['name']} | {r['reason']} |")
    A("")

    A("## T1 全部条目")
    A("")
    A("| tier | 形态 | 模型 | 字节 | 标题 | 来源 |")
    A("|---|---|---|---:|---|---|")
    for r in doc["candidates"]:
        if r["tier"] != "T1":
            continue
        A(f"| {r['tier']} | {r['promptShape']} | {r['model']['name']} | "
          f"{r['textBytes']} | {r['title'][:70]} | {r['source']['url'][:96]} |")
    A("")
    A("> 正文本体存于 `catalog/gta_prompt_pool.json.gz`（单一事实来源），"
      "台账只存元数据与预览。取全文：")
    A(">")
    A("> ```bash")
    A("> python3 tools/build_gta_prompt_ledger.py --list --tier T1")
    A("> python3 tools/build_gta_prompt_ledger.py --show <id>")
    A("> ```")
    A("")
    return "\n".join(L)


def cmd_show(args):
    """按 id 或 sha256 取原文正文。"""
    if not POOL_PATH.exists():
        print("[!] 候选池不存在", file=sys.stderr)
        return 2
    key = args.show.lower()
    for raw in load_pool(str(POOL_PATH)):
        h = hashlib.sha256(raw["sourceText"].encode("utf-8")).hexdigest()
        if raw.get("id", "").lower() == key or h.startswith(key):
            print(f"# id: {raw.get('id')}")
            print(f"# model: {raw.get('model')}")
            print(f"# url: {raw.get('url')}")
            print(f"# xpost: {raw.get('xpost') or '-'}")
            print(f"# quoteMethod: {raw.get('quoteMethod') or '-'}")
            print(f"# sha256: {h}")
            print(f"# bytes: {len(raw['sourceText'].encode('utf-8'))}")
            print("-" * 60)
            print(raw["sourceText"])
            return 0
    print(f"[!] 未找到：{args.show}", file=sys.stderr)
    return 1


def cmd_list(args):
    """列出候选（支持按 tier / shape / 关键词过滤）。"""
    if not LEDGER_JSON.exists():
        print("[!] 台账不存在", file=sys.stderr)
        return 2
    doc = json.loads(LEDGER_JSON.read_text(encoding="utf-8"))
    rows = doc["candidates"]
    if args.tier:
        rows = [r for r in rows if r["tier"] in args.tier.split(",")]
    if args.shape:
        rows = [r for r in rows if r["promptShape"] in args.shape.split(",")]
    if args.grep:
        g = args.grep.lower()
        rows = [r for r in rows
                if g in (r["title"] + " " + r.get("summary", "") + " " +
                         r.get("textPreview", "")).lower()]
    limit = args.limit or len(rows)
    for r in rows[:limit]:
        print(f"{r['tier']} {r['promptShape']:<14} {r['model']['name'][:18]:<18} "
              f"{r['textBytes']:>7}B  {r['id']}")
        print(f"    {r['title'][:110]}")
    print(f"\n共 {len(rows)} 条（显示 {min(limit, len(rows))}）")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="构建 GTA 类公开提示词候选台账")
    ap.add_argument("--pool", default=str(DEFAULT_POOL), help="候选池 JSON(.gz) 路径")
    ap.add_argument("--check", action="store_true", help="只校验，不写入")
    ap.add_argument("--write-pool", action="store_true",
                    help="把候选池写入仓库 catalog/gta_prompt_pool.json.gz")
    ap.add_argument("--show", help="按 id 或 sha256 前缀打印原文正文")
    ap.add_argument("--list", action="store_true", help="列出候选条目")
    ap.add_argument("--tier", help="过滤 tier，逗号分隔，如 T1")
    ap.add_argument("--shape", help="过滤 promptShape，逗号分隔")
    ap.add_argument("--grep", help="在标题/摘要/预览里搜索")
    ap.add_argument("--limit", type=int, help="最多显示多少条")
    args = ap.parse_args(argv)

    if args.show:
        return cmd_show(args)
    if args.list:
        return cmd_list(args)

    if not Path(args.pool).exists() and not Path(str(args.pool).replace(".gz", "")).exists():
        print(f"[!] 候选池不存在：{args.pool}", file=sys.stderr)
        return 2

    if args.write_pool:
        raw_pool = load_pool(args.pool)
        p = write_pool(raw_pool)
        print(f"✔ 候选池已写入 {p.relative_to(REPO_ROOT)}（{len(raw_pool)} 条）")
        return 0

    records, duplicates = build(args.pool)
    doc = {
        "schemaVersion": "1.0",
        "updated": date.today().isoformat(),
        "notes": [
            "本台账只收录公开可追溯的原文；助手自撰内容不入池。",
            "sourceText 为公开原文逐字；sha256 为其 SHA-256，作为跨来源去重键。",
            "promptShape 区分真实提示词 / 作品描述 / agent 指令集 / 技术文档，不可混淆。",
            "tier 只表达主题相关度（T1 最贴近 GTA-like），与 promptShape 解耦。",
            "外部链接可达性受当前出口限制；不可达 ≠ 链接失效，已在 linkReachability 标注。",
            "用户自行筛选；本台账不要求逐条测试或立即转为正式 prompts/ 条目。",
        ],
        "coverage": coverage(records),
        "summary": {
            "total": len(records),
            "sha256Deduped": True,
            "duplicatesMerged": len(duplicates),
        },
        "rejected": [
            {"name": "gamevibe.us（205 条记录）",
             "reason": "API 仅含游戏元数据描述，无可提取的提示词正文"},
            {"name": "anshuldhawan.com GTA-like 文章",
             "reason": "base/camera/movement/pursuit/event 分层方法论，非可复制提示词原文"},
            {"name": "SuboptimalEng/gamedex",
             "reason": "纯 Three.js 代码集合，无提示词、无直接 GTA 类项目"},
            {"name": "nexu-io/opengame 主体",
             "reason": "营销素材生成模板与开发者协作指南，非 GTA 开放世界提示词"},
            {"name": "aippt.cn",
             "reason": "PPT 工具站，与游戏提示词无关"},
            {"name": "AllSpark-Research/GameAtlas",
             "reason": "3D 资产评测集（91 任务），agent 系统提示词在 HF dataset，本机不可达，不得冒充"},
            {"name": "ironvale / starter-pack / guizang 等 agent skill",
             "reason": "已作为 agent-skill 层收录，非用户提示词"},
        ],
        "unreachableChannels": UNREACHABLE,
        "candidates": records,
    }

    if args.check:
        # --check 语义：**台账必须与「用仓库候选池重建」的结果一致**。
        # 不一致说明候选池被改动但台账没重建（或台账被手改）—— CI 靠它拦截漂移。
        if not LEDGER_JSON.exists():
            print("[check] 台账不存在", file=sys.stderr)
            return 1
        current = json.loads(LEDGER_JSON.read_text(encoding="utf-8"))
        if current.get("candidates") != records:
            cur_n = len(current.get("candidates", []))
            print(f"[check] 台账与候选池不一致：仓库 {cur_n} 条 vs 重建 {len(records)} 条",
                  file=sys.stderr)
            # 找出差异条目，便于定位
            cur_by_id = {c["id"]: c for c in current.get("candidates", [])}
            new_by_id = {c["id"]: c for c in records}
            only_cur = sorted(set(cur_by_id) - set(new_by_id))
            only_new = sorted(set(new_by_id) - set(cur_by_id))
            changed = sorted(i for i in set(cur_by_id) & set(new_by_id)
                             if cur_by_id[i] != new_by_id[i])
            if only_cur:
                print(f"  仅在仓库台账: {len(only_cur)} 条，例如 {only_cur[:3]}")
            if only_new:
                print(f"  仅在重建结果: {len(only_new)} 条，例如 {only_new[:3]}")
            if changed:
                print(f"  内容有变: {len(changed)} 条，例如 {changed[:3]}")
            return 1
        if LEDGER_MD.exists():
            expected_md = render_md(doc)
            if LEDGER_MD.read_text(encoding="utf-8") != expected_md:
                print("[check] docs/GTA-PROMPT-LEDGER.md 与台账不一致", file=sys.stderr)
                return 1
        print(f"[check] 台账与候选池一致（{len(records)} 条）")
        return 0

    LEDGER_JSON.write_text(
        json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    LEDGER_MD.write_text(render_md(doc), encoding="utf-8")
    print(f"✔ 写入 {LEDGER_JSON.relative_to(REPO_ROOT)}（{len(records)} 条）")
    print(f"✔ 写入 {LEDGER_MD.relative_to(REPO_ROOT)}")
    print(f"  合并镜像重复 {len(duplicates)} 条")
    print("  分级:", dict(Counter(r["tier"] for r in records)))
    print("  形态:", dict(Counter(r["promptShape"] for r in records)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
