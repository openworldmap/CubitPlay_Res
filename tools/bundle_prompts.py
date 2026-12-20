#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打包本仓「提示词库子系统 + 工具链 + 验证报告」为独立可分发归档。

与 ``tools/make_local_bundle.py``（通用打包器）的区别：
本脚本是**面向交付**的打包器，会自动：

1. 打包提示词库、Schema、库工具、测试、抓取工具、文档；
2. 在归档内跑一遍完整校验（verify / 测试 / JSON lint / 渲染冒烟）；
3. 把验证报告写进归档；
4. 输出归档的 SHA-256 与字节数。

用法：
    python3 tools/bundle_prompts.py --out /home/ubuntu/Projects/_bundles/cubitplay_prompts.tar.gz
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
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
    "prompts",
    "tools",
    "docs",
    "reports",
    "catalog/schemas",
]
INCLUDE_FILES = [
    "README.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "candidates.json",
    "catalog/index.json",
    ".github/workflows/validate.yml",
]
EXCLUDE_SUFFIX = (".pyc",)
EXCLUDE_DIRS = {"__pycache__", ".git", ".git-lfs"}


def _iter_files() -> list[Path]:
    out: list[Path] = []
    for d in INCLUDE_DIRS:
        base = REPO_ROOT / d
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if any(part in EXCLUDE_DIRS for part in p.parts):
                continue
            if p.suffix in EXCLUDE_SUFFIX:
                continue
            if p.name == ".DS_Store" or p.name.endswith("~"):
                continue
            out.append(p)
    for f in INCLUDE_FILES:
        p = REPO_ROOT / f
        if p.is_file():
            out.append(p)
    return out


def _run(label: str, cmd: list[str], cwd: Path) -> dict:
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return {
        "label": label,
        "command": " ".join(cmd),
        "returncode": proc.returncode,
        "ok": proc.returncode == 0,
        "stdout_tail": proc.stdout[-4000:],
        "stderr_tail": proc.stderr[-2000:],
        "durationSec": round(time.time() - t0, 2),
    }


def run_verification(workdir: Path) -> dict:
    """在**归档副本**里跑完整验证，确保归档本身可用。"""
    checks = [
        ("prompt-library-verify", [sys.executable, "tools/prompt_lib.py", "verify"]),
        ("prompt-library-tests", [sys.executable, "tools/test_prompts.py"]),
        ("syntax-all-tools", [sys.executable, "-m", "py_compile"] +
         [str(p.relative_to(workdir)) for p in sorted((workdir / "tools").glob("*.py"))]),
    ]
    # JSON lint
    json_script = (
        "import json,sys\n"
        "from pathlib import Path\n"
        "bad=0\n"
        "for p in sorted(Path('.').rglob('*.json')):\n"
        "    if '.git/' in str(p): continue\n"
        "    try: json.loads(p.read_text(encoding='utf-8'))\n"
        "    except Exception as e:\n"
        "        print('FAIL',p,e); bad+=1\n"
        "print('JSON 失败:',bad)\n"
        "sys.exit(1 if bad else 0)\n"
    )
    checks.append(("json-lint", [sys.executable, "-c", json_script]))

    # 渲染冒烟
    render_script = (
        "import sys\n"
        "from pathlib import Path\n"
        "sys.path.insert(0,'tools')\n"
        "from prompt_lib import load_prompts, PromptRenderer\n"
        "bad=0\n"
        "for p in load_prompts(Path('prompts')):\n"
        "    out=PromptRenderer(p).render()\n"
        "    if len(out)<=20 or '{' in out:\n"
        "        print('FAIL',p['id']); bad+=1\n"
        "print('渲染冒烟失败:',bad)\n"
        "sys.exit(1 if bad else 0)\n"
    )
    checks.append(("render-smoke", [sys.executable, "-c", render_script]))

    results = [_run(label, cmd, workdir) for label, cmd in checks]
    return {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "checks": results,
        "allPassed": all(r["ok"] for r in results),
        "passedCount": sum(1 for r in results if r["ok"]),
        "totalCount": len(results),
    }


def build(out_path: Path, source_root: Path = REPO_ROOT) -> dict:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    files = _iter_files()
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "bundle"
        work.mkdir()
        for p in files:
            rel = p.relative_to(source_root)
            dst = work / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)

        report = run_verification(work)
        (work / "VERIFICATION-REPORT.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        if not report["allPassed"]:
            print("❌ 归档内验证未全部通过，终止打包", file=sys.stderr)
            for r in report["checks"]:
                if not r["ok"]:
                    print(f"   FAIL {r['label']}\n{r['stdout_tail']}\n{r['stderr_tail']}",
                          file=sys.stderr)
            raise SystemExit(1)

        # 清理验证过程产生的 __pycache__（打包前必须，否则归档带垃圾）。
        # 注意：验证阶段跑 prompt_lib.py 时 Python 会再次生成 __pycache__，
        # 因此清理必须在**所有**验证跑完之后、且要重复一次兜底。
        for pc in list(work.rglob("__pycache__")):
            shutil.rmtree(pc, ignore_errors=True)
        for pyc in list(work.rglob("*.pyc")):
            pyc.unlink(missing_ok=True)

        # 清理验证过程产生的 __pycache__（打包前必须，否则归档带垃圾）
        for pc in work.rglob("__pycache__"):
            shutil.rmtree(pc, ignore_errors=True)
        for pc in work.rglob("*.pyc"):
            pc.unlink(missing_ok=True)

        # 打 tar.gz（确定性：按路径排序、固定 mtime）
        def _norm(ti: tarfile.TarInfo):
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = "root"
            ti.mtime = 0
            return ti

        with tarfile.open(out_path, "w:gz") as tf:
            for p in sorted(work.rglob("*")):
                if p.is_file():
                    arc = Path("CubitPlay_Res-prompts") / p.relative_to(work)
                    tf.add(p, arcname=str(arc), filter=_norm)

    h = hashlib.sha256()
    with out_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)

    return {
        "archive": str(out_path),
        "bytes": out_path.stat().st_size,
        "sha256": h.hexdigest(),
        "fileCount": len(files),
        "verification": report,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="打包提示词库子系统为独立归档")
    ap.add_argument("--out", required=True, help="输出 tar.gz 路径")
    args = ap.parse_args(argv)

    out = Path(args.out).expanduser().resolve()
    info = build(out)

    print(f"✅ 归档完成：{info['archive']}")
    print(f"   文件数   : {info['fileCount']}")
    print(f"   字节数   : {info['bytes']:,}")
    print(f"   SHA-256  : {info['sha256']}")
    v = info["verification"]
    print(f"   归档内验证: {v['passedCount']}/{v['totalCount']} 通过")
    for r in v["checks"]:
        print(f"     {'OK ' if r['ok'] else 'FAIL'} {r['label']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
