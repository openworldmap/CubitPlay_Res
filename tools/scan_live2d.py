#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Live2D 模型包扫描器 —— 在本地目录或仓库树里找出 Live2D 模型包。

为什么需要独立扫描器
--------------------
``validate_vrm.py`` 扫的是 **VRM/GLB 单文件**；Live2D 需要扫的是
**目录包**：一组以 ``.model3.json``（或 ``.model.json``）为主文件、
并带有 moc/纹理/表情/动作的目录。

两种模式：
  * ``--dir``     扫描本地目录树，输出所有发现的模型包；
  * ``--repo``    扫描 GitHub 仓库树（只读 API，不下载实体），
                  用来在入库前做「这个仓库到底有没有 Live2D 包」的判定。

输出为 JSON，便于被候选台账与测试消费。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from live2d_parser import (  # noqa: E402
    Live2DError, parse_live2d_package,
)

# Cubism 2 的主文件后缀（Cubism 3 是 .model3.json）
MODEL_SUFFIXES = (".model3.json", ".model.json")


def looks_like_model_dir(d: Path) -> bool:
    for suf in MODEL_SUFFIXES:
        if any(d.glob("*" + suf)):
            return True
    return False


def scan_dir(root: Path, max_depth: int = 6):
    """扫描本地目录，返回发现的模型包。"""
    found = []
    root = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        depth = len(d.relative_to(root).parts)
        if depth > max_depth:
            dirnames[:] = []
            continue
        # 跳过噪声目录
        dirnames[:] = [x for x in dirnames
                       if x not in (".git", "node_modules", "__pycache__",
                                    ".venv", "dist", "build", ".cache")]
        if not any(f.endswith(MODEL_SUFFIXES) for f in filenames):
            continue
        try:
            facts = parse_live2d_package(d)
        except Live2DError as e:
            found.append({"dir": str(d), "ok": False, "error": str(e)})
            continue
        found.append({
            "dir": str(d),
            "ok": True,
            "mainFile": facts["mainFile"],
            "cubismGeneration": facts["cubismGeneration"],
            "version": facts["version"],
            "referencedFiles": facts["referencedCount"],
            "missingReferences": facts["missingFiles"],
            "orphanFiles": facts["orphanFiles"],
            "counts": facts["counts"],
        })
    return found


def _curl_json(url: str, timeout: int = 60):
    r = subprocess.run(
        ["curl", "-s", "--max-time", str(timeout),
         "-H", "Accept: application/vnd.github+json", url],
        capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return {}


def scan_repo(repo: str, branch: str = "HEAD"):
    """只读扫描 GitHub 仓库树，判定是否含 Live2D 模型包。"""
    d = _curl_json(
        "https://api.github.com/repos/%s/git/trees/%s?recursive=1"
        % (repo, branch))
    if "tree" not in d:
        return {"repo": repo, "ok": False,
                "error": str(d)[:200] or "tree API 失败"}
    blobs = [e for e in d["tree"] if e["type"] == "blob"]
    mains = [e for e in blobs
             if e["path"].endswith(MODEL_SUFFIXES)]
    # 按主文件所在目录聚合成「包」
    packages = {}
    for m in mains:
        pkg_dir = str(Path(m["path"]).parent)
        packages.setdefault(pkg_dir, []).append(m)

    out = []
    for pkg_dir, ms in packages.items():
        prefix = pkg_dir + "/" if pkg_dir != "." else ""
        members = [e for e in blobs
                   if e["path"].startswith(prefix)
                   and (e["path"].count("/") == pkg_dir.count("/") + 1
                        or pkg_dir == ".")]
        suffix_counts = {}
        for e in members:
            p = e["path"]
            if p.endswith(".moc3"):
                suffix_counts["moc3"] = suffix_counts.get("moc3", 0) + 1
            elif p.endswith(".moc"):
                suffix_counts["moc"] = suffix_counts.get("moc", 0) + 1
            elif p.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                suffix_counts["textures"] = suffix_counts.get("textures", 0) + 1
            elif p.endswith(".motion3.json"):
                suffix_counts["motions"] = suffix_counts.get("motions", 0) + 1
            elif p.endswith(".exp3.json"):
                suffix_counts["expressions"] = suffix_counts.get("expressions", 0) + 1
            elif p.endswith(".physics3.json"):
                suffix_counts["physics"] = suffix_counts.get("physics", 0) + 1
        out.append({
            "dir": pkg_dir,
            "mainFile": ms[0]["path"].split("/")[-1],
            "mainPath": ms[0]["path"],
            "cubismGeneration": 3 if ms[0]["path"].endswith(".model3.json") else 2,
            "members": len(members),
            "bytes": sum(e.get("size", 0) for e in members),
            "counts": suffix_counts,
        })
    return {
        "repo": repo,
        "ok": True,
        "truncated": bool(d.get("truncated")),
        "totalBlobs": len(blobs),
        "packages": out,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Live2D 模型包扫描器")
    ap.add_argument("--dir", help="扫描本地目录树")
    ap.add_argument("--repo", help="扫描 GitHub 仓库（只读）")
    ap.add_argument("--branch", default="HEAD")
    ap.add_argument("--json-out", help="结果写入此文件")
    args = ap.parse_args(argv)

    if args.repo:
        res = scan_repo(args.repo, args.branch)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.dir:
        res = {"dir": args.dir, "packages": scan_dir(Path(args.dir))}
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        ap.error("需要 --dir 或 --repo")

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
