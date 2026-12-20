#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""提示词库测试与变异测试

用法：
    python3 tools/test_prompts.py            # 全量测试
    python3 tools/test_prompts.py --mutate   # 附带变异测试（验证校验器不是恒真）

设计约束（与 tools/test_mutations.py 同源）
------------------------------------------
  * 零第三方依赖 —— 只用标准库 unittest
  * 变异测试在**临时目录**里操作，绝不碰仓库真实条目
  * 每个变异都断言校验器**必须报错**；若校验器放过，说明校验逻辑有盲区
"""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prompt_lib import (  # noqa: E402
    GRANULARITIES,
    PromptLibError,
    PromptRenderer,
    extract_section,
    get_prompt,
    load_prompts,
    original_text,
    render_prompt,
    search,
    verify,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PROMPTS_DIR = REPO_ROOT / "prompts"


def _all_prompts():
    return load_prompts(PROMPTS_DIR)


class TestLibraryShape(unittest.TestCase):
    """库的整体结构不变量。"""

    def test_library_not_empty(self):
        items = _all_prompts()
        self.assertGreaterEqual(len(items), 3, "提示词库至少要有 3 条")

    def test_ids_unique_and_slug_like(self):
        ids = [p["id"] for p in _all_prompts()]
        self.assertEqual(len(ids), len(set(ids)), "id 必须唯一")
        for i in ids:
            self.assertRegex(i, r"^[a-z0-9][a-z0-9-]{2,63}$", f"id 不合规：{i}")

    def test_granularity_values_known(self):
        for p in _all_prompts():
            self.assertIn(p["scope"]["granularity"], GRANULARITIES,
                          f"{p['id']} 的 granularity 非法")

    def test_source_text_preserved_and_substantial(self):
        """原文必须足够长 —— 抓取失败/被截断会立刻暴露。"""
        for p in _all_prompts():
            self.assertGreaterEqual(len(original_text(p)), 20, f"{p['id']} 原文过短")

    def test_source_has_readable_visibility_and_url(self):
        for p in _all_prompts():
            src = p["source"]
            self.assertTrue(src["url"].startswith("http"), f"{p['id']} url 非 http(s)")
            self.assertIn(src["visibility"], ("public-readable", "public-preview"),
                          f"{p['id']} 可见性应为公开可读")
            self.assertRegex(src["retrievedAt"], r"^\d{4}-\d{2}-\d{2}$")

    def test_enhanced_never_equals_source(self):
        """增强版必须相对原文有增量，且必须给出 rationale。"""
        for p in _all_prompts():
            et = p.get("enhancedText")
            if not et:
                continue
            self.assertNotEqual(et["text"], original_text(p),
                                f"{p['id']} 增强版与原文相同")
            self.assertGreaterEqual(len(et.get("rationale", "")), 10,
                                    f"{p['id']} 增强版缺 rationale")

    def test_enhanced_contains_source_core_when_present(self):
        """增强版应是原文的增量：原文里最长的句子应仍能在增强版中找到。"""
        for p in _all_prompts():
            et = p.get("enhancedText")
            if not et:
                continue
            sents = [s.strip() for s in original_text(p).split(".") if len(s.strip()) > 30]
            if not sents:
                continue
            longest = max(sents, key=len)
            self.assertIn(longest.rstrip("."), et["text"],
                          f"{p['id']} 增强版丢失了原文主干句")

    def test_source_text_declares_lang_and_extraction(self):
        """原文必须自述语言与提取方式 —— 抓取链路是否可靠要能被看出来。"""
        for p in _all_prompts():
            st = p["sourceText"]
            self.assertIn(st["lang"], ("zh", "en", "mixed"),
                          f"{p['id']} lang 非法")
            self.assertGreaterEqual(len(st.get("extraction", "")), 10,
                                    f"{p['id']} 缺 extraction 说明")

    def test_granularity_matches_entry_intent(self):
        """粒度必须与条目用途相符，防止把手绘风格条目标成 full-scene。"""
        by_id = {p["id"]: p for p in _all_prompts()}
        self.assertEqual(
            by_id["astra-handdrawn-vector-explainer"]["scope"]["granularity"],
            "style-and-look")
        self.assertEqual(
            by_id["fable-52-handpainted-art-history-speedrun"]["scope"]["granularity"],
            "style-and-look")
        self.assertEqual(
            by_id["astra-isometric-fantasy-game-scene"]["scope"]["granularity"],
            "full-scene")
        self.assertEqual(
            by_id["astra-retro-rpg-voxel-bonfire"]["scope"]["granularity"],
            "full-scene")

    def test_provenance_present(self):
        for p in _all_prompts():
            self.assertTrue(p.get("provenance", "").strip(),
                            f"{p['id']} 缺 provenance")

    def test_model_version_flag_is_bool(self):
        for p in _all_prompts():
            self.assertIsInstance(p["model"]["versionVerified"], bool)


class TestVerify(unittest.TestCase):
    """校验器自身的判定能力。"""

    def test_verify_clean_repo_has_no_errors(self):
        rep = verify(PROMPTS_DIR)
        self.assertEqual(rep.errors, [], "仓库自身校验必须零错误")
        self.assertGreater(rep.passed, 0)

    def test_verify_empty_dir_reports_error(self):
        with tempfile.TemporaryDirectory() as td:
            rep = verify(Path(td))
            self.assertTrue(rep.errors, "空目录必须报错")


class TestRenderer(unittest.TestCase):
    """参数化渲染行为。"""

    def test_render_all_prompts_succeeds(self):
        for p in _all_prompts():
            out = render_prompt(p["id"], prompts_dir=PROMPTS_DIR)
            self.assertGreater(len(out), 20, f"{p['id']} 渲染结果过短")
            self.assertNotIn("{", out, f"{p['id']} 渲染后仍有未解析占位符")

    def test_override_applied(self):
        out = render_prompt("astra-isometric-fantasy-game-scene",
                            overrides={"artStyle": "hand-painted"},
                            prompts_dir=PROMPTS_DIR)
        self.assertIn("hand-painted", out)
        self.assertNotIn("voxel-ish", out.split("\n\n---")[0])

    def test_unknown_override_raises(self):
        with self.assertRaises(PromptLibError):
            render_prompt("astra-isometric-fantasy-game-scene",
                          overrides={"noSuchParam": "x"},
                          prompts_dir=PROMPTS_DIR)

    def test_original_mode_excludes_enhancement(self):
        p = get_prompt("fable-52-handpainted-art-history-speedrun", PROMPTS_DIR)
        out = PromptRenderer(p).render(use_enhanced=False)
        self.assertNotIn("enhancedText", out)

    def test_enhanced_mode_marks_enhancement(self):
        p = get_prompt("fable-52-handpainted-art-history-speedrun", PROMPTS_DIR)
        out = PromptRenderer(p).render(use_enhanced=True)
        self.assertIn("enhancedText", out)

    def test_no_double_punctuation(self):
        """参数默认值自带句点时，模板不得拼出 '..'。"""
        for p in _all_prompts():
            out = render_prompt(p["id"], prompts_dir=PROMPTS_DIR)
            self.assertNotIn("..", out.replace("...", ""),
                             f"{p['id']} 渲染出现重复句点")

    def test_section_extraction(self):
        p = get_prompt("astra-retro-rpg-voxel-bonfire", PROMPTS_DIR)
        sec = extract_section(original_text(p), 2)
        self.assertIn("Forest Environment", sec)
        self.assertNotIn("### 2.", sec, "抽节不应包含标题行")

    def test_section_missing_raises(self):
        with self.assertRaises(PromptLibError):
            extract_section("no sections here", 9)

    def test_section_params_render_real_content(self):
        """声明为 section 的参数必须渲染出真实原文，不能是占位说明。"""
        p = get_prompt("astra-retro-rpg-voxel-bonfire", PROMPTS_DIR)
        out = PromptRenderer(p).render()
        self.assertIn("Forest Environment", out)
        self.assertNotIn("取 sourceText 第", out)


class TestSearch(unittest.TestCase):
    """检索行为。"""

    def test_search_by_tag(self):
        res = search(tag="astra", prompts_dir=PROMPTS_DIR)
        self.assertTrue(res)
        for r in res:
            self.assertIn("astra", r["tags"])

    def test_search_by_granularity(self):
        res = search(granularity="full-scene", prompts_dir=PROMPTS_DIR)
        self.assertTrue(res)
        for r in res:
            self.assertEqual(r["scope"]["granularity"], "full-scene")

    def test_search_by_model(self):
        res = search(model="fable", prompts_dir=PROMPTS_DIR)
        self.assertTrue(res)

    def test_search_invalid_granularity_raises(self):
        with self.assertRaises(PromptLibError):
            search(granularity="nope", prompts_dir=PROMPTS_DIR)

    def test_search_empty_result_is_empty_list(self):
        self.assertEqual(search(query="zzzzz-not-present-zzzzz",
                                prompts_dir=PROMPTS_DIR), [])


class TestCLI(unittest.TestCase):
    """CLI 行为 —— 消费端必须能从任意目录调用。"""

    def _run(self, *args):
        r = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parent / "prompt_lib.py"),
             *args],
            capture_output=True, text=True, cwd=str(REPO_ROOT))
        return r

    def test_verify_via_cli(self):
        r = self._run("verify")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("错误 0", r.stdout)

    def test_prompts_dir_flag_allows_any_cwd(self):
        """消费端只下载少量文件时，用 --prompts-dir 指定目录即可。"""
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "prompts"
            shutil.copytree(PROMPTS_DIR, dst)
            r = subprocess.run(
                [sys.executable,
                 str(Path(__file__).resolve().parent / "prompt_lib.py"),
                 "--prompts-dir", str(dst), "verify"],
                capture_output=True, text=True, cwd=td)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("错误 0", r.stdout)

    def test_prompts_dir_missing_is_clean_error(self):
        r = subprocess.run(
            [sys.executable,
             str(Path(__file__).resolve().parent / "prompt_lib.py"),
             "--prompts-dir", "/nonexistent/prompts", "verify"],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("不存在", r.stderr)

    def test_render_via_cli_with_override(self):
        r = self._run("render", "astra-isometric-fantasy-game-scene",
                      "--set", "artStyle=hand-painted")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("hand-painted", r.stdout)

    def test_render_original_via_cli_is_verbatim(self):
        r = self._run("render", "fable-52-handpainted-art-history-speedrun",
                      "--original")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("Create a 15-second high-speed art history"))

    def test_bad_set_syntax_is_clean_error(self):
        r = self._run("render", "astra-isometric-fantasy-game-scene",
                      "--set", "noEqualsSign")
        self.assertEqual(r.returncode, 2)
        self.assertIn("KEY=VALUE", r.stderr)


class TestMutations(unittest.TestCase):
    """变异测试：每个变异都必须被校验器抓住。"""

    def _mutate_and_expect_error(self, mutate):
        """在临时目录里施加变异，断言校验器报错。"""
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "prompts"
            shutil.copytree(PROMPTS_DIR, dst)
            targets = sorted(dst.glob("*/prompt.json"))
            self.assertTrue(targets, "没有可变异的条目")
            target = targets[0]
            data = json.loads(target.read_text(encoding="utf-8"))
            mutate(data)
            target.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                              encoding="utf-8")
            rep = verify(dst)
            self.assertTrue(rep.errors,
                            f"变异未被校验器捕获：{mutate.__doc__ or mutate}")

    def test_m01_missing_required_field(self):
        def m(d):
            d.pop("sourceText", None)
        self._mutate_and_expect_error(m)

    def test_m02_source_text_too_short(self):
        def m(d):
            d["sourceText"]["text"] = "short"
        self._mutate_and_expect_error(m)

    def test_m03_unknown_top_level_field(self):
        def m(d):
            d["totallyUnknownField"] = "x"
        self._mutate_and_expect_error(m)

    def test_m04_bad_granularity_enum(self):
        def m(d):
            d["scope"]["granularity"] = "not-a-real-granularity"
        self._mutate_and_expect_error(m)

    def test_m05_bad_visibility_enum(self):
        def m(d):
            d["source"]["visibility"] = "totally-private"
        self._mutate_and_expect_error(m)

    def test_m06_template_placeholder_not_declared(self):
        def m(d):
            d["template"]["template"] = "Hello {undeclaredParam} world"
        self._mutate_and_expect_error(m)

    def test_m07_section_param_points_to_missing_section(self):
        def m(d):
            for name, spec in d.get("template", {}).get("params", {}).items():
                if "section" in spec:
                    spec["section"] = 99
                    return
            d["template"]["template"] = "x {s} y"
            d["template"]["params"]["s"] = {"section": 99, "description": "missing"}
        self._mutate_and_expect_error(m)

    def test_m08_enhanced_equals_source(self):
        def m(d):
            d["enhancedText"] = {"text": d["sourceText"]["text"],
                                 "rationale": "just a copy, should be rejected"}
        self._mutate_and_expect_error(m)

    def test_m09_enhanced_missing_rationale(self):
        def m(d):
            d["enhancedText"] = {"text": "a genuinely different enhanced body text here"}
        self._mutate_and_expect_error(m)

    def test_m10_duplicate_id(self):
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "prompts"
            shutil.copytree(PROMPTS_DIR, dst)
            targets = sorted(dst.glob("*/prompt.json"))
            first = json.loads(targets[0].read_text(encoding="utf-8"))
            second = json.loads(targets[1].read_text(encoding="utf-8"))
            second["id"] = first["id"]
            targets[1].write_text(json.dumps(second, ensure_ascii=False, indent=2),
                                  encoding="utf-8")
            rep = verify(dst)
            self.assertTrue(rep.errors, "重复 id 必须被捕获")

    def test_m11_bad_json_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "prompts"
            shutil.copytree(PROMPTS_DIR, dst)
            targets = sorted(dst.glob("*/prompt.json"))
            targets[0].write_text("{not json", encoding="utf-8")
            rep = verify(dst)
            self.assertTrue(rep.errors, "坏 JSON 必须被捕获")

    def test_m12_missing_source_url(self):
        def m(d):
            d["source"].pop("url", None)
        self._mutate_and_expect_error(m)

    def test_m13_bad_retrieved_at_format(self):
        def m(d):
            d["source"]["retrievedAt"] = "2026/12/20"
        self._mutate_and_expect_error(m)

    def test_m14_tags_not_slug(self):
        def m(d):
            d["tags"] = ["Not A Slug!"]
        self._mutate_and_expect_error(m)


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
