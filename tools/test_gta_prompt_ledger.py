#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GTA 类公开提示词候选台账测试与变异测试

用法：
    python3 tools/test_gta_prompt_ledger.py            # 全量测试
    python3 tools/test_gta_prompt_ledger.py --mutate   # 附带变异测试

设计约束（与 tools/test_prompts.py 同源）
------------------------------------------
  * 零第三方依赖 —— 只用标准库 unittest
  * 变异测试在**临时目录**里操作，绝不碰仓库真实台账
  * 每个变异都断言校验器**必须报错**；若校验器放过，说明校验逻辑有盲区
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_gta_prompt_ledger as B  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
LEDGER_JSON = REPO_ROOT / "gta_prompt_candidates.json"
LEDGER_MD = REPO_ROOT / "docs" / "GTA-PROMPT-LEDGER.md"
SCHEMA_PATH = REPO_ROOT / "catalog" / "schemas" / "gta-prompt-candidate.schema.json"
POOL_PATH = REPO_ROOT / "catalog" / "gta_prompt_pool.json.gz"

SHAPES = {
    "prompt", "prompt-partial", "description", "agent-skill",
    "agent-protocol", "technique-doc", "methodology",
}
TIERS = {"T1", "T2", "T3"}
SOURCE_KINDS = {
    "official-docs", "vendor-site", "community-blog", "forum", "social",
    "aggregator", "repo", "video", "paper",
}


def _ledger():
    if not LEDGER_JSON.exists():
        raise unittest.SkipTest(f"台账不存在：{LEDGER_JSON}（先跑 build_gta_prompt_ledger.py）")
    return json.loads(LEDGER_JSON.read_text(encoding="utf-8"))


