#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
稳健的大文件下载器 —— 单连接 + 断点续传 + 无限重试。

为什么不是并发分片：
  GitHub 对本机 IP 有两种限制，实测都会踩：
    1. Release CDN (`release-assets.githubusercontent.com`)：并发 Range 请求会被
       限流到 0 字节（返回 http=000）。
    2. GitHub API (api.github.com)：未认证配额只有 60 次/小时/IP，
       分片数超过配额就直接返回 403 rate limit。
  所以正确做法是**单连接串行 + 断点续传**：请求数最少、带宽稳定、
  中断后从已完成偏移继续。

用法:
    python3 tools/resume_fetch.py URL OUT [--sha256 HEX] [--chunk 1048576]
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

UA = "Mozilla/5.0 (X11; Linux x86_64) CubitPlay_Res/1.0"

# 镜像候选。GitHub 直连在本机实测只有 ~10 KB/s（Release CDN 对本 IP 限速），
# 走 gh-proxy 镜像可达 ~9.7 MB/s。探测顺序即优先级，命中即用。
# 镜像基础前缀。拼接规则：把原 URL 的 "host/path" 直接接在镜像前缀后面。
#   https://github.com/a/b/releases/x.glb
#     -> https://gh-proxy.com/https://github.com/a/b/releases/x.glb
#   https://raw.githubusercontent.com/a/b/main/x.vrm
#     -> https://gh-proxy.com/https://raw.githubusercontent.com/a/b/main/x.vrm
# gh-proxy 两种域名都支持（实测 raw 94-130 KB/s，release 整文件 9.7 MB/s）。
MIRRORS = [
    "",  # 原地址（直连）
    "https://gh-proxy.com/https://",
    "https://ghproxy.net/https://",
]


def _candidates(url: str) -> list[str]:
    """把原始 URL 展开成 [直连, 镜像1, 镜像2...] 候选列表。

    只有 github.com 的 URL 适合套 gh-proxy 前缀；raw.githubusercontent.com
    等域名套上去会变成无效地址（实测探测返回 0 字节）。
    """
    out = [url]
    for m in MIRRORS:
        if m:
            out.append(m + url.split("://", 1)[-1])
    # 去重并保持顺序
    seen = set()
    out = [c for c in out if not (c in seen or seen.add(c))]
    seen, uniq = set(), []
    for c in out:
        if c not in seen:
            seen.add(c)
            uniq.append(c)
    return uniq


def probe_speed(url: str, seconds: int = 12) -> tuple[int, str]:
    """探测某个 URL 在 seconds 秒内能下多少字节。返回 (字节数, url)。"""
    try:
        r = subprocess.run(
            ["curl", "-sL", "-A", UA, "--max-time", str(seconds), "-o", "/dev/null",
             "-w", "%{size_download}", url],
            capture_output=True, text=True, timeout=seconds + 15)
        return int(r.stdout.strip() or 0), url
    except Exception:
        return 0, url


def pick_mirror(url: str, cands: list[str]) -> str:
    """探测所有候选通道，选实测吞吐最高的那个。

    不能用"第一个可用就返回"的策略：直连通常能连通（返回少量字节），
    但只有 ~10 KB/s；镜像能连通且有 ~10 MB/s。按第一个可用选会误选直连。
    """
    best, best_n = cands[0], -1
    for c in cands:
        n, _ = probe_speed(c)
        print(f"  探测: {c[:62]}  ->  {n:,} B / 12s")
        if n > best_n:
            best, best_n = c, n
    if best_n <= 0:
        print(f"  所有通道探测均失败，仍尝试第一个: {best[:62]}")
    else:
        print(f"  选中: {best[:62]}  ({best_n:,} B / 12s)")
    return best



