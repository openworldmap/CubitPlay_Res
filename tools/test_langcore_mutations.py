#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LangCore 子系统变异测试 —— 注入故障，断言校验器**真的**能抓到。

为什么需要变异测试
------------------
「校验器能通过」不说明任何事 —— 一个什么都不检查的校验器也能全绿。
变异测试注入**具体故障**，要求校验器**必须失败**，否则说明该项检查是摆设。

与 Cubism 变异测试分开
----------------------
两个格式的校验器实现不同、故障模式也不同，混在一起会让失败原因难定位。

每个变异注入一种故障：
  M1  基线：干净包必须全绿
  M2  缺部件 PNG → 必须报错
  M3  rig schema 改成 1 → 必须报错
  M4  parts 清空 → 必须报错
  M5  重复 zIndex → 必须报错
  M6  重复部件 id → 必须报错
  M7  rig.json 损坏 → 必须报错
  M8  画布尺寸非法 → 必须报错
  M9  网格尺寸非法 → 必须报错
  M10 真实入库资产的 manifest 缺 format → 必须报错
  M11 真实入库资产的 manifest 缺 partCount → 必须报错
  M12 真实入库资产的 manifest 引用图不闭合 → 必须报错
  M13 full 资产的引用文件未落地 → 必须报错
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from langcore_parser import (  # noqa: E402
    LangCoreError,
    parse_langcore_pack,
    validate_langcore_pack,
)

PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        PASS.append(name)
        print("  PASS %s" % name)
    else:
        FAIL.append(name)
        print("  FAIL %s  -- %s" % (name, detail[:400]))


def _png() -> bytes:
    import base64
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
        "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    )


def make_pack(pkg: Path, parts=None, schema=2, canvas=(1152, 1536),
              version="1.0.0") -> Path:
    """造一个干净的角色包。"""
    pkg.mkdir(parents=True, exist_ok=True)
    if parts is None:
        parts = [{
            "id": "face_base", "name": "Face", "group": "face", "zIndex": 0,
            "pivot": [576, 420], "meshCols": 16, "meshRows": 18,
            "src": "parts/face_base.png",
            "bounds": {"x": 0, "y": 0, "w": 100, "h": 100},
            "visible": True, "opacity": 1,
        }]
    rig = {
        "schema": schema, "modelName": "Test", "version": version,
        "canvasWidth": canvas[0], "canvasHeight": canvas[1],
        "parts": parts,
    }
    (pkg / "rig.json").write_text(json.dumps(rig), encoding="utf-8")
    for p in parts:
        src = (p.get("src") or "").replace("./", "")
        if src.startswith("characters/"):
            src = src.split("/", 2)[-1]
        (pkg / src).parent.mkdir(parents=True, exist_ok=True)
        (pkg / src).write_bytes(_png())
    return pkg


def run_validate(repo: Path):
    cmd = [sys.executable, str(repo / "tools" / "validate.py"), "--strict"]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(repo))
    return r.returncode, r.stdout + r.stderr


def stage_real_asset(repo: Path, slug: str = "deepseek-chan-langcore") -> bool:
    """把本仓真实的 LangCore 资产铺到临时 repo。"""
    src = REPO_ROOT / "assets" / slug
    if not (src / "manifest.json").is_file():
        return False
    (repo / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, repo / "assets" / slug)
    return True


def stage_tools(repo: Path) -> None:
    (repo / "tools").mkdir(parents=True, exist_ok=True)
    (repo / "catalog" / "schemas").mkdir(parents=True, exist_ok=True)
    for f in ("validate.py",):
        shutil.copy2(REPO_ROOT / "tools" / f, repo / "tools" / f)
    shutil.copy2(REPO_ROOT / "catalog" / "schemas" / "asset-manifest.schema.json",
                 repo / "catalog" / "schemas" / "asset-manifest.schema.json")


# ══ M1 基线 ══
def mut_baseline():
    with tempfile.TemporaryDirectory() as td:
        pkg = make_pack(Path(td) / "pack")
        v = validate_langcore_pack(pkg)
        check("M1.1 干净包校验通过", v["ok"], str(v["errors"]))
        check("M1.2 无错误", not v["errors"], str(v["errors"]))
        check("M1.3 部件数 1", v["facts"]["partCount"] == 1)
        check("M1.4 引用闭合", v["facts"]["missingCount"] == 0)


