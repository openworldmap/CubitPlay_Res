#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Live2D 解析器自测 —— 用纯 Python 构造 fixture，不依赖任何真实资产。

为什么必须有：格式解析器没有 fixture 就是负债。一个只认识单一导出器
结构的解析器，会把其它导出的合法模型误报成「空壳」（这正是 VRM 四变体
教训的同构重演）。

每个 fixture 对应一种**真实存在的**结构变体：
  F1  Cubism 3 标准布局（VRoid/Cubism 官方导出）
  F2  FileReferences.Motions 为 dict[group] -> list[{File, Sound}]
  F3  FileReferences.Expressions 为 list[{Name, File}]
  F4  Cubism 2 布局（.model.json + .moc）
  F5  引用了缺失文件 → 必须报错
  F6  moc 魔数错误 → 必须报错
  F7  目录里有未被引用的孤儿文件 → 只警告不失败
  F8  主文件非 JSON → 必须报错
  F9  引用越界（../）→ 必须报错
  F10 多主文件 → 必须要求显式指定
  F11 BOM + 嵌套 UserData 引用收集
  F12 纹理为绝对路径/空引用等边界
"""

import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from live2d_parser import (  # noqa: E402
    Live2DError, parse_live2d_package, validate_live2d_package,
)


def _moc3(version: int = 3, magic: bytes = b"MOC3") -> bytes:
    return magic + struct.pack("<H", version) + b"\x00" * 60


def _moc2(magic: bytes = b"MOC\x00") -> bytes:
    return magic + b"\x00" * 60


def _png() -> bytes:
    """最小合法 PNG（1x1 灰度）。"""
    import zlib
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    idat = zlib.compress(b"\x00\x00")
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    return (sig + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat)
            + chunk(b"IEND", b""))


def _write(p: Path, data: bytes) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


class TestCubism3Standard(unittest.TestCase):
    """F1/F2/F3/F11: Cubism 3 标准布局"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "model"
        self.pkg.mkdir()
        doc = {
            "Version": 3,
            "FileReferences": {
                "Moc": "hiyori.moc3",
                "Textures": ["hiyori_tex_00.png"],
                "Physics": "hiyori.physics3.json",
                "Motions": {
                    "Idle": [{"File": "idle.motion3.json"}],
                    "TapBody": [
                        {"File": "tap.motion3.json", "Sound": "tap.moc3"},
                        {"File": "tap2.motion3.json"},
                    ],
                },
                "Expressions": [
                    {"Name": "f01", "File": "f01.exp3.json"},
                    {"Name": "f02", "File": "f02.exp3.json"},
                ],
                "UserData": [{"File": "hiyori.cdi3.json", "Name": "x"}],
                "DisplayInfo": "meta",
            },
            "Parameters": [{"Id": "Param1", "Name": "x"}],
        }
        _write(self.pkg / "hiyori.model3.json",
               json.dumps(doc, ensure_ascii=False).encode("utf-8"))
        _write(self.pkg / "hiyori.moc3", _moc3())
        _write(self.pkg / "hiyori_tex_00.png", _png())
        _write(self.pkg / "hiyori.physics3.json", b"{}")
        _write(self.pkg / "idle.motion3.json", b"{}")
        _write(self.pkg / "tap.motion3.json", b"{}")
        _write(self.pkg / "tap2.motion3.json", b"{}")
        _write(self.pkg / "tap.moc3", _moc3())
        _write(self.pkg / "f01.exp3.json", b"{}")
        _write(self.pkg / "f02.exp3.json", b"{}")
        _write(self.pkg / "hiyori.cdi3.json", b"{}")

    def tearDown(self):
        self.tmp.cleanup()

    def test_parse_counts(self):
        f = parse_live2d_package(self.pkg)
        self.assertEqual(f["cubismGeneration"], 3)
        self.assertEqual(f["version"], 3)
        c = f["counts"]
        self.assertEqual(c["textures"], 1)
        self.assertEqual(c["motions"], 3)          # 去重后的文件数
        self.assertEqual(c["motionSlots"], 3)       # 槽位总数: Idle 1 + TapBody 2
        self.assertEqual(c["expressions"], 2)
        self.assertEqual(c["physics"], 1)
        self.assertEqual(c["userdata"], 1)
        self.assertEqual(c["parameters"], 1)

    def test_no_missing_no_orphan(self):
        f = parse_live2d_package(self.pkg)
        self.assertEqual(f["missingCount"], 0)
        self.assertEqual(f["orphanCount"], 0)

    def test_validate_ok(self):
        r = validate_live2d_package(self.pkg)
        self.assertTrue(r["ok"], r["errors"])
        self.assertEqual(r["errors"], [])

    def test_moc_magic_verified(self):
        f = parse_live2d_package(self.pkg)
        self.assertEqual(f["mocInfo"]["moc3"]["magic"], "MOC3")
        self.assertEqual(f["mocInfo"]["moc3"]["version"], 3)

    def test_sound_reference_counted_as_moc(self):
        """tap.moc3 是动作附带的音效 moc，必须被当作 moc3 角色统计。"""
        f = parse_live2d_package(self.pkg)
        self.assertIn("tap.moc3", f["roles"].get("moc3", []))


