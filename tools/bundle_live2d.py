#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打包本仓「Live2D 子系统 + 工具链 + 已入库资产」为独立可分发归档。

与 ``tools/bundle_prompts.py``（提示词库交付归档器）的关系
------------------------------------------------------
同一套交付约定，不同的收录范围：

============  ==========================  ==============================
              bundle_prompts.py           bundle_live2d.py
============  ==========================  ==============================
收录          提示词库 + 抓取工具         Live2D 子系统 + **已入库模型包**
归档内验证    校验 / 测试 / 渲染冒烟      校验 / 解析器测试 / 变异测试 /
                                          **逐包引用闭合冒烟**
产物          cubitplay_prompts.tar.gz   cubitplay_live2d.tar.gz
============  ==========================  ==============================

归档内实跑验证是**硬要求**：解压后必须能直接跑，不依赖本仓环境。

⚠️ 只收录 ``assetLevel == full`` 的 Live2D 资产。
   metadata-only 资产的模型文件**不在本仓**（合规红线），
   归档里只有它们的元数据与说明。

用法：
    python3 tools/bundle_live2d.py --out /home/ubuntu/Projects/_bundles/cubitplay_live2d.tar.gz
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# ── 归档内容清单 ──────────────────────────────────────────────────────
INCLUDE_DIRS = [
    "tools",
    "docs",
    "catalog/schemas",
]
INCLUDE_FILES = [
    "README.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "live2d_candidates.json",
    "catalog/index.json",
    ".github/workflows/validate.yml",
]
# 已入库的 full 级 Live2D 资产（整个目录进归档，含模型本体）
ASSET_PREFIX = "assets/"
FULL_ONLY = True

EXCLUDE_SUFFIX = (".pyc",)
EXCLUDE_DIRS = {"__pycache__", ".git", ".git-lfs"}

# 只收录这些工具 —— 归档不需要下载器/爬虫等外围工具
TOOL_INCLUDE = {
    "live2d_parser.py",
    "langcore_parser.py",
    "test_langcore_parser.py",
    "test_langcore_mutations.py",
    "ingest_live2d.py",
    "scan_live2d.py",
    "test_live2d_parser.py",
    "test_live2d_mutations.py",
    "validate.py",
    "build_catalog.py",
    "validate_vrm.py",
    "test_validate_vrm.py",
    "prompt_lib.py",
    "test_prompts.py",
    "bundle_live2d.py",
    "bundle_prompts.py",
    "make_local_bundle.py",
}


