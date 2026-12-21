#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LangCore 角色包解析器自测 —— 纯 Python fixture，不依赖任何真实资产。

为什么单独一个文件
------------------
LangCore 与 Cubism 是**两种不同的容器**，解析器也不共用实现，
因此测试也必须分开 —— 把 LangCore 的用例塞进 Cubism 的测试文件里
会让两个格式的失败原因混在一起，难以定位。

每个 fixture 对应一种**真实存在的**结构变体：
  L1  标准角色包（rig.json + parts/*.png + avatar.png）
  L2  ``parts[].src`` 写引擎仓库内路径（./characters/<id>/parts/x.png）
  L3  ``parts[].src`` 只写文件名（x.png）
  L4  引用缺失的部件 → 必须报错
  L5  rig schema 不是 2 → 必须报错
  L6  parts 为空 → 必须报错
  L7  重复 zIndex → 必须报错（渲染顺序冲突）
  L8  元文件（LICENSE.md / avatar.png）不算孤儿
  L9  部件 id 重复 → 必须报错
  L10 缺少 rig.json → 必须报错
  L11 rig.json 非 JSON → 必须报错
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from langcore_parser import (  # noqa: E402
    LangCoreError,
    detect_langcore_pack,
    parse_langcore_pack,
    validate_langcore_pack,
)


def _png() -> bytes:
    """最小合法 PNG（1x1 透明）。"""
    import base64
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
        "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    )


def _write(p: Path, data: bytes) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


def _rig(parts, schema=2, version="1.0.0", canvas=(1152, 1536)):
    return {
        "schema": schema,
        "modelName": "Test",
        "version": version,
        "canvasWidth": canvas[0],
        "canvasHeight": canvas[1],
        "headPivot": [576, 420],
        "parts": parts,
    }


def _part(pid, src, z=0, group="face"):
    return {
        "id": pid,
        "name": pid,
        "nameZh": pid,
        "group": group,
        "zIndex": z,
        "pivot": [576, 420],
        "meshCols": 16,
        "meshRows": 18,
        "src": src,
        "bounds": {"x": 0, "y": 0, "w": 100, "h": 100},
        "visible": True,
        "opacity": 1,
    }


class TestLangCoreParser(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "pack"
        self.pkg.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    # ── L1 标准布局 ──
    def test_standard_pack(self):
        _write(self.pkg / "rig.json",
               json.dumps(_rig([_part("face_base", "parts/face_base.png")])).encode())
        _write(self.pkg / "parts" / "face_base.png", _png())
        f = parse_langcore_pack(self.pkg)
        self.assertEqual(f["format"], "langcore")
        self.assertEqual(f["rigSchema"], 2)
        self.assertEqual(f["partCount"], 1)
        self.assertEqual(f["missingCount"], 0)
        self.assertEqual(f["orphanCount"], 0)
        self.assertEqual(f["canvas"], [1152, 1536])

    # ── L2 引擎仓库内路径 ──
    def test_engine_repo_path(self):
        """src 写 ./characters/<id>/parts/x.png —— 必须能回退解析。"""
        _write(self.pkg / "rig.json", json.dumps(_rig([
            _part("whale_tail", "./characters/ai-deepseek/parts/whale_tail.png"),
        ])).encode())
        _write(self.pkg / "parts" / "whale_tail.png", _png())
        f = parse_langcore_pack(self.pkg)
        self.assertEqual(f["missingCount"], 0, f["missingFiles"])
        self.assertEqual(f["referencedCount"], 1)

    # ── L3 只写文件名 ──
    def test_bare_filename(self):
        _write(self.pkg / "rig.json",
               json.dumps(_rig([_part("nose", "nose.png")])).encode())
        _write(self.pkg / "parts" / "nose.png", _png())
        f = parse_langcore_pack(self.pkg)
        self.assertEqual(f["missingCount"], 0, f["missingFiles"])

    # ── L4 引用缺失 ──
    def test_missing_part(self):
        _write(self.pkg / "rig.json",
               json.dumps(_rig([_part("ghost", "parts/ghost.png")])).encode())
        v = validate_langcore_pack(self.pkg)
        self.assertFalse(v["ok"])
        self.assertTrue(any("引用缺失" in e for e in v["errors"]), v["errors"])

    # ── L5 schema 错 ──
    def test_bad_schema(self):
        _write(self.pkg / "rig.json",
               json.dumps(_rig([_part("a", "parts/a.png")], schema=1)).encode())
        with self.assertRaises(LangCoreError):
            parse_langcore_pack(self.pkg)

    # ── L6 parts 空 ──
    def test_empty_parts(self):
        _write(self.pkg / "rig.json", json.dumps(_rig([])).encode())
        with self.assertRaises(LangCoreError):
            parse_langcore_pack(self.pkg)

    # ── L7 zIndex 冲突 ──
    def test_duplicate_zindex(self):
        _write(self.pkg / "rig.json", json.dumps(_rig([
            _part("a", "parts/a.png", z=0), _part("b", "parts/b.png", z=0),
        ])).encode())
        _write(self.pkg / "parts" / "a.png", _png())
        _write(self.pkg / "parts" / "b.png", _png())
        v = validate_langcore_pack(self.pkg)
        self.assertFalse(v["ok"])
        self.assertTrue(any("zIndex 冲突" in e for e in v["errors"]), v["errors"])

    # ── L8 元文件不算孤儿 ──
    def test_meta_files_not_orphan(self):
        """LICENSE.md / avatar.png / README.md 本来就不被 rig 引用。"""
        _write(self.pkg / "rig.json",
               json.dumps(_rig([_part("a", "parts/a.png")])).encode())
        _write(self.pkg / "parts" / "a.png", _png())
        _write(self.pkg / "LICENSE.md", b"# license")
        _write(self.pkg / "avatar.png", _png())
        _write(self.pkg / "README.md", b"# readme")
        f = parse_langcore_pack(self.pkg)
        self.assertEqual(f["orphanCount"], 0, f["orphanFiles"])

    # ── L9 部件 id 重复 ──
    def test_duplicate_part_id(self):
        _write(self.pkg / "rig.json", json.dumps(_rig([
            _part("dup", "parts/a.png", z=0), _part("dup", "parts/b.png", z=1),
        ])).encode())
        _write(self.pkg / "parts" / "a.png", _png())
        _write(self.pkg / "parts" / "b.png", _png())
        v = validate_langcore_pack(self.pkg)
        self.assertFalse(v["ok"])
        self.assertTrue(any("id 重复" in e for e in v["errors"]), v["errors"])

    # ── L10 缺 rig.json ──
    def test_missing_rig(self):
        with self.assertRaises(LangCoreError):
            parse_langcore_pack(self.pkg)

    # ── L11 rig.json 非 JSON ──
    def test_broken_json(self):
        _write(self.pkg / "rig.json", b"{not json")
        with self.assertRaises(LangCoreError):
            parse_langcore_pack(self.pkg)

    # ── 探测 ──
    def test_detect(self):
        self.assertFalse(detect_langcore_pack(self.pkg))
        _write(self.pkg / "rig.json", json.dumps(_rig([])).encode())
        self.assertTrue(detect_langcore_pack(self.pkg))

    # ── 相对路径包目录 ──
    def test_relative_pkg_dir(self):
        """pkg_dir 传相对路径也必须正常工作（归档内实跑场景）。"""
        import os
        _write(self.pkg / "rig.json",
               json.dumps(_rig([_part("a", "parts/a.png")])).encode())
        _write(self.pkg / "parts" / "a.png", _png())
        cwd = os.getcwd()
        try:
            os.chdir(self.pkg.parent)
            f = parse_langcore_pack(Path("pack"))
            self.assertEqual(f["missingCount"], 0, f["missingFiles"])
            self.assertEqual(f["orphanCount"], 0, f["orphanFiles"])
        finally:
            os.chdir(cwd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