class TestLedgerShape(unittest.TestCase):
    """台账整体结构不变量。"""

    def setUp(self):
        self.doc = _ledger()

    def test_top_level_keys(self):
        for key in ("schemaVersion", "updated", "notes", "coverage",
                    "summary", "rejected", "unreachableChannels", "candidates"):
            self.assertIn(key, self.doc, f"台账缺顶层字段 {key}")

    def test_not_empty(self):
        self.assertGreater(len(self.doc["candidates"]), 100, "候选过少")

    def test_ids_unique_and_slug_like(self):
        ids = [c["id"] for c in self.doc["candidates"]]
        self.assertEqual(len(ids), len(set(ids)), "id 必须唯一")
        for i in ids:
            self.assertRegex(i, r"^[a-z0-9][a-z0-9-]{2,95}$", f"id 不合规：{i}")

    def test_sha256_matches_pool_source_text(self):
        """sha256 必须等于候选池中原文的 SHA-256 —— 这是去重键，错了就全盘失效。"""
        if not POOL_PATH.exists():
            self.skipTest("仓库候选池不存在")
        pool = {hashlib.sha256(r["sourceText"].strip().encode("utf-8")).hexdigest()
                for r in B.load_pool(str(POOL_PATH))}
        for c in self.doc["candidates"]:
            self.assertIn(c["sha256"], pool,
                          f"{c['id']} 的 sha256 在候选池中找不到对应原文")

    def test_text_preview_consistent(self):
        """textPreview 必须是原文前缀，textBytes 必须是原文字节数。"""
        if not POOL_PATH.exists():
            self.skipTest("仓库候选池不存在")
        pool = {}
        for r in B.load_pool(str(POOL_PATH)):
            pool[hashlib.sha256(r["sourceText"].encode("utf-8")).hexdigest()] = r
        for c in self.doc["candidates"]:
            raw = pool.get(c["sha256"])
            if raw is None:
                continue
            text = raw["sourceText"]
            self.assertTrue(text.startswith(c["textPreview"][:60]),
                            f"{c['id']} 的 textPreview 不是原文前缀")
            self.assertEqual(c["textBytes"], len(text.encode("utf-8")),
                             f"{c['id']} 的 textBytes 与原文不符")

    def test_sha256_unique(self):
        """去重后不应有重复正文。"""
        seen = {}
        for c in self.doc["candidates"]:
            self.assertNotIn(c["sha256"], seen,
                             f"{c['id']} 与 {seen.get(c['sha256'])} 正文重复")
            seen[c["sha256"]] = c["id"]

    def test_text_substantial(self):
        """原文过短 = 抓取失败或被截断，应立刻暴露。"""
        for c in self.doc["candidates"]:
            self.assertGreaterEqual(c["textBytes"], 20, f"{c['id']} 原文过短")

    def test_source_url_present(self):
        for c in self.doc["candidates"]:
            self.assertTrue(c["source"]["url"].startswith("http"),
                            f"{c['id']} url 非 http(s)")

    def test_source_retrieved_at(self):
        for c in self.doc["candidates"]:
            self.assertRegex(c["source"]["retrievedAt"], r"^\d{4}-\d{2}-\d{2}",
                             f"{c['id']} retrievedAt 格式错")

    def test_prompt_shape_known(self):
        for c in self.doc["candidates"]:
            self.assertIn(c["promptShape"], SHAPES,
                          f"{c['id']} promptShape 非法：{c['promptShape']}")

    def test_tier_known(self):
        for c in self.doc["candidates"]:
            self.assertIn(c["tier"], TIERS, f"{c['id']} tier 非法")

    def test_source_kind_known(self):
        for c in self.doc["candidates"]:
            self.assertIn(c["source"]["kind"], SOURCE_KINDS,
                          f"{c['id']} source.kind 非法：{c['source']['kind']}")

    def test_model_block_complete(self):
        for c in self.doc["candidates"]:
            m = c["model"]
            for k in ("name", "vendor", "versionClaim", "versionVerified"):
                self.assertIn(k, m, f"{c['id']} model 缺 {k}")
            self.assertTrue(m["name"], f"{c['id']} model.name 为空")
            self.assertIsInstance(m["versionVerified"], bool)

    def test_axes_are_booleans(self):
        for c in self.doc["candidates"]:
            for k, v in c["axes"].items():
                self.assertIsInstance(v, bool, f"{c['id']} axes.{k} 非布尔")

    def test_no_extra_top_level_in_candidate(self):
        """候选项字段必须落在 schema 允许集合内。"""
        allowed = {
            "schemaVersion", "id", "title", "model", "source", "promptShape",
            "quoteMethod", "sha256", "textBytes", "textPreview", "tier", "axes", "subtypes",
            "declaredStack", "genre", "summary", "creator", "lang",
            "extraChannels",
        }
        for c in self.doc["candidates"]:
            extra = set(c) - allowed
            self.assertFalse(extra, f"{c['id']} 有 schema 未声明字段：{sorted(extra)}")

    def test_source_no_extra_keys(self):
        allowed = {
            "kind", "url", "publisher", "publishedAt", "retrievedAt",
            "visibility", "channel", "repo", "file", "xpost", "originalPostUrl",
        }
        for c in self.doc["candidates"]:
            extra = set(c["source"]) - allowed
            self.assertFalse(extra, f"{c['id']} source 有多余字段：{sorted(extra)}")

    def test_coverage_counts_match(self):
        cov = self.doc["coverage"]
        total = len(self.doc["candidates"])
        self.assertEqual(sum(t["count"] for t in cov["byTier"]), total, "byTier 计数不符")
        self.assertEqual(sum(s["count"] for s in cov["byShape"]), total, "byShape 计数不符")
        self.assertEqual(sum(m["count"] for m in cov["byModel"]), total, "byModel 计数不符")

    def test_rejected_records_have_reason(self):
        for r in self.doc["rejected"]:
            self.assertTrue(r.get("name"), "rejected 缺 name")
            self.assertTrue(r.get("reason"), f"{r['name']} 缺 reason")


