#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""下载 GitHub 仓库中的单个文件（支持中文路径），带断点续传与 SHA 校验。

为什么不用 raw.githubusercontent.com 直连：中文路径需要 URL 编码，
且该端点在本机极慢。本脚本优先走
``media.githubusercontent.com/media/<o>/<r>/<branch>/<path>``（LFS CDN 同款路由），
失败再退回 ``raw.githubusercontent.com``。

用法:
    python3 gh_get_file.py --repo o/r --path "大肥鱼.moc3" --out /tmp/x.moc3
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

CDN = "https://media.githubusercontent.com/media/{repo}/{branch}/{path}"
RAW = "https://raw.githubusercontent.com/{repo}/{branch}/{path}"


def candidates(repo: str, path: str, branch: str):
    enc = urllib.parse.quote(path)
    for tmpl in (CDN, RAW):
        yield tmpl.format(repo=repo, branch=branch, path=enc)


def head_size(url: str) -> int | None:
    r = subprocess.run(
        ["curl", "-sIL", "--max-time", "60", "-o", "/dev/null",
         "-w", "%{http_code} %{size_download} %{url_effective}\n", url],
        capture_output=True, text=True)
    code = r.stdout.strip().split(" ")[0] if r.stdout.strip() else "000"
    if code in ("200", "206"):
        # 再用 1 字节 Range 读权威大小
        r2 = subprocess.run(
            ["curl", "-s", "--max-time", "60", "-D", "-", "-o", "/dev/null",
             "-r", "0-0", url], capture_output=True, text=True)
        for line in r2.stdout.splitlines():
            low = line.lower()
            if low.startswith("content-range:") and "/" in line:
                try:
                    return int(line.rsplit("/", 1)[1].strip())
                except ValueError:
                    pass
    return None


def download(url: str, out: Path, expect: int | None, timeout: int = 900) -> bool:
    """带**断点续传**的下载。

    ⚠️ 踩过的坑：用 ``curl --retry`` 时，curl 每次重试都会**重写**目标文件，
    于是 ``.part`` 从头开始（甚至被清零），大文件在慢速通道上永远下不完。
    正确做法是 ``-C -``（自动续传）+ 手动循环重试，保留已下载的字节。

    还要区分两种响应：
      · 206 Partial Content → 服务器支持 Range，可以**追加**；
      · 200 OK             → 服务器忽略了 Range（返回完整文件），
                             此时**必须覆盖**写，否则会拼出损坏文件。
    """
    part = out.with_suffix(out.suffix + ".part")
    url = url.replace(" ", "%20")

    for attempt in range(4):
        have = part.stat().st_size if part.is_file() else 0
        cmd = ["curl", "-sL", "--max-time", str(timeout)]
        if have:
            cmd += ["-C", "-"]
        cmd += ["-w", "%{http_code}", "-o", str(part), url]
        r = subprocess.run(cmd, capture_output=True, text=True)
        code = r.stdout.strip()[-3:]
        if code not in ("200", "206"):
            print("  HTTP %s" % code)
            time.sleep(3 * (attempt + 1))
            continue
        if not part.is_file() or part.stat().st_size == 0:
            print("  空文件")
            time.sleep(3 * (attempt + 1))
            continue
        got = part.stat().st_size
        if expect and got == expect:
            os.replace(part, out)
            return True
        if expect and got > expect:
            print("  超出期望大小 %d > %d，重置" % (got, expect))
            part.unlink(missing_ok=True)
            time.sleep(3 * (attempt + 1))
            continue
        print("  已得 %d/%d 字节，继续续传" % (got, expect or 0))
        time.sleep(2)

    return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--path", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--branch", default="HEAD")
    ap.add_argument("--expect-size", type=int, default=None)
    ap.add_argument("--sha256", default=None, help="期望的 sha256（给出则强制校验）")
    args = ap.parse_args(argv)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    expect = args.expect_size
    for url in candidates(args.repo, args.path, args.branch):
        if expect is None:
            expect = head_size(url)
        print("GET %s" % url)
        if download(url, out, expect):
            h = hashlib.sha256(out.read_bytes()).hexdigest()
            size = out.stat().st_size
            print("  OK %d bytes sha256=%s" % (size, h))
            if args.sha256 and h.lower() != args.sha256.lower():
                print("  ✗ sha256 不符（期望 %s）" % args.sha256)
                return 1
            print("OUT %s" % out)
            return 0
        print("  失败，尝试下一个通道")
    print("所有通道失败")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