# ══ M2 缺部件 PNG ══
def mut_missing_part_png():
    with tempfile.TemporaryDirectory() as td:
        pkg = make_pack(Path(td) / "pack")
        (pkg / "parts" / "face_base.png").unlink()
        v = validate_langcore_pack(pkg)
        check("M2 缺部件 PNG 被抓到", not v["ok"])
        check("M2b 错误提到引用缺失",
              any("引用缺失" in e for e in v["errors"]), str(v["errors"]))


# ══ M3 schema 错 ══
def mut_bad_schema():
    with tempfile.TemporaryDirectory() as td:
        pkg = make_pack(Path(td) / "pack", schema=1)
        try:
            parse_langcore_pack(pkg)
            check("M3 schema 错被拒绝", False, "没有抛异常")
        except LangCoreError as e:
            check("M3 schema 错被拒绝", "schema" in str(e), str(e))


# ══ M4 parts 空 ══
def mut_empty_parts():
    with tempfile.TemporaryDirectory() as td:
        pkg = make_pack(Path(td) / "pack", parts=[])
        try:
            parse_langcore_pack(pkg)
            check("M4 parts 空被拒绝", False, "没有抛异常")
        except LangCoreError as e:
            check("M4 parts 空被拒绝", "parts" in str(e), str(e))


# ══ M5 重复 zIndex ══
def mut_duplicate_zindex():
    with tempfile.TemporaryDirectory() as td:
        pkg = make_pack(Path(td) / "pack", parts=[
            {"id": "a", "name": "A", "group": "face", "zIndex": 0,
             "src": "parts/a.png", "meshCols": 4, "meshRows": 4},
            {"id": "b", "name": "B", "group": "face", "zIndex": 0,
             "src": "parts/b.png", "meshCols": 4, "meshRows": 4},
        ])
        v = validate_langcore_pack(pkg)
        check("M5 重复 zIndex 被抓到", not v["ok"])
        check("M5b 错误提到 zIndex",
              any("zIndex" in e for e in v["errors"]), str(v["errors"]))


# ══ M6 重复部件 id ══
def mut_duplicate_part_id():
    with tempfile.TemporaryDirectory() as td:
        pkg = make_pack(Path(td) / "pack", parts=[
            {"id": "dup", "name": "D", "group": "face", "zIndex": 0,
             "src": "parts/a.png", "meshCols": 4, "meshRows": 4},
            {"id": "dup", "name": "D", "group": "face", "zIndex": 1,
             "src": "parts/b.png", "meshCols": 4, "meshRows": 4},
        ])
        v = validate_langcore_pack(pkg)
        check("M6 重复部件 id 被抓到", not v["ok"])
        check("M6b 错误提到 id 重复",
              any("id 重复" in e for e in v["errors"]), str(v["errors"]))


# ══ M7 rig.json 损坏 ══
def mut_broken_rig_json():
    with tempfile.TemporaryDirectory() as td:
        pkg = make_pack(Path(td) / "pack")
        (pkg / "rig.json").write_text("{ broken", encoding="utf-8")
        try:
            parse_langcore_pack(pkg)
            check("M7 坏 JSON 被拒绝", False, "没有抛异常")
        except LangCoreError as e:
            check("M7 坏 JSON 被拒绝", "JSON" in str(e), str(e))


# ══ M8 画布非法 ══
def mut_bad_canvas():
    with tempfile.TemporaryDirectory() as td:
        pkg = make_pack(Path(td) / "pack", canvas=(0, -5))
        v = validate_langcore_pack(pkg)
        check("M8 非法画布被抓到", not v["ok"])
        check("M8b 错误提到画布",
              any("画布" in e for e in v["errors"]), str(v["errors"]))