class TestTieringLogic(unittest.TestCase):
    """分级逻辑的单元行为 —— 不依赖仓库台账。"""

    def test_asset_only_not_t1(self):
        """单个模型生成提示词不能算开放世界。"""
        text = ("Use Meshy to generate a high detail 3D sports car, 80s Miami style, "
                "pink and white paint. Export as GLB and save it in /assets/cars")
        axes = {"drive": True, "city": True, "open": False, "crime": False, "npc": False}
        tier = B.assign_tier(axes, 3, [], "prompt", text)
        self.assertEqual(tier, "T2", "资产级提示词不应进 T1")

    def test_description_never_t1(self):
        """作品描述不可直接投喂，最高 T2。"""
        text = ("Teammate on Fable 5.2 built an open-world driving game set in a neon "
                "1986 Miami that runs in your browser. Teammate wrote its own WebGL2 "
                "renderer, and the city, cars, garage, rain and engine sounds are all "
                "generated by code.")
        axes = {"drive": True, "city": True, "open": True, "crime": True, "npc": True}
        tier = B.assign_tier(axes, 3, [], "description", text)
        self.assertNotEqual(tier, "T1", "作品描述不应进 T1")

    def test_real_open_world_prompt_is_t1(self):
        text = ("Build a complete, polished open-world driving sandbox in a browser. "
                "You walk, steal almost any car you see, drive too fast through traffic, "
                "crash, wreck the car, get out, steal another. Three.js, WebGL.")
        axes = {"drive": True, "city": True, "open": True, "crime": True, "npc": True}
        tier = B.assign_tier(axes, 3, [], "prompt", text)
        self.assertEqual(tier, "T1", "真正的开放世界驾驶提示词应进 T1")

    def test_no_web_stack_forces_t3(self):
        axes = {"drive": True, "city": True, "open": True, "crime": True, "npc": True}
        self.assertEqual(B.assign_tier(axes, 0, [], "prompt", "city car"), "T3")

    def test_shape_classifier_prefers_source_kind(self):
        shape, _ = B.classify_shape({"sourceKind": "agent-skill"}, "whatever")
        self.assertEqual(shape, "agent-skill")

    def test_shape_classifier_detects_equals_description(self):
        shape, _ = B.classify_shape(
            {"promptEqualsDescription": True}, "same text here")
        self.assertEqual(shape, "description")

    def test_code_heavy_text_not_prompt(self):
        code = "\n".join(["import os", "const x = 1", "function f() {", "    return 1",
                          "}", "class A:", "    def g(self):", "        return 2",
                          "export const y = 3", "def h():", "    return 4"])
        shape, _ = B.classify_shape({}, code)
        self.assertNotEqual(shape, "prompt", "纯代码不应判为 prompt")

    def test_short_prompt_not_misread_as_code(self):
        shape, _ = B.classify_shape({}, "Create a nuclear explosion demo with a 3D city")
        self.assertEqual(shape, "prompt")

    def test_playable_gate_rejects_non_game(self):
        """纯动效/视频条目不能进 T1（可玩性门槛）。"""
        axes = {"drive": True, "city": True, "open": True,
                "crime": False, "npc": False}
        text = ("Create a polished Spotify-themed motion graphics video. "
                "Deliver an 18-second MP4 at 1920x1080 with music.")
        self.assertNotEqual(
            B.assign_tier(axes, 5, [], "prompt", text), "T1")

    def test_playable_gate_keeps_real_game(self):
        """既写了 motion graphics 又是真游戏的条目必须保留在 T1。"""
        axes = {"drive": True, "city": True, "open": True,
                "crime": True, "npc": True}
        text = ("Build a complete, playable single-file HTML5 browser game. "
                "Core concept: an open-world driving game where you steal cars "
                "and run missions, with a wanted level and police chase.")
        self.assertEqual(
            B.assign_tier(axes, 5, [], "prompt", text), "T1")

    def test_off_topic_uses_word_boundary(self):
        """偏题词必须按词边界匹配 —— 'orbit camera' / 'skip' 不能被误杀。"""
        axes = {"drive": True, "city": True, "open": True,
                "crime": True, "npc": True}
        text = ("A drivable city game with orbit camera controls, "
                "skip tutorial, and free exploration of traffic.")
        self.assertEqual(
            B.assign_tier(axes, 5, [], "prompt", text), "T1")

    def test_path_semantics_refines_kind(self):
        """路径语义优先于文本启发式。"""
        shape, _ = B.classify_shape(
            {"sourceKind": "repo-doc", "file": "docs/companies.md"},
            "Top companies research report. " * 20)
        self.assertEqual(shape, "methodology")
        shape2, _ = B.classify_shape(
            {"sourceKind": "repo-doc",
             "file": "skills/x/references/materials.md"},
            "Table of materials. " * 40)
        self.assertEqual(shape2, "technique-doc")

    def test_technique_doc_never_t1(self):
        """参考文档形态最高 T2。"""
        axes = {"drive": True, "city": True, "open": True,
                "crime": True, "npc": True}
        text = ("open world drivable city traffic simulation pedestrian system "
                "level design procedural city vehicle spawning wanted system")
        self.assertEqual(
            B.assign_tier(axes, 5, [], "technique-doc", text), "T2")


    def test_check_mode_detects_tampering(self):
        """--check 必须能检出台账被手改（CI 靠它拦漂移）。"""
        import subprocess
        import shutil
        import tempfile
        bak = LEDGER_JSON.read_bytes()
        try:
            doc = json.loads(bak.decode("utf-8"))
            doc["candidates"][0]["tier"] = "T3"
            LEDGER_JSON.write_text(json.dumps(doc, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
            r = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" /
                                     "build_gta_prompt_ledger.py"), "--check"],
                capture_output=True, text=True, timeout=300)
            self.assertNotEqual(r.returncode, 0,
                                "--check 必须对手改过的台账返回非零")
            self.assertIn("不一致", (r.stderr + r.stdout))
        finally:
            LEDGER_JSON.write_bytes(bak)

    def test_check_mode_passes_on_clean_repo(self):
        """干净仓库下 --check 必须返回 0。"""
        import subprocess
        r = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" /
                                 "build_gta_prompt_ledger.py"), "--check"],
            capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr)