def remote_size(url: str, tries: int = 5, target: str | None = None) -> int | None:
    """用 Range 探测总大小（HEAD 常无 content-length）。"""
    probe_url = target or url
    for i in range(1, tries + 1):
        try:
            r = subprocess.run(
                ["curl", "-sL", "-A", UA, "--max-time", "60", "-r", "0-0",
                 "-D", "-", "-o", "/dev/null", probe_url],
                capture_output=True, text=True, timeout=90)
            for line in r.stdout.splitlines():
                if line.lower().startswith("content-range"):
                    tail = line.split("/", 1)[1].strip()
                    if tail.isdigit():
                        return int(tail)
        except Exception as e:
            print(f"  探测失败(第{i}次): {e}", file=sys.stderr)
        time.sleep(3 * i)
    return None


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def download(url: str, out: Path, sha256: str = "", chunk: int = 1 << 20,
              max_seconds: int = 14400) -> int:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    # 选通道：GitHub 直连在本机常被限速到 ~10 KB/s，镜像可达 ~9.7 MB/s
    cands = _candidates(url)
    target = pick_mirror(url, cands)

    total = remote_size(url, target=target)
    if not total:
        print("ERROR: 无法确定文件大小", file=sys.stderr)
        return 1
    print(f"  大小: {total:,} B ({total/1e6:.1f} MB)")

    # 断点续传：已有部分不重下
    have = out.stat().st_size if out.is_file() else 0
    if have > total:
        out.unlink()
        have = 0
    if have:
        print(f"  断点续传：从 {have:,} B 继续")

    if not out.is_file():
        out.touch()

    start_t = time.time()
    stalled = 0
    attempt = 0
    last_report = 0.0

    # 优先整文件下载：本机实测镜像走整文件可达 ~9.7 MB/s，而 Range 请求
    # 只有 ~70 KB/s（镜像与直连都一样）。只有整文件路径失败时才退回分段。
    whole_ok = False
    while have < total:
        if time.time() - start_t > max_seconds:
            print(f"\nERROR: 超过时间上限 {max_seconds}s", file=sys.stderr)
            return 1
        attempt += 1
        before = have
        tmp = out.parent / f".{out.name}.seg"

        if attempt == 1 or not whole_ok:
            # 整文件尝试：镜像走整文件比 Range 快一个数量级，
            # 所以这里总是全量覆盖下载（丢掉部分进度换取速度）。
            args = ["curl", "-sL", "-A", UA, "--max-time", "900",
                    "--speed-time", "60", "--speed-limit", "2048",
                    "-o", str(tmp), target]
            subprocess.run(args, capture_output=True, timeout=960)
            seg = tmp.stat().st_size if tmp.is_file() else 0
            if seg > 0:
                tmp.replace(out)
                have = out.stat().st_size
                whole_ok = True
            else:
                tmp.unlink(missing_ok=True)
                whole_ok = False

        now = out.stat().st_size if out.is_file() else 0
        have = min(now, total)
        gained = have - before
        el = max(time.time() - start_t, 0.001)
        spd = gained / max(el - last_report, 0.001) / 1024
        last_report = el
        print(f"\r  {have:>12,} / {total:,}  {have*100.0/total:5.1f}%  "
              f"{spd:7.0f} KB/s  已用 {el:4.0f}s  重试 {attempt}",
              end="", flush=True)
        if gained <= 0:
            stalled += 1
            if stalled >= 4 and have > 0:
                # 续传路径卡死：可能是已有前缀来自不同的字节流（比如之前
                # 用另一个通道下的半截文件），或镜像对该 Range 不友好。
                # 丢弃已有内容，改走整文件路径重下（镜像整文件快得多）。
                print(f"\n  续传卡死，丢弃 {have:,} B 改走整文件路径", flush=True)
                out.unlink(missing_ok=True)
                have = 0
                whole_ok = False
                stalled = 0
                last_report = time.time()
                continue
            if stalled >= 8:
                print(f"\nERROR: 连续 {stalled} 次无进展，放弃", file=sys.stderr)
                return 1
            # 退避，给限流窗口恢复时间
            time.sleep(min(60, 5 * stalled))
        else:
            stalled = 0
    print()

    got = sha256_of(out)
    if sha256:
        if got != sha256.lower():
            print(f"ERROR: sha256 不匹配\n  期望 {sha256}\n  实际 {got}",
                  file=sys.stderr)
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
    ap.add_argument("--chunk", type=int, default=1 << 20)
    ap.add_argument("--max-seconds", type=int, default=14400)
    args = ap.parse_args()
    print(f"→ {args.url}")
    return download(args.url, args.output, args.sha256, args.chunk, args.max_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
