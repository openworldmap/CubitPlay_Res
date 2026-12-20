#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 GitHub 上 LFS 实体的 SHA-256 与本地一致。

背景
----
``git lfs pull`` 与 GitHub LFS batch 端点在本机网络上极慢/超时，
但 ``media.githubusercontent.com/media/<owner>/<repo>/<branch>/<path>``
是 LFS 的 CDN 通道，可直接取实体。

本脚本走该通道下载每个 LFS 对象，算 SHA-256，与本地文件比对。

并发
----
串行下载在本机带宽下极慢（单个 <1MB 文件都可能超过 900s 超时），
所以用线程池并发拉取，并给每个请求独立的长超时。

断点续传
--------
下载写入 ``.part`` 临时文件并支持 ``Range`` 续传，网络抖动不会重头再来。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MEDIA = "https://media.githubusercontent.com/media/{repo}/{branch}/{path}"


def lfs_objects(repo_root: Path) -> list[tuple[str, str, Path]]:
    """返回 [(oid, relpath, local_abs_path)]，来自 git lfs ls-files。"""
    out = subprocess.run(
        ["git", "lfs", "ls-files"], cwd=str(repo_root),
        capture_output=True, text=True, check=True,
    ).stdout
    objs = []
    for line in out.strip().splitlines():
        if not line.strip():
            continue
        parts = line.split()
        # 格式： <oid> * <path>
        if len(parts) >= 3 and parts[1] == "*":
            oid, rel = parts[0], parts[2]
        elif len(parts) == 2:
            oid, rel = parts[0], parts[1]
        else:
            continue
        objs.append((oid, rel, (repo_root / rel)))
    return objs


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url: str, dest: Path, timeout: int = 3600) -> tuple[bool, str]:
    """下载 url 到 dest（支持 Range 续传）。返回 (ok, message)。"""
    part = dest.with_suffix(dest.suffix + ".part")
    last = "unknown"
    for attempt in range(12):
        have = part.stat().st_size if part.exists() else 0
        cmd = ["curl", "-sL", "--max-time", str(timeout), "-w", "%{http_code}",
               "--output", str(part) + ".seg"]
        if have:
            # 只用 Range 头续传；不要再叠加 -C -（二者冲突会导致
            # 服务端返回完整内容而 curl 报 33/36，文件被截断重写）
            cmd += ["-H", f"Range: bytes={have}-"]
        cmd += [url]
        r = subprocess.run(cmd, capture_output=True, text=True)
        code = (r.stdout or "").strip()[-3:]
        seg = Path(str(part) + ".seg")
        if r.returncode == 0 and seg.exists() and seg.stat().st_size > 0:
            # 关键：服务端若忽略 Range 返回 200（全文），必须覆盖而非追加，
            # 否则文件内容重复，SHA-256 必然不符。
            if have and code == "206":
                with part.open("ab") as out, seg.open("rb") as fh:
                    shutil.copyfileobj(fh, out)
            else:
                shutil.copyfile(str(seg), str(part))
            seg.unlink(missing_ok=True)
            shutil.move(str(part), str(dest))
            return True, "ok"
        if seg.exists():
            # 即使 curl 报错也可能拿到了部分数据，先追加再重试
            with part.open("ab") as out, seg.open("rb") as fh:
                shutil.copyfileobj(fh, out)
            seg.unlink(missing_ok=True)
        last = f"curl rc={r.returncode} (已累计 {part.stat().st_size if part.exists() else 0} B)"
        time.sleep(2 + attempt * 2)
    return False, last


def verify_one(repo: str, branch: str, oid: str, rel: str, local: Path,
               workdir: Path) -> dict:
    url = MEDIA.format(repo=repo, branch=branch, path=rel)
    dest = workdir / Path(rel).name
    local_sha = sha256_of(local) if local.exists() else None
    rec = {"path": rel, "oid": oid, "localSha256": local_sha,
           "localSize": local.stat().st_size if local.exists() else None,
           "remoteSize": None, "remoteSha256": None, "ok": False, "note": ""}

    t0 = time.time()
    ok, msg = fetch(url, dest)
    rec["note"] = msg
    if not ok:
        rec["note"] = f"下载失败: {msg}"
        return rec
    rec["remoteSize"] = dest.stat().st_size
    rec["remoteSha256"] = sha256_of(dest)
    rec["ok"] = (rec["remoteSha256"] == local_sha)
    rec["seconds"] = round(time.time() - t0, 1)
    if not rec["ok"]:
        rec["note"] = "SHA-256 不一致"
    dest.unlink(missing_ok=True)
    return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="校验 GitHub LFS 实体 SHA-256")
    ap.add_argument("--repo", required=True, help="owner/name")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--repo-root", default=".", help="本地仓库根目录")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--only", default=None, help="只校验路径包含该子串的对象")
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    objs = lfs_objects(root)
    if args.only:
        objs = [o for o in objs if args.only in o[1]]
    if not objs:
        print("没有 LFS 对象可校验", file=sys.stderr)
        return 2

    print(f"LFS 对象 {len(objs)} 个，并发 {args.workers}，仓库 {args.repo}@{args.branch}")
    workdir = Path(tempfile.mkdtemp(prefix="lfsverify_"))
    results = []
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {
                ex.submit(verify_one, args.repo, args.branch, oid, rel, local, workdir):
                    rel for oid, rel, local in objs
            }
            for fut in concurrent.futures.as_completed(futs):
                rel = futs[fut]
                try:
                    rec = fut.result()
                except Exception as exc:  # noqa: BLE001
                    rec = {"path": rel, "ok": False, "note": f"异常: {exc}"}
                results.append(rec)
                flag = "OK  " if rec.get("ok") else "FAIL"
                print(f"  {flag} {rec.get('remoteSize') or 0:>12,}  {rel}  ({rec.get('note','')})")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    ok_n = sum(1 for r in results if r.get("ok"))
    total = len(results)
    print(f"\n合计：通过 {ok_n} / 失败 {total - ok_n} （共 {total} 个）")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps({"repo": args.repo, "branch": args.branch,
                        "passed": ok_n, "total": total, "results": results},
                       ensure_ascii=False, indent=2),
            encoding="utf-8")
        print(f"JSON: {args.json_out}")
    return 0 if ok_n == total else 1


if __name__ == "__main__":
    sys.exit(main())