class TestIdNormalization(unittest.TestCase):
    def test_slug_normalized(self):
        self.assertEqual(B._normalize_id("Beat_Build A Game!", 0), "beat-build-a-game")

    def test_too_short_gets_fallback(self):
        self.assertTrue(B._normalize_id("x", 42).startswith("gta-"))

    def test_length_capped(self):
        self.assertLessEqual(len(B._normalize_id("a" * 300, 1)), 96)


class TestSchemaConformance(unittest.TestCase):
    """候选项必须符合 catalog/schemas/gta-prompt-candidate.schema.json。"""

    def test_schema_file_valid(self):
        if not SCHEMA_PATH.exists():
            self.skipTest("schema 文件不存在")
        try:
            from jsonschema import Draft7Validator
        except ImportError:
            self.skipTest("未安装 jsonschema，跳过")
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft7Validator.check_schema(schema)  # schema 自身必须合法

    def test_candidates_conform_to_schema(self):
        if not SCHEMA_PATH.exists():
            self.skipTest("schema 文件不存在")
        try:
            from jsonschema import Draft7Validator
        except ImportError:
            self.skipTest("未安装 jsonschema，跳过")
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        validator = Draft7Validator(schema)
        doc = _ledger()
        bad = []
        for c in doc["candidates"]:
            errors = list(validator.iter_errors(c))
            if errors:
                bad.append((c["id"], errors[0].message))
        self.assertFalse(bad, f"{len(bad)} 条不符合 schema，例如：{bad[:3]}")


class TestReproducibility(unittest.TestCase):
    """build → 相同输出（幂等）。这是台账可复现的核心保证。"""

    def test_build_is_deterministic(self):
        if not POOL_PATH.exists():
            self.skipTest("仓库候选池不存在")
        a, da = B.build(str(POOL_PATH))
        b, db = B.build(str(POOL_PATH))
        self.assertEqual(len(a), len(b))
        self.assertEqual([r["id"] for r in a], [r["id"] for r in b])
        self.assertEqual([r["sha256"] for r in a], [r["sha256"] for r in b])
        self.assertEqual([r["tier"] for r in a], [r["tier"] for r in b])
        self.assertEqual([r["promptShape"] for r in a], [r["promptShape"] for r in b])
        self.assertEqual(len(da), len(db))

    def test_ledger_matches_rebuild(self):
        """仓库台账必须与「用仓库池重建」的结果一致 —— 否则台账已过期。"""
        if not POOL_PATH.exists():
            self.skipTest("仓库候选池不存在")
        rebuilt, _ = B.build(str(POOL_PATH))
        doc = _ledger()
        on_disk = doc["candidates"]
        self.assertEqual(len(on_disk), len(rebuilt),
                         "台账条数与重建结果不一致 —— 请重跑 build_gta_prompt_ledger.py")
        self.assertEqual([r["id"] for r in on_disk], [r["id"] for r in rebuilt],
                         "台账 id 序列与重建结果不一致")
        self.assertEqual([r["sha256"] for r in on_disk], [r["sha256"] for r in rebuilt],
                         "台账正文哈希与重建结果不一致")


