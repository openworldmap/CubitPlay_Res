#!/usr/bin/env python3
"""
GitHub raw 镜像加速下载器（针对 raw.githubusercontent 直连 ~10KB/s 的问题）。

镜像候选（国内可达）：
  https://gh-proxy.com/         https://ghfast.top/
  https://ghproxy.net/          https://mirror.ghproxy.com/
  https://gh.api.99988866.xyz/  https://ghproxy.cn/

策略：并发探测多个镜像 -> 选最快可用者 -> 下载 -> 用 GLB header 校验完整性。
"""
from __future__ import annotations

import concurrent.futures as cf
import os
import struct
import subprocess
import sys
import time

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

PREFIXES = [
    "https://ghfast.top/",
    "https://gh-proxy.com/",
    "https://ghproxy.net/",
    "https://ghproxy.cn/",
    "https://mirror.ghproxy.com/",
    "https://gh.api.99988866.xyz/",
]

RAW = "https://raw.githubusercontent.com/{repo}/{br}/{path}"


def build_urls(repo, br, path):
    p = path.replace(" ", "%20")
    urls = [RAW.format(repo=repo, br=br, path=p)]
    for pre in PREFIXES:
        urls.append(pre + RAW.format(repo=repo, br=br, path=p))
    return urls


def probe(url, need_bytes=1024, timeout=25):
    """测速：下载 need_bytes 字节，看耗时。"""
    t0 = time.time()
    try:
        r = subprocess.run(
            ["curl", "-s", "-L", "--max-time", str(timeout), "-A", UA,
             "-r", f"0-{need_bytes - 1}", "-o", "/dev/null",
             "-w", "%{http_code}", url],
            capture_output=True, text=True, timeout=timeout + 8)
        code = r.stdout.strip()
        dt = max(time.time() - t0, 0.001)
        if code == "206" or code == "200":
            return url, need_bytes / dt / 1024.0
    except Exception:
        pass
    return url, 0.0


def download(url, dest, timeout=300):
    cmd = ["curl", "-s", "-L", "--max-time", str(timeout), "-A", UA, "-o", dest,
           "-w", "%{http_code}", url]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 15)
    return r.stdout.strip()


def glb_ok(path):
    if not os.path.exists(path) or os.path.getsize(path) < 1024:
        return False, "too small"
    with open(path, "rb") as f:
        head = f.read(12)
    if len(head) < 12:
        return False, "short header"
    magic, _v, length = struct.unpack("<III", head)
    if magic != 0x46546C67:
        return False, f"not GLB (magic=0x{magic:08x})"
    actual = os.path.getsize(path)
    if actual < length:
        return False, f"truncated {actual}/{length}"
    return True, f"ok {actual}B"


def fetch(repo, br, path, dest, prefer=None):
    urls = build_urls(repo, br, path)
    order = [u for u in urls if prefer and prefer in u] + [u for u in urls if not (prefer and prefer in u)]
    best = None
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for u, speed in ex.map(probe, order[:6]):
            print(f"   probe {speed:8.1f} KB/s  {u[:72]}")
            if speed > 0 and (best is None or speed > best[1]):
                best = (u, speed)
    if not best:
        print("   ! 所有镜像都不可用，回退直连")
        best = (urls[0], 0)

    url = best[0]
    print(f"   -> 使用 {url[:80]}  ({best[1]:.1f} KB/s)")
    code = download(url, dest)
    ok, why = glb_ok(dest)
    return ok, f"http {code} / {why}"


if __name__ == "__main__":
    repo, br, path, dest = sys.argv[1:5]
    prefer = sys.argv[5] if len(sys.argv) > 5 else None
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    ok, info = fetch(repo, br, path, dest, prefer)
    print(f"{'✅' if ok else '❌'} {info}  -> {dest}")
    raise SystemExit(0 if ok else 1)