# ══ M9 网格非法 ══
def mut_bad_mesh():
    with tempfile.TemporaryDirectory() as td:
        pkg = make_pack(Path(td) / "pack", parts=[
            {"id": "a", "name": "A", "group": "face", "zIndex": 0,
             "src": "parts/a.png", "meshCols": 0, "meshRows": -1},
        ])
        v = validate_langcore_pack(pkg)
        check("M9 非法网格被抓到", not v["ok"])
        check("M9b 错误提到网格",
              any("网格" in e for e in v["errors"]), str(v["errors"]))


# ══ M10~M13 manifest 层 ══
def _manifest_repo(td: str) -> Path:
    repo = Path(td) / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    stage_tools(repo)
    if not stage_real_asset(repo):
        return repo
    return repo


def mut_manifest_missing_format():
    with tempfile.TemporaryDirectory() as td:
        repo = _manifest_repo(td)
        mf = repo / "assets" / "deepseek-chan-langcore" / "manifest.json"
        if not mf.is_file():
            check("M10 跳过（无真实资产）", True)
            return
        m = json.loads(mf.read_text(encoding="utf-8"))
        m["live2d"].pop("format", None)
        mf.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        rc, out = run_validate(repo)
        check("M10 manifest 缺 format 被拒绝", rc != 0, out[-300:])
        check("M10b 校验器确实跑起来了", "can't open file" not in out, out[-300:])


def mut_manifest_missing_partcount():
    with tempfile.TemporaryDirectory() as td:
        repo = _manifest_repo(td)
        mf = repo / "assets" / "deepseek-chan-langcore" / "manifest.json"
        if not mf.is_file():
            check("M11 跳过（无真实资产）", True)
            return
        m = json.loads(mf.read_text(encoding="utf-8"))
        m["live2d"]["partCount"] = None
        mf.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        rc, out = run_validate(repo)
        check("M11 manifest 缺 partCount 被拒绝", rc != 0, out[-300:])
        check("M11b 错误指向 partCount", "partCount" in out, out[-300:])


def mut_manifest_broken_refs():
    with tempfile.TemporaryDirectory() as td:
        repo = _manifest_repo(td)
        mf = repo / "assets" / "deepseek-chan-langcore" / "manifest.json"
        if not mf.is_file():
            check("M12 跳过（无真实资产）", True)
            return
        m = json.loads(mf.read_text(encoding="utf-8"))
        m["live2d"]["referencedFiles"] = ["parts/does_not_exist.png"]
        mf.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        rc, out = run_validate(repo)
        check("M12 引用图不闭合被拒绝", rc != 0, out[-300:])
        check("M12b 错误提到未登记", "未在 files[] 中登记" in out, out[-300:])


def mut_manifest_file_not_landed():
    with tempfile.TemporaryDirectory() as td:
        repo = _manifest_repo(td)
        d = repo / "assets" / "deepseek-chan-langcore"
        if not (d / "manifest.json").is_file():
            check("M13 跳过（无真实资产）", True)
            return
        (d / "files" / "parts" / "face_base.png").unlink()
        rc, out = run_validate(repo)
        check("M13 full 资产文件未落地被拒绝", rc != 0, out[-300:])
        check("M13b 错误提到未落地", "未落地" in out, out[-300:])


MUTATIONS = [
    mut_baseline,
    mut_missing_part_png,
    mut_bad_schema,
    mut_empty_parts,
    mut_duplicate_zindex,
    mut_duplicate_part_id,
    mut_broken_rig_json,
    mut_bad_canvas,
    mut_bad_mesh,
    mut_manifest_missing_format,
    mut_manifest_missing_partcount,
    mut_manifest_broken_refs,
    mut_manifest_file_not_landed,
]


def main() -> int:
    print("=== LangCore 变异测试 ===")
    for fn in MUTATIONS:
        print("- %s" % fn.__name__)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            check("%s 异常" % fn.__name__, False,
                  "%s: %s" % (type(e).__name__, e))
    print("\n合计：通过 %d / 失败 %d（共 %d）"
          % (len(PASS), len(FAIL), len(PASS) + len(FAIL)))
    if FAIL:
        print("\n失败项：")
        for f in FAIL:
            print("  - " + f)
        return 1
    print("\n✅ 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