class TestMarkdown(unittest.TestCase):
    def test_markdown_exists_and_has_sections(self):
        if not LEDGER_MD.exists():
            self.skipTest("Markdown 索引不存在")
        t = LEDGER_MD.read_text(encoding="utf-8")
        for heading in ("## TL;DR", "## 模型覆盖", "## 来源通道",
                        "## 不可达通道", "## 排除的来源", "## T1 全部条目"):
            self.assertIn(heading, t, f"Markdown 缺章节 {heading}")

    def test_markdown_table_rows_present(self):
        if not LEDGER_MD.exists():
            self.skipTest("Markdown 索引不存在")
        t = LEDGER_MD.read_text(encoding="utf-8")
        self.assertIn("| tier | 形态 | 模型 | 字节 | 标题 | 来源 |", t)


class TestMutation(unittest.TestCase):
    """变异测试：每个变异都必须让校验器报错。"""

    def _write(self, tmp, doc):
        p = Path(tmp) / "gta_prompt_candidates.json"
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        return p

    def _mutate(self, name, mutate):
        doc = _ledger()
        mutate(doc)
        tmp = tempfile.mkdtemp(prefix="gta-mut-")
        try:
            self._write(tmp, doc)
            # 直接复用结构断言做校验
            with self.assertRaises(AssertionError, msg=f"变异未被捕获：{name}"):
                self._check(doc)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _check(self, doc):
        ids = [c["id"] for c in doc["candidates"]]
        assert len(ids) == len(set(ids)), "id 重复"
        # 与候选池交叉校验：sha256 必须是池中原文的哈希，textBytes 必须吻合
        pool = {}
        if POOL_PATH.exists():
            for r in B.load_pool(str(POOL_PATH)):
                h = hashlib.sha256(r["sourceText"].strip().encode("utf-8")).hexdigest()
                pool[h] = r
        for c in doc["candidates"]:
            assert c["promptShape"] in SHAPES, "promptShape 非法"
            assert c["tier"] in TIERS, "tier 非法"
            assert c["source"]["url"].startswith("http"), "url 非法"
            assert c["textBytes"] >= 20, "原文过短"
            assert len(c["textPreview"]) > 0, "缺预览"
            if pool:
                raw = pool.get(c["sha256"])
                assert raw is not None, f"sha256 在候选池中无对应原文：{c['id']}"
                text = raw["sourceText"].strip()
                assert c["textBytes"] == len(text.encode("utf-8")), \
                    f"textBytes 与原文字节数不符：{c['id']}"
                assert text.startswith(c["textPreview"][:60]), \
                    f"textPreview 不是原文前缀：{c['id']}"

    def test_mutations(self):
        if not LEDGER_JSON.exists():
            self.skipTest("台账不存在")
        cases = [
            ("重复 id", lambda d: d["candidates"][1].__setitem__(
                "id", d["candidates"][0]["id"])),
            ("sha256 篡改", lambda d: d["candidates"][0].__setitem__(
                "sha256", "0" * 64)),
            ("原文长度清零", lambda d: d["candidates"][0].__setitem__(
                "textBytes", 0)),
            ("预览清空", lambda d: d["candidates"][0].__setitem__(
                "textPreview", "")),
            ("非法 promptShape", lambda d: d["candidates"][0].__setitem__(
                "promptShape", "totally-bogus")),
            ("非法 tier", lambda d: d["candidates"][0].__setitem__(
                "tier", "T9")),
            ("url 非 http", lambda d: d["candidates"][0]["source"].__setitem__(
                "url", "ftp://x")),
            ("textBytes 篡改", lambda d: d["candidates"][0].__setitem__(
                "textBytes", 99999)),
        ]
        for name, fn in cases:
            with self.subTest(name=name):
                self._mutate(name, fn)


if __name__ == "__main__":
    unittest.main(verbosity=2)