class TestCubism2(unittest.TestCase):
    """F4: Cubism 2 布局"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "m2"
        self.pkg.mkdir()
        doc = {"Version": 2, "FileReferences": {"Moc": "old.moc",
                                               "Textures": ["old.png"]}}
        _write(self.pkg / "old.model.json", json.dumps(doc).encode())
        _write(self.pkg / "old.moc", _moc2())
        _write(self.pkg / "old.png", _png())

    def tearDown(self):
        self.tmp.cleanup()

    def test_generation_2(self):
        f = parse_live2d_package(self.pkg)
        self.assertEqual(f["cubismGeneration"], 2)
        self.assertEqual(f["mocInfo"]["moc2"]["magic"], "MOC")
        self.assertTrue(validate_live2d_package(self.pkg)["ok"])


class TestFailureModes(unittest.TestCase):
    """F5/F6/F8/F9/F10: 必须真的失败"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "m"
        self.pkg.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _base(self):
        doc = {"Version": 3, "FileReferences": {
            "Moc": "a.moc3", "Textures": ["a.png"]}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        _write(self.pkg / "a.moc3", _moc3())
        _write(self.pkg / "a.png", _png())

    def test_missing_referenced_file_fails(self):
        self._base()
        os.remove(self.pkg / "a.png")
        r = validate_live2d_package(self.pkg)
        self.assertFalse(r["ok"])
        self.assertTrue(any("缺失" in e for e in r["errors"]), r["errors"])

    def test_bad_moc_magic_fails(self):
        self._base()
        _write(self.pkg / "a.moc3", _moc3(magic=b"XXXX"))
        r = validate_live2d_package(self.pkg)
        self.assertFalse(r["ok"])
        self.assertTrue(any("MOC3" in e for e in r["errors"]), r["errors"])

    def test_invalid_json_fails(self):
        self._base()
        _write(self.pkg / "a.model3.json", b"{not json")
        r = validate_live2d_package(self.pkg)
        self.assertFalse(r["ok"])
        self.assertTrue(any("JSON" in e for e in r["errors"]), r["errors"])

    def test_path_traversal_rejected(self):
        self._base()
        doc = {"Version": 3, "FileReferences": {
            "Moc": "../../etc/passwd", "Textures": ["a.png"]}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        with self.assertRaises(Live2DError):
            parse_live2d_package(self.pkg)

    def test_multiple_main_files_requires_explicit(self):
        self._base()
        doc = {"Version": 3, "FileReferences": {
            "Moc": "a.moc3", "Textures": ["a.png"]}}
        _write(self.pkg / "b.model3.json", json.dumps(doc).encode())
        with self.assertRaises(Live2DError) as cm:
            parse_live2d_package(self.pkg)
        self.assertIn("显式指定", str(cm.exception))
        # 显式指定后应当正常
        f = parse_live2d_package(self.pkg, "b.model3.json")
        self.assertEqual(f["mainFile"], "b.model3.json")

    def test_no_moc_fails(self):
        doc = {"Version": 3, "FileReferences": {"Textures": ["a.png"]}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        _write(self.pkg / "a.png", _png())
        r = validate_live2d_package(self.pkg)
        self.assertFalse(r["ok"])
        self.assertTrue(any("moc" in e.lower() for e in r["errors"]), r["errors"])

    def test_no_texture_fails(self):
        doc = {"Version": 3, "FileReferences": {"Moc": "a.moc3"}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        _write(self.pkg / "a.moc3", _moc3())
        r = validate_live2d_package(self.pkg)
        self.assertFalse(r["ok"])
        self.assertTrue(any("纹理" in e for e in r["errors"]), r["errors"])

    def test_empty_referenced_file_fails(self):
        self._base()
        _write(self.pkg / "a.png", b"")
        r = validate_live2d_package(self.pkg)
        self.assertFalse(r["ok"])
        self.assertTrue(any("为空" in e for e in r["errors"]), r["errors"])


class TestWarnings(unittest.TestCase):
    """F7: 孤儿文件只警告，不失败"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "m"
        self.pkg.mkdir()
        doc = {"Version": 3, "FileReferences": {
            "Moc": "a.moc3", "Textures": ["a.png"]}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        _write(self.pkg / "a.moc3", _moc3())
        _write(self.pkg / "a.png", _png())
        _write(self.pkg / "legacy_old.moc3", _moc3())

    def tearDown(self):
        self.tmp.cleanup()

    def test_orphan_is_warning_not_error(self):
        r = validate_live2d_package(self.pkg)
        self.assertTrue(r["ok"], r["errors"])
        self.assertTrue(any("孤儿" in w or "未被引用" in w for w in r["warnings"]),
                        r["warnings"])

    def test_missing_motions_is_warning(self):
        r = validate_live2d_package(self.pkg)
        self.assertTrue(any("动作" in w for w in r["warnings"]), r["warnings"])


class TestBomAndNesting(unittest.TestCase):
    """F11: BOM 与嵌套引用收集"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "m"
        self.pkg.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_bom_is_tolerated(self):
        doc = {"Version": 3, "FileReferences": {
            "Moc": "a.moc3", "Textures": ["a.png"]}}
        _write(self.pkg / "a.model3.json",
               b"\xef\xbb\xbf" + json.dumps(doc).encode())
        _write(self.pkg / "a.moc3", _moc3())
        _write(self.pkg / "a.png", _png())
        f = parse_live2d_package(self.pkg)
        self.assertEqual(f["counts"]["textures"], 1)

    def test_nested_sound_ref_collected(self):
        doc = {"Version": 3, "FileReferences": {
            "Moc": "a.moc3", "Textures": ["a.png"],
            "Motions": {"Idle": [{"File": "m.motion3.json", "Sound": "s.moc3"}]}}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        _write(self.pkg / "a.moc3", _moc3())
        _write(self.pkg / "a.png", _png())
        _write(self.pkg / "m.motion3.json", b"{}")
        _write(self.pkg / "s.moc3", _moc3())
        f = parse_live2d_package(self.pkg)
        self.assertIn("s.moc3", f["referencedFiles"])
        self.assertEqual(f["missingCount"], 0)

    def test_display_info_not_treated_as_file(self):
        """DisplayInfo 是自由文本，不能被当成引用文件。"""
        doc = {"Version": 3, "FileReferences": {
            "Moc": "a.moc3", "Textures": ["a.png"],
            "DisplayInfo": "some free text"}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        _write(self.pkg / "a.moc3", _moc3())
        _write(self.pkg / "a.png", _png())
        f = parse_live2d_package(self.pkg)
        self.assertNotIn("some free text", f["referencedFiles"])
        self.assertEqual(f["missingCount"], 0)


class TestNoMainFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "m"
        self.pkg.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_empty_dir_raises(self):
        with self.assertRaises(Live2DError) as cm:
            parse_live2d_package(self.pkg)
        self.assertIn("没有", str(cm.exception))

    def test_nonexistent_dir_raises(self):
        with self.assertRaises(Live2DError):
            parse_live2d_package(self.pkg / "nope")


class TestVTubeStudioManifest(unittest.TestCase):
    """VTube Studio ``manifest.json`` 的表情/动作登记。

    真实案例（``Andersen216/dsh-whale-girl-live2d``）：
    ``model3.json`` 的 ``FileReferences.Expressions`` **是空的**，
    43 个表情全部只登记在 ``manifest.json`` 里 —— 只读 model3.json
    会把它们全部误判成孤儿文件。
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "m"
        self.pkg.mkdir()
        (self.pkg / "expressions").mkdir()
        (self.pkg / "motions").mkdir()
        _write(self.pkg / "a.moc3", _moc3())
        _write(self.pkg / "a.png", _png())
        _write(self.pkg / "expressions" / "love.exp3.json",
               b'{"Type":"Live2D Expression","Parameters":[]}')
        _write(self.pkg / "motions" / "idle.motion3.json",
               b'{"Version":3,"Meta":{"Duration":2.0},"Curves":[]}')

    def _write_main(self, with_expressions=False):
        fr = {"Moc": "a.moc3", "Textures": ["a.png"]}
        if with_expressions:
            fr["Expressions"] = [{"Name": "love",
                                  "File": "expressions/love.exp3.json"}]
        doc = {"Version": 3, "FileReferences": fr}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())

    def _write_vtube_manifest(self, motion_path, expr_path):
        doc = {
            "version": 1, "model": "a",
            "displayName": "T",
            "url": "a.model3.json",
            "motions": {"idle": {"group": "idle", "file": motion_path}},
            "expressions": {"love": {"file": expr_path}},
        }
        _write(self.pkg / "manifest.json", json.dumps(doc).encode())

    def test_vtube_expressions_are_counted(self):
        self._write_main(with_expressions=False)
        self._write_vtube_manifest("idle.motion3.json",
                                   "expressions/love.exp3.json")
        f = parse_live2d_package(self.pkg)
        self.assertEqual(f["counts"]["expressions"], 1)
        self.assertEqual(f["missingCount"], 0, f["missingFiles"])
        self.assertEqual(f["vtubeManifest"], "manifest.json")

    def test_vtube_motion_path_without_prefix(self):
        """清单里动作路径可能**不带** motions/ 前缀 —— 必须能定位到实际文件。"""
        self._write_main()
        self._write_vtube_manifest("idle.motion3.json",
                                   "expressions/love.exp3.json")
        f = parse_live2d_package(self.pkg)
        self.assertEqual(f["missingCount"], 0, f["missingFiles"])
        self.assertIn("motions/idle.motion3.json", f["referencedFiles"])

    def test_vtube_manifest_not_applied_when_absent(self):
        self._write_main()
        f = parse_live2d_package(self.pkg)
        self.assertIsNone(f["vtubeManifest"])


class TestDisplayInfoSemantics(unittest.TestCase):
    """``DisplayInfo`` 既可能指向 cdi3，也可能是一段自由文本。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = Path(self.tmp.name) / "m"
        self.pkg.mkdir()

    def test_display_info_pointing_to_cdi3(self):
        _write(self.pkg / "a.moc3", _moc3())
        _write(self.pkg / "a.png", _png())
        _write(self.pkg / "a.cdi3.json", b'{"Parameters":[]}')
        doc = {"Version": 3, "FileReferences": {
            "Moc": "a.moc3", "Textures": ["a.png"],
            "DisplayInfo": "a.cdi3.json"}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        f = parse_live2d_package(self.pkg)
        self.assertIn("a.cdi3.json", f["referencedFiles"])
        self.assertEqual(f["orphanCount"], 0, f["orphanFiles"])

    def test_userdata_meta_not_treated_as_file(self):
        """UserData 条目里的嵌套 meta 不得被误当作文件引用。"""
        _write(self.pkg / "a.moc3", _moc3())
        _write(self.pkg / "a.png", _png())
        _write(self.pkg / "a.cdi3.json", b'{"Parameters":[]}')
        doc = {"Version": 3, "FileReferences": {
            "Moc": "a.moc3", "Textures": ["a.png"],
            "UserData": [{"File": "a.cdi3.json", "Name": "x",
                          "meta": {"Moc": "not-a-file"}}]}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        f = parse_live2d_package(self.pkg)
        self.assertNotIn("not-a-file", f["referencedFiles"])
        self.assertEqual(f["missingCount"], 0, f["missingFiles"])


class TestRelativePathPackage(unittest.TestCase):
    """``pkg_dir`` 传相对路径时也必须正常工作。

    真实踩坑：归档内实跑验证时用相对路径调解析器，
    孤儿文件集合运算混用了相对/绝对路径，导致
    ``relative_to()`` 抛 ValueError。
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.pkg = self.base / "m"
        self.pkg.mkdir()
        doc = {"Version": 3, "FileReferences": {
            "Moc": "a.moc3", "Textures": ["a.png"]}}
        _write(self.pkg / "a.model3.json", json.dumps(doc).encode())
        _write(self.pkg / "a.moc3", _moc3())
        _write(self.pkg / "a.png", _png())

    def test_relative_pkg_dir(self):
        import os
        cwd = os.getcwd()
        try:
            os.chdir(self.base)
            f = parse_live2d_package(Path("m"))
            self.assertEqual(f["missingCount"], 0, f["missingFiles"])
            self.assertEqual(f["orphanCount"], 0, f["orphanFiles"])
        finally:
            os.chdir(cwd)

    def test_absolute_pkg_dir(self):
        f = parse_live2d_package(self.pkg)
        self.assertEqual(f["missingCount"], 0, f["missingFiles"])
        self.assertEqual(f["orphanCount"], 0, f["orphanFiles"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
