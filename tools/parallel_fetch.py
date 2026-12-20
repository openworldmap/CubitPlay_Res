#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
并发分片下载器 —— 支持两种通道。

通道 A（默认，GitHub Release 直链）:
    https://github.com/<owner>/<repo>/releases/download/<tag>/<file>
    直接走 release-assets.githubusercontent.com。快，但本机实测会被限流到 0 字节。

通道 B（GitHub API 资产端点）:
    https://api.github.com/repos/<owner>/<repo>/releases/assets/<asset_id>
    需要先查 release 元数据拿 asset_id。慢但稳定，不被封锁。

两个通道都走 Range 分片并发。实测本机出口带宽约 75 KB/s，
144 MB 的资产单文件约需 30-40 分钟。

用法:
    # 通道 A
    python3 tools/parallel_fetch.py URL OUT [--sha256 HEX]

    # 通道 B（自动从 Release 直链解析 asset_id）
    python3 tools/parallel_fetch.py URL OUT --api-asset --sha256 HEX
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (X11; Linux x86_64) CubitPlay_Res/1.0"


def curl(args, timeout=120):
    return subprocess.run(["curl", "-sL", "-A", UA] + args,
                          capture_output=True, text=True, timeout=timeout)


def resolve_api_asset(url: str) -> str | None:
    """从 Release 直链解析出 API 资产端点 URL。"""
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)/releases/download/([^/]+)/(.+)$", url)
    if not m:
        return None
    owner, repo, tag, name = m.groups()
    r = curl(["--max-time", "60", "-H", "Accept: application/vnd.github+json",
              f"https://api.github.com/repos/{owner}/{repo}/releases/tags/{tag}"], timeout=90)
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        return None
    for a in data.get("assets", []):
        if a.get("name") == name:
            return a["url"]
    return None


def head_size(url: str, api: bool = False, tries: int = 4) -> int | None:
    """Range 探测总大小。API 通道需要带 Accept 头。"""
    for i in range(1, tries + 1):
        args = ["--max-time", "60", "-r", "0-0", "-D", "-", "-o", "/dev/null"]
        if api:
            args += ["-H", "Accept: application/octet-stream"]
        args.append(url)
        r = curl(args, timeout=90)
        for line in r.stdout.splitlines():
            if line.lower().startswith("content-range"):
                tail = line.split("/", 1)[1].strip()
                if tail.isdigit():
                    return int(tail)
        if i < tries:
            time.sleep(3 * i)
    return None


def fetch_range(url: str, start: int, end: int, dest: Path, api: bool,
                retries: int = 5, progress=None) -> bool:
    expect = end - start + 1
    tmp = dest.parent / f".{dest.name}.part{start}"
    for attempt in range(1, retries + 1):
        try:
            args = ["--max-time", "300", "--speed-time", "60", "--speed-limit", "512",
                    "-r", f"{start}-{end}", "-o", str(tmp)]
            if api:
                args += ["-H", "Accept: application/octet-stream"]
            args.append(url)
            subprocess.run(["curl", "-sL", "-A", UA] + args, capture_output=True,
                           timeout=330)
            got = tmp.stat().st_size if tmp.is_file() else 0
            if got != expect:
                tmp.unlink(missing_ok=True)
                raise IOError(f"长度不符 {got} != {expect}")
            with open(dest, "r+b") as f:
                f.seek(start)
                f.write(tmp.read_bytes())
            tmp.unlink(missing_ok=True)
            if progress:
                progress(expect)
            return True
        except Exception as e:
            tmp.unlink(missing_ok=True)
            if attempt == retries:
                print(f"\n  块 [{start}-{end}] 最终失败: {e}", file=sys.stderr)
                return False
            time.sleep(2 * attempt)
    return False


def download(url: str, out: Path, sha256: str = "", workers: int = 8,
             chunk: int = 4 * 1024 * 1024, api: bool = False) -> int:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    if api:
        api_url = resolve_api_asset(url)
        if not api_url:
            print("ERROR: 无法解析 API 资产端点", file=sys.stderr)
            return 1
        print(f"  API 端点: {api_url}")
        target = api_url
    else:
        target = url

    total = head_size(target, api=api)
    if not total:
        print("ERROR: 无法确定文件大小", file=sys.stderr)
        return 1
    print(f"  大小: {total:,} B  ({total/1e6:.1f} MB)")

    with open(out, "w+b") as f:
        f.truncate(total)

    n_chunks = (total + chunk - 1) // chunk
    print(f"  分片: {n_chunks} 块 x {chunk//1024//1024}MB  并发 {workers}", flush=True)

    done = [0]
    failed = [0]
    lock = threading.Lock()
    start_t = time.time()

    def progress(n):
        with lock:
            done[0] += n
            el = max(time.time() - start_t, 0.001)
            spd = done[0] / el / 1024
            eta = (total - done[0]) / max(done[0] / el, 1)
            print(f"\r  {done[0]:>12,} / {total:,}  {done[0]*100.0/total:5.1f}%  "
                  f"{spd:6.0f} KB/s  已用 {el:4.0f}s  剩余 ~{eta:4.0f}s",
                  end="", flush=True)

    idxs = list(range(n_chunks))
    next_i = [0]

    def worker():
        while True:
            with lock:
                if next_i[0] >= len(idxs):
                    return
                i = next_i[0]
                next_i[0] += 1
            s = i * chunk
            e = min(s + chunk, total) - 1
            if not fetch_range(target, s, e, out, api, progress=progress):
                with lock:
                    failed[0] += 1

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print()

    if failed[0]:
        print(f"ERROR: {failed[0]} 个分片下载失败", file=sys.stderr)
        return 1

    h = hashlib.sha256()
    with open(out, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    got = h.hexdigest()
    if sha256:
        if got != sha256.lower():
            print(f"ERROR: sha256 不匹配\n  期望 {sha256}\n  实际 {got}", file=sys.stderr)
            return 1
        print(f"  ✅ sha256 匹配: {got}")
    else:
        print(f"  sha256: {got}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("output")
    ap.add_argument("--sha256", default="")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--chunk", type=int, default=4 * 1024 * 1024)
    ap.add_argument("--api-asset", action="store_true",
                    help="走 GitHub API 资产端点（Release 直链被限流时用）")
    args = ap.parse_args()
    print(f"→ {args.url}")
    return download(args.url, args.output, args.sha256, args.workers,
                    args.chunk, args.api_asset)


if __name__ == "__main__":
    raise SystemExit(main())
