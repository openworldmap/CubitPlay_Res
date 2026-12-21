#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hermes-verify: Live2D 子系统的变异测试

目的：证明 Live2D 的断言**不是恒真** —— 故意注入各类故障，验证
      入库器与校验器确实能抓到并报错。

与 ``test_mutations.py``（3D/VRM）的区别：**不复制真实仓库**。
Live2D 资产是「模型包」，真实包动辄 60MB+ 且含中文路径，复制成本高；
因此这里用**纯 Python 合成的最小模型包**做脚手架 —— 更快、更可控、
且能覆盖真实包里罕见的边界（Cubism 2 vs 3、Unicode 路径、嵌套纹理目录）。

每个变异都必须让**对应检查项失败**，否则视为「断言恒真」并报错。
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

from live2d_parser import (  # noqa: E402
    Live2DError, parse_live2d_package, validate_live2d_package,
)

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    d = detail if isinstance(detail, str) else repr(detail)
    print("  %s %s%s" % ("PASS" if cond else "FAIL", name,
                         ("  -- " + d) if d else ""))


# ──────────────────────────────────────────────────────────────────
# 合成模型包脚手架
# ──────────────────────────────────────────────────────────────────

def make_moc3(path: Path, payload: bytes = b"MOC3-test-payload",
              kind: str = "moc3"):
    """写一个最小 moc 二进制：magic + payload。

    ⚠️ Cubism 2 用 ``MOC\\0`` 魔数（**4 字节，带 NUL 终止符**），
    Cubism 3 用 ``MOC3``（4 字节）。写错会让「魔数校验」这项断言变成
    恒真 —— 这正是 fixture 必须区分代次的原因。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    magic = b"MOC3" if kind == "moc3" else b"MOC\x00"
    path.write_bytes(magic + payload)


def make_png(path: Path, n: int = 1):
    path.parent.mkdir(parents=True, exist_ok=True)
    # 最小 PNG 签名 + 填充
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes([n]) * 64)


def build_pkg(root: Path, *, cubism=3, unicode_name=True,
              nested_texture=True, with_moc=True, with_physics=True,
              with_cdi=True, with_motions=True, with_expr=True,
              break_moc_magic=False):
    """合成一个合法的 Live2D 模型包，返回 (pkg_dir, main_filename)。"""
    pkg = root / "pkg"
    pkg.mkdir(parents=True, exist_ok=True)

    stem = "测试模型" if unicode_name else "model"
    if cubism == 3:
        main = "%s.model3.json" % stem
        moc = "%s.moc3" % stem
        tex_dir = "%s.2048" % stem
        physics = "%s.physics3.json" % stem
        cdi = "%s.cdi3.json" % stem
    else:
        main = "%s.model.json" % stem
        moc = "%s.moc" % stem
        tex_dir = "%s.2048" % stem
        physics = "%s.physics.json" % stem
        cdi = "%s.cdi.json" % stem

    refs = {}
    if with_moc:
        mp = pkg / moc
        kind = "moc3" if cubism == 3 else "moc2"
        make_moc3(mp, b"payload", kind=kind)
        if break_moc_magic:
            # 破坏魔数本身（不是 payload）—— 否则这项断言恒真
            mp.write_bytes(b"XXXX" + b"payload")
        refs["Moc"] = moc
    t0 = "%s/texture_00.png" % tex_dir if nested_texture else "texture_00.png"
    t1 = "%s/texture_01.png" % tex_dir if nested_texture else "texture_01.png"
    make_png(pkg / t0, 0)
    make_png(pkg / t1, 1)
    refs["Textures"] = [t0, t1]

    if with_physics:
        (pkg / physics).write_text(json.dumps({"PhysicsSettings": []},
                                               ensure_ascii=False))
        refs["Physics"] = physics
    if with_cdi:
        (pkg / cdi).write_text(json.dumps(
            {"Parameters": [{"Id": "ParamA", "Name": "A"}]},
            ensure_ascii=False))
        refs["DisplayInfo"] = cdi

    if with_motions:
        (pkg / "motions").mkdir(parents=True, exist_ok=True)
        (pkg / "motions" / "idle.motion3.json").write_text(
            json.dumps({"Version": 3, "Meta": {"Duration": 2.0},
                        "Curves": []}, ensure_ascii=False))
        (pkg / "motions" / "挥挥手.motion3.json").write_text(
            json.dumps({"Version": 3, "Meta": {"Duration": 1.0},
                        "Curves": []}, ensure_ascii=False))
        refs["Motions"] = {
            "idle": [{"File": "motions/idle.motion3.json",
                      "FadeInTime": 0.5, "FadeOutTime": 0.5}],
            "wave": [{"File": "motions/挥挥手.motion3.json",
                      "FadeInTime": 0.5, "FadeOutTime": 0.5}],
        }
    if with_expr:
        (pkg / "expressions").mkdir(parents=True, exist_ok=True)
        (pkg / "expressions" / "笑.exp3.json").write_text(
            json.dumps({"Type": "Live2D Expression", "Parameters": []},
                       ensure_ascii=False))
        refs["Expressions"] = [
            {"Name": "smile", "File": "expressions/笑.exp3.json"}]

    doc = {"Version": cubism, "FileReferences": refs}
    (pkg / main).write_text(json.dumps(doc, ensure_ascii=False, indent=2))
    return pkg, main


# ──────────────────────────────────────────────────────────────────
# 解析器变异（断言真的能抓到）
# ──────────────────────────────────────────────────────────────────

def mut_parser_baseline():
    """基线：合法包必须解析成功且无错。"""
    with tempfile.TemporaryDirectory() as td:
        pkg, main = build_pkg(Path(td))
        f = parse_live2d_package(pkg, main)
        check("P1 合法包解析成功", f["cubismGeneration"] == 3)
        check("P2 无缺失引用", f["missingCount"] == 0, f["missingFiles"])
        check("P3 表情被识别", f["counts"]["expressions"] == 1)
        check("P4 动作槽位=2", f["counts"]["motionSlots"] == 2)
        v = validate_live2d_package(pkg, main)
        check("P5 完整性校验通过", v["ok"], v.get("errors"))


def mut_parser_missing_texture():
    """删掉被引用的纹理 → 必须报缺失。"""
    with tempfile.TemporaryDirectory() as td:
        pkg, main = build_pkg(Path(td))
        doc = json.loads((pkg / main).read_text(encoding="utf-8"))
        victim = doc["FileReferences"]["Textures"][0]
        (pkg / victim).unlink()
        f = parse_live2d_package(pkg, main)
        check("P6 缺失纹理被检出", f["missingCount"] == 1, f["missingFiles"])
        v = validate_live2d_package(pkg, main)
        check("P7 缺失纹理导致校验失败", not v["ok"], v.get("errors"))


def mut_parser_missing_motion():
    with tempfile.TemporaryDirectory() as td:
        pkg, main = build_pkg(Path(td))
        (pkg / "motions" / "idle.motion3.json").unlink()
        f = parse_live2d_package(pkg, main)
        check("P8 缺失动作被检出", f["missingCount"] == 1, f["missingFiles"])


def mut_parser_broken_moc_magic():
    """moc3 magic 被破坏 → 必须报 moc 无效。"""
    with tempfile.TemporaryDirectory() as td:
        pkg, main = build_pkg(Path(td), break_moc_magic=True)
        v = validate_live2d_package(pkg, main)
        check("P9 损坏的 moc magic 被检出", not v["ok"], v.get("errors"))


def mut_parser_no_main():
    """没有主文件 → 必须抛 Live2DError。"""
    with tempfile.TemporaryDirectory() as td:
        pkg, _ = build_pkg(Path(td))
        for p in pkg.glob("*.model3.json"):
            p.unlink()
        try:
            parse_live2d_package(pkg)
            check("P10 无主文件应抛错", False, "未抛异常")
        except Live2DError:
            check("P10 无主文件应抛错", True)


def mut_parser_cubism2():
    """Cubism 2（.model.json/.moc）必须被识别为 generation 2。"""
    with tempfile.TemporaryDirectory() as td:
        pkg, main = build_pkg(Path(td), cubism=2)
        f = parse_live2d_package(pkg, main)
        check("P11 Cubism2 代次识别", f["cubismGeneration"] == 2,
              f.get("cubismGeneration"))


def mut_parser_flat_texture():
    """扁平纹理布局（非嵌套目录）也要正确解析。"""
    with tempfile.TemporaryDirectory() as td:
        pkg, main = build_pkg(Path(td), nested_texture=False)
        f = parse_live2d_package(pkg, main)
        check("P12 扁平纹理布局", f["missingCount"] == 0, f["missingFiles"])


def mut_parser_orphan():
    """未被引用的文件应记为 orphan（不是错误，但必须被报告）。"""
    with tempfile.TemporaryDirectory() as td:
        pkg, main = build_pkg(Path(td))
        (pkg / "extra_unused.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 32)
        f = parse_live2d_package(pkg, main)
        check("P13 孤儿文件被记录",
              "extra_unused.png" in f["orphanFiles"], f["orphanFiles"])


def mut_parser_expression_name_not_file():
    """回归：Expressions[].Name 不是文件路径，不能被当成引用。"""
    with tempfile.TemporaryDirectory() as td:
        pkg, main = build_pkg(Path(td))
        f = parse_live2d_package(pkg, main)
        check("P14 表情名未被误当文件引用",
              "smile" not in f["missingFiles"], f["missingFiles"])


# ──────────────────────────────────────────────────────────────────
# 入库器变异
# ──────────────────────────────────────────────────────────────────

CAND_TEMPLATE = {
    "slug": "test-live2d",
    "name": "Test Live2D",
    "summary": "synthetic",
    "category": "character-2d-live2d",
    "tags": ["live2d", "test"],
    "version": "1.0.0",
    "license": {"spdxId": "CC-BY-NC-SA-4.0", "commercialUse": False,
                "attributionRequired": True, "shareAlike": True,
                "url": "https://creativecommons.org/licenses/by-nc-sa/4.0/"},
    "credits": [{"role": "Art", "name": "Tester"}],
    "attributionText": "Art by Tester / CC BY-NC-SA 4.0",
    "repository": "https://example.invalid/x",
    "licenseText": "CC BY-NC-SA 4.0\n",
    "noticeText": "# NOTICE\n\nArtwork CC BY-NC-SA 4.0.\n",
    "readmeText": "# readme\n",
    "previews": [],
}


def run_ingest(repo: Path, cand: dict, extra=None):
    cmd = [sys.executable, str(repo / "tools" / "ingest_live2d.py"),
           "--candidates", str(cand["_candfile"]),
           "--repo", str(repo)]
    if extra:
        cmd += extra
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def run_validate(repo: Path, extra=None):
    """在给定 repo 根下跑 validate.py --strict。

    注意：validate.py 依赖 assets/ 全量 + catalog/schema，
    因此调用方需自行把需要的目录铺好。
    """
    cmd = [sys.executable, str(repo / "tools" / "validate.py"), "--strict"]
    if extra:
        cmd += extra
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(repo))
    return r.returncode, r.stdout + r.stderr


def make_cand_file(tmp: Path, cand: dict) -> Path:
    p = tmp / "cands.json"
    p.write_text(json.dumps([cand], ensure_ascii=False), encoding="utf-8")
    return p


def mut_ingest_full():
    """full 入库：文件应落地、manifest 结构完整、validate 通过。"""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        pkg, main = build_pkg(tmp / "src")
        cand = dict(CAND_TEMPLATE)
        cand["packageDir"] = str(pkg)
        cand["mainFile"] = main
        cand["_candfile"] = str(make_cand_file(tmp, cand))
        repo = tmp / "repo"
        (repo / "assets").mkdir(parents=True)
        (repo / "tools").mkdir(parents=True)
        # ingest_live2d.py 现在按格式派发，需要两个解析器都在
        for f in ("ingest_live2d.py", "live2d_parser.py",
                  "langcore_parser.py"):
            shutil.copy2(REPO_ROOT / "tools" / f, repo / "tools" / f)
        rc, out = run_ingest(repo, cand)
        check("I1 入库成功", rc == 0, out[-300:])
        m = json.loads((repo / "assets" / "test-live2d" /
                        "manifest.json").read_text(encoding="utf-8"))
        check("I2 assetLevel=full", m["assetLevel"] == "full")
        check("I3 category 正确", m["category"] == "character-2d-live2d")
        fdir = repo / "assets" / "test-live2d" / "files"
        on_disk = {p.relative_to(fdir).as_posix()
                   for p in fdir.rglob("*") if p.is_file()}
        registered = {Path(f["path"]).relative_to("files").as_posix()
                      for f in m["files"]}
        check("I4 登记与落地一致", on_disk == registered,
              "disk=%s reg=%s" % (sorted(on_disk), sorted(registered)))
        check("I5 嵌套纹理保留目录结构",
              any("/" in p for p in on_disk), sorted(on_disk))
        check("I6 live2d 结构块存在", "live2d" in m)
        check("I7 missingReferences=0",
              m["live2d"]["missingReferences"] == [])
        check("I8 manifest 引用计数>0",
              m["live2d"]["referencedFiles"], m["live2d"])


def mut_ingest_metadata_only():
    """metadata-only：不得落地任何文件，但 manifest 仍完整。"""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        pkg, main = build_pkg(tmp / "src")
        cand = dict(CAND_TEMPLATE)
        cand["packageDir"] = str(pkg)
        cand["mainFile"] = main
        cand["redistributable"] = False
        cand["redistributionBlockReason"] = "上游条款限制再分发"
        cand["_candfile"] = str(make_cand_file(tmp, cand))
        repo = tmp / "repo"
        (repo / "assets").mkdir(parents=True)
        (repo / "tools").mkdir(parents=True)
        # ingest_live2d.py 现在按格式派发，需要两个解析器都在
        for f in ("ingest_live2d.py", "live2d_parser.py",
                  "langcore_parser.py"):
            shutil.copy2(REPO_ROOT / "tools" / f, repo / "tools" / f)
        rc, out = run_ingest(repo, cand)
        check("I9 metadata-only 入库成功", rc == 0, out[-300:])
        adir = repo / "assets" / "test-live2d"
        m = json.loads((adir / "manifest.json").read_text(encoding="utf-8"))
        check("I10 assetLevel=metadata-only",
              m["assetLevel"] == "metadata-only")
        fdir = adir / "files"
        on_disk = [p for p in fdir.rglob("*") if p.is_file()]
        check("I11 metadata-only 零落地", not on_disk,
              [p.name for p in on_disk])
        check("I12 每文件标注不落地原因",
              all(f.get("distributed") is False
                  and f.get("notVendoredReason")
                  for f in m["files"]))
        check("I13 登记数>0（仍记录文件清单）", len(m["files"]) > 0)


def mut_ingest_incomplete_pkg_rejected():
    """不完整的模型包（缺纹理）必须被入库器拒绝，而不是半吊子入库。"""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        pkg, main = build_pkg(tmp / "src")
        doc = json.loads((pkg / main).read_text(encoding="utf-8"))
        victim = doc["FileReferences"]["Textures"][0]
        (pkg / victim).unlink()
        cand = dict(CAND_TEMPLATE)
        cand["packageDir"] = str(pkg)
        cand["mainFile"] = main
        cand["_candfile"] = str(make_cand_file(tmp, cand))
        repo = tmp / "repo"
        (repo / "assets").mkdir(parents=True)
        (repo / "tools").mkdir(parents=True)
        # ingest_live2d.py 现在按格式派发，需要两个解析器都在
        for f in ("ingest_live2d.py", "live2d_parser.py",
                  "langcore_parser.py"):
            shutil.copy2(REPO_ROOT / "tools" / f, repo / "tools" / f)
        rc, out = run_ingest(repo, cand)
        check("I14 不完整模型包被拒绝", rc != 0, out[-200:])
        check("I15 拒绝后未产生资产目录",
              not (repo / "assets" / "test-live2d" / "manifest.json").exists())


def mut_ingest_dry_run_no_side_effect():
    """--dry-run 不得写任何文件。"""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        pkg, main = build_pkg(tmp / "src")
        cand = dict(CAND_TEMPLATE)
        cand["packageDir"] = str(pkg)
        cand["mainFile"] = main
        cand["_candfile"] = str(make_cand_file(tmp, cand))
        repo = tmp / "repo"
        (repo / "assets").mkdir(parents=True)
        (repo / "tools").mkdir(parents=True)
        # ingest_live2d.py 现在按格式派发，需要两个解析器都在
        for f in ("ingest_live2d.py", "live2d_parser.py",
                  "langcore_parser.py"):
            shutil.copy2(REPO_ROOT / "tools" / f, repo / "tools" / f)
        rc, out = run_ingest(repo, cand, ["--dry-run"])
        check("I16 dry-run 退出码 0", rc == 0, out[-200:])
        check("I17 dry-run 未产生资产",
              not (repo / "assets" / "test-live2d").exists())


def mut_ingest_missing_pkg_dir():
    """模型包目录不存在 → 必须失败并给出清晰错误。"""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        cand = dict(CAND_TEMPLATE)
        cand["packageDir"] = str(tmp / "nonexistent")
        cand["_candfile"] = str(make_cand_file(tmp, cand))
        repo = tmp / "repo"
        (repo / "assets").mkdir(parents=True)
        (repo / "tools").mkdir(parents=True)
        # ingest_live2d.py 现在按格式派发，需要两个解析器都在
        for f in ("ingest_live2d.py", "live2d_parser.py",
                  "langcore_parser.py"):
            shutil.copy2(REPO_ROOT / "tools" / f, repo / "tools" / f)
        rc, out = run_ingest(repo, cand)
        check("I18 缺包目录被拒绝", rc != 0, out[-200:])
        check("I19 错误信息可读", "不存在" in out, out[-200:])



def mut_schema_crosschannel_bad_sha():
    """跨通道互证记录里的 SHA-256 格式非法 → schema 必须拒绝。

    跨通道互证是完整性声明的核心；如果 schema 允许随便写哈希，
    这个字段就只是装饰，审计时无法作为证据。
    """
    import json as _json
    import shutil as _sh
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = tmp / "repo"
        (repo / "catalog" / "schemas").mkdir(parents=True)
        (repo / "assets").mkdir(parents=True)
        (repo / "tools").mkdir(parents=True)
        _sh.copy2(REPO_ROOT / "catalog" / "schemas" / "asset-manifest.schema.json",
                  repo / "catalog" / "schemas" / "asset-manifest.schema.json")
        _sh.copy2(REPO_ROOT / "tools" / "validate.py", repo / "tools" / "validate.py")
        _sh.copytree(REPO_ROOT / "assets" / "dsh-whale-girl-live2d",
                     repo / "assets" / "dsh-whale-girl-live2d")
        mf = repo / "assets" / "dsh-whale-girl-live2d" / "manifest.json"
        m = _json.loads(mf.read_text(encoding="utf-8"))
        m["integrity"]["crossChannelPairs"][0]["sha256"] = "NOT-A-HASH"
        mf.write_text(_json.dumps(m, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
        rc, out = run_validate(repo, ["--strict"])
        check("S1 非法 SHA-256 被 schema 拒绝", rc != 0, out[-300:])
        check("S1b 校验器确实跑起来了",
              "can't open file" not in out, out[-300:])
        check("S2 错误指向 crossChannelPairs",
              "crossChannelPairs" in out and "sha256" in out, out[-300:])


def mut_schema_crosschannel_single_channel():
    """跨通道互证至少要 2 条通道 → 1 条必须被拒绝。"""
    import json as _json
    import shutil as _sh
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = tmp / "repo"
        (repo / "catalog" / "schemas").mkdir(parents=True)
        (repo / "assets").mkdir(parents=True)
        (repo / "tools").mkdir(parents=True)
        _sh.copy2(REPO_ROOT / "catalog" / "schemas" / "asset-manifest.schema.json",
                  repo / "catalog" / "schemas" / "asset-manifest.schema.json")
        _sh.copy2(REPO_ROOT / "tools" / "validate.py", repo / "tools" / "validate.py")
        _sh.copytree(REPO_ROOT / "assets" / "dsh-whale-girl-live2d",
                     repo / "assets" / "dsh-whale-girl-live2d")
        mf = repo / "assets" / "dsh-whale-girl-live2d" / "manifest.json"
        m = _json.loads(mf.read_text(encoding="utf-8"))
        m["integrity"]["crossChannelPairs"][0]["channels"] = ["only-one"]
        mf.write_text(_json.dumps(m, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
        rc, out = run_validate(repo, ["--strict"])
        check("S3 单通道不得声称已互证", rc != 0, out[-300:])
        check("S3b 校验器确实跑起来了",
              "can't open file" not in out, out[-300:])
        check("S4 错误指向 channels",
              "channels" in out, out[-300:])

MUTATIONS = [
    mut_parser_baseline,
    mut_parser_missing_texture,
    mut_parser_missing_motion,
    mut_parser_broken_moc_magic,
    mut_parser_no_main,
    mut_parser_cubism2,
    mut_parser_flat_texture,
    mut_parser_orphan,
    mut_parser_expression_name_not_file,
    mut_ingest_full,
    mut_ingest_metadata_only,
    mut_ingest_incomplete_pkg_rejected,
    mut_ingest_dry_run_no_side_effect,
    mut_ingest_missing_pkg_dir,
    mut_schema_crosschannel_bad_sha,
    mut_schema_crosschannel_single_channel,
]


def main() -> int:
    print("=== Live2D 变异测试 ===")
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
