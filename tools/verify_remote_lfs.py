#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 GitHub 上 LFS 实体的 SHA-256 与本地一致。

背景
----
``git lfs pull`` 与 GitHub LFS batch 端点在本机网络上极慢/超时，
但 ``media.githubusercontent.com/media/<owner>/<repo>/<branch>/<path>``
（LFS 的公开 CDN 入口）可达且直接返回实体字节。

本脚本走这条 CDN，逐个下载 LFS 对象，算 SHA-256，与 git 记录的 oid 比对。
oid 本身就是内容的 SHA-256，因此这是**内容级**校验，而非仅比对长度。

用法：
    python3 tools/verify_remote_lfs.py --repo openworldmap/CubitPlay_Res
    python3 tools/verify_remote_lfs.py --repo ... --branch main --limit 3
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CHUNK = 1 << 20


def lfs_objects(repo_root: Path = REPO_ROOT) -> list[tuple[str, str]]:
    out = subprocess.run(["git", "lfs", "ls-files"], cwd=repo_root,
                         capture_output=True, text=True).stdout
    objs = []
    for line in out.strip().split("\n"):
        if not line.strip():
            continue
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        objs.append((parts[0], parts[2].strip()))
    return objs


def download(url: str, dest: Path, timeout: int = 900) -> int:
    """流式下载并同时算 SHA-256，返回字节数。"""
    h = hashlib.sha256()
    total = 0
    proc = subprocess.Popen(
        ["curl", "-sL", "--max-time", str(timeout), "-o", str(dest), url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    proc.wait()
    if proc.returncode != 0 or not dest.exists():
        raise RuntimeError(f"curl 失败 rc={proc.returncode}")
    with dest.open("rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
            total += len(chunk)
    return total, h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="校验 GitHub 上 LFS 实体的 SHA-256")
    ap.add_argument("--repo", required=True, help="owner/repo")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--limit", type=int, default=0, help="只校验前 N 个")
    ap.add_argument("--json-out", default="", help="把结果写成 JSON")
    args = ap.parse_args(argv)

    objs = lfs_objects()
    if args.limit:
        objs = objs[: args.limit]
    if not objs:
        print("没有 LFS 对象", file=sys.stderr)
        return 1

    base = f"https://media.githubusercontent.com/media/{args.repo}/{args.branch}"
    results = []
    ok = bad = 0
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "obj.bin"
        for oid, path in objs:
            url = f"{base}/{path}"
            t0 = time.time()
            try:
                size, digest = download(url, dest)
                good = digest == oid
            except Exception as e:
                size, digest, good = 0, f"error: {e}", False
            ok += good
            bad += (not good)
            results.append({
                "path": path,
                "expectedSha256": oid,
                "actualSha256": digest,
                "bytes": size,
                "ok": bool(good),
                "durationSec": round(time.time() - t0, 2),
            })
            print(f"  {'OK  ' if good else 'FAIL'} {size:>12,} B  {path}"
                  f"  ({results[-1]['durationSec']}s)")
            if not good:
                print(f"        expected {oid[:24]}  got {str(digest)[:24]}")

    summary = {
        "repo": args.repo,
        "branch": args.branch,
        "checkedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "total": len(results),
        "matched": ok,
        "mismatched": bad,
        "allMatched": bad == 0,
        "objects": results,
    }
    print(f"\nLFS 远端 SHA-256 校验：{ok}/{len(results)} 一致，{bad} 不一致")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"报告已写入 {args.json_out}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