def _iter_files() -> list[Path]:
    """收集要进归档的文件（相对 REPO_ROOT）。"""
    out: list[Path] = []

    for d in INCLUDE_DIRS:
        base = REPO_ROOT / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if p.suffix in EXCLUDE_SUFFIX:
                continue
            if any(part in EXCLUDE_DIRS for part in p.parts):
                continue
            rel = p.relative_to(REPO_ROOT)
            # tools/ 只收白名单
            if rel.parts[0] == "tools" and p.name not in TOOL_INCLUDE:
                continue
            out.append(rel)

    for f in INCLUDE_FILES:
        p = REPO_ROOT / f
        if p.is_file():
            out.append(Path(f))

    # 资产目录：只收 full 级
    assets = REPO_ROOT / "assets"
    if assets.is_dir():
        for ad in sorted(assets.iterdir()):
            if not ad.is_dir():
                continue
            mf = ad / "manifest.json"
            if not mf.is_file():
                continue
            try:
                meta = json.loads(mf.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not meta.get("live2d"):
                continue
            if FULL_ONLY and meta.get("assetLevel") != "full":
                continue
            for p in sorted(ad.rglob("*")):
                if not p.is_file():
                    continue
                if p.suffix in EXCLUDE_SUFFIX:
                    continue
                if any(part in EXCLUDE_DIRS for part in p.parts):
                    continue
                out.append(p.relative_to(REPO_ROOT))

    # 去重且保持稳定顺序
    seen = set()
    uniq = []
    for rel in out:
        s = rel.as_posix()
        if s in seen:
            continue
        seen.add(s)
        uniq.append(rel)
    return uniq


def _run_in_archive(root: Path, script: str, args: list[str]) -> dict:
    """在归档根目录内跑一个脚本，收集结果。"""
    t0 = time.time()
    try:
        r = subprocess.run(
            [sys.executable, str(root / script)] + args,
            cwd=str(root), capture_output=True, text=True, timeout=600,
        )
        return {
            "script": script,
            "args": args,
            "returncode": r.returncode,
            "ok": r.returncode == 0,
            "stdout": r.stdout[-8000:],
            "stderr": r.stderr[-4000:],
            "seconds": round(time.time() - t0, 2),
        }
    except subprocess.TimeoutExpired:
        return {"script": script, "args": args, "returncode": -1,
                "ok": False, "stdout": "", "stderr": "timeout",
                "seconds": round(time.time() - t0, 2)}
    except Exception as e:  # pragma: no cover
        return {"script": script, "args": args, "returncode": -1,
                "ok": False, "stdout": "", "stderr": repr(e),
                "seconds": round(time.time() - t0, 2)}


# 归档内实跑验证项
# ⚠️ 只跑**不依赖全量 assets/ 目录**的测试。
#    test_mutations.py / test_ingest.py 会 mutate 仓库里的 3D 资产
#    （assets/deepseek-chan 等），而本归档只收 Live2D 资产 ——
#    它们在本仓 CI 里跑，不在 Live2D 归档里跑。
VERIFY_STEPS = [
    ("tools/test_live2d_parser.py", []),
    ("tools/test_live2d_mutations.py", []),
    ("tools/test_langcore_parser.py", []),
    ("tools/test_langcore_mutations.py", []),
    ("tools/test_validate_vrm.py", []),
    # manifest 契约校验：归档内含完整 catalog/index.json + Live2D 资产
    ("tools/validate.py", ["--strict"]),
]


def _verify_assets(root: Path) -> dict:
    """逐个已入库的 Live2D 模型包验证引用闭合。"""
    script = r'''
import json, sys
from pathlib import Path
sys.path.insert(0, "tools")
from live2d_parser import parse_live2d_package, validate_live2d_package
from langcore_parser import parse_langcore_pack, validate_langcore_pack

bad = 0
rows = []
for mf in sorted(Path("assets").glob("*/manifest.json")):
    meta = json.loads(mf.read_text(encoding="utf-8"))
    if not meta.get("live2d"):
        continue
    pkg = mf.parent / "files"
    if meta.get("assetLevel") != "full":
        rows.append({"slug": meta["slug"], "level": "metadata-only",
                     "skipped": True})
        continue
    fmt = (meta.get("live2d") or {}).get("format", "cubism")
    # 两种容器格式用各自的解析器 —— 不共用实现
    if fmt == "langcore":
        f = parse_langcore_pack(pkg)
        v = validate_langcore_pack(pkg)
        counts = f["counts"]
    else:
        f = parse_live2d_package(pkg)
        v = validate_live2d_package(pkg)
        counts = f["counts"]
    if not v["ok"]:
        bad += 1
    rows.append({
        "slug": meta["slug"],
        "format": fmt,
        "ok": v["ok"],
        "referenced": f["referencedCount"],
        "missing": f["missingCount"],
        "motions": counts["motions"],
        "expressions": counts["expressions"],
        "errors": v["errors"],
    })
print(json.dumps({"bad": bad, "rows": rows}, ensure_ascii=False))
'''
    try:
        r = subprocess.run([sys.executable, "-c", script], cwd=str(root),
                           capture_output=True, text=True, timeout=600)
        line = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "{}"
        data = json.loads(line)
        data["returncode"] = r.returncode
        if r.returncode != 0:
            data["stderr"] = r.stderr[-3000:]
        return data
    except Exception as e:
        return {"bad": 1, "rows": [], "error": repr(e)}


def build(out_path: Path) -> dict:
    files = _iter_files()
    tmpdir = Path(tempfile.mkdtemp(prefix="bundle_live2d_"))
    try:
        # ── 1. 落盘到临时目录 ──
        for rel in files:
            src = REPO_ROOT / rel
            dst = tmpdir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        # ── 2. 归档内实跑验证 ──
        results = []
        for script, args in VERIFY_STEPS:
            res = _run_in_archive(tmpdir, script, args)
            results.append(res)
            print(f"  {'OK  ' if res['ok'] else 'FAIL'} {script} "
                  f"({res['seconds']}s)")

        assets_check = _verify_assets(tmpdir)
        print(f"  {'OK  ' if assets_check.get('bad', 1) == 0 else 'FAIL'} "
              f"资产引用闭合冒烟 ({len(assets_check.get('rows', []))} 个包)")

        report = {
            "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "fileCount": len(files),
            "note": ("归档只含 Live2D 资产；依赖全量 assets/ 的 3D 变异测试"
                     "（test_mutations.py / test_ingest.py）在本仓 CI 中运行，"
                     "不在本归档内运行。"),
            "steps": results,
            "assetsCheck": assets_check,
            "allOk": all(r["ok"] for r in results)
                      and assets_check.get("bad", 1) == 0,
        }
        (tmpdir / "REPORT.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

        # ── 3. 打包 ──
        # ⚠️ 必须保留**空目录** —— 资产契约要求每个资产都有 preview/ 目录，
        #    而 tar 默认只收文件，空目录会整个消失，
        #    导致解压后 validate.py 报「缺少必备目录 preview/」。
        out_path.parent.mkdir(parents=True, exist_ok=True)
        members = [p for p in sorted(tmpdir.rglob("*")) if p.is_file()]
        with tarfile.open(out_path, "w:gz") as tf:
            for p in members:
                tf.add(p, arcname=p.relative_to(tmpdir).as_posix())
            member_arcs = {p.relative_to(tmpdir).as_posix() for p in members}
            for d in sorted(tmpdir.rglob("*")):
                if d.is_dir():
                    arc = d.relative_to(tmpdir).as_posix()
                    # 只补那些没有任何文件落在其下的目录
                    if not any(a.startswith(arc + "/") for a in member_arcs):
                        ti = tarfile.TarInfo(arc)
                        ti.type = tarfile.DIRTYPE
                        ti.mode = 0o755
                        tf.addfile(ti)

        size = out_path.stat().st_size
        h = hashlib.sha256(out_path.read_bytes()).hexdigest()
        return {"out": str(out_path), "size": size, "sha256": h,
                "files": len(members) + 1, "report": report}
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def verify_extracted(out_path: Path) -> dict:
    """解压复验：解压后重跑验证，确认归档自洽。"""
    tmpdir = Path(tempfile.mkdtemp(prefix="bundle_live2d_verify_"))
    try:
        with tarfile.open(out_path, "r:gz") as tf:
            tf.extractall(tmpdir)
        results = []
        for script, args in VERIFY_STEPS:
            res = _run_in_archive(tmpdir, script, args)
            results.append(res)
        assets_check = _verify_assets(tmpdir)
        rep = tmpdir / "REPORT.json"
        orig = json.loads(rep.read_text(encoding="utf-8")) if rep.is_file() else {}
        return {
            "steps": results,
            "assetsCheck": assets_check,
            "allOk": all(r["ok"] for r in results)
                      and assets_check.get("bad", 1) == 0
                      and bool(orig.get("allOk")),
        }
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Live2D 子系统交付归档器")
    ap.add_argument("--out", required=True, help="输出 tar.gz 路径")
    ap.add_argument("--verify-extract", action="store_true",
                    help="打包后解压复验")
    args = ap.parse_args()

    out = Path(args.out).expanduser().resolve()
    print(f"打包 Live2D 子系统 → {out}")
    res = build(out)

    print()
    print(f"  文件数    : {res['files']}")
    print(f"  字节数    : {res['size']:,}")
    print(f"  SHA-256   : {res['sha256']}")
    print(f"  归档内验证: {'全部通过 ✅' if res['report']['allOk'] else '有失败 ❌'}")

    if args.verify_extract:
        print()
        print("解压复验…")
        v = verify_extracted(out)
        for r in v["steps"]:
            print(f"  {'OK  ' if r['ok'] else 'FAIL'} {r['script']}")
        print(f"  资产闭合 : "
              f"{'OK ✅' if v['assetsCheck'].get('bad', 1) == 0 else 'FAIL ❌'}")
        print(f"  复验结论 : {'通过 ✅' if v['allOk'] else '失败 ❌'}")
        if not v["allOk"]:
            return 1

    return 0 if res["report"]["allOk"] else 1


if __name__ == "__main__":
    sys.exit(main())
