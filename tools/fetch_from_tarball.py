#!/usr/bin/env python3
"""
用 codeload tarball 取单个文件（比 raw 直连快得多，本机实测 raw ~1KB/s）。

用法: python3 fetch_from_tarball.py <owner/repo> <branch> <path-in-repo> <dest> [maxsize_mb]
"""
from __future__ import annotations

import os
import subprocess
import sys
import tarfile

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def main():
    repo, br, want, dest = sys.argv[1:5]
    max_mb = float(sys.argv[5]) if len(sys.argv) > 5 else 200.0
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)

    url = f"https://codeload.github.com/{repo}/tar.gz/refs/heads/{br}"
    print(f"-> {url}")
    p = subprocess.Popen(["curl", "-s", "-L", "--max-time", "480", "-A", UA, url],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    found = None
    limit = int(max_mb * 1024 * 1024)
    try:
        with tarfile.open(fileobj=p.stdout, mode="r|gz") as tf:
            for m in tf:
                if not m.isfile():
                    continue
                # 归一化：去掉顶层目录
                parts = m.name.split("/", 1)
                rel = parts[1] if len(parts) > 1 else m.name
                if rel == want or rel.endswith("/" + want) or m.name.endswith("/" + want):
                    if m.size > limit:
                        print(f"❌ 文件过大 {m.size/1e6:.1f}MB > {max_mb}MB")
                        break
                    data = tf.extractfile(m).read()
                    with open(dest, "wb") as f:
                        f.write(data)
                    found = (rel, len(data))
                    break
    except Exception as e:
        print(f"⚠️  tar 读取异常: {e}")
    finally:
        try:
            p.stdout.close()
        except Exception:
            pass
        try:
            p.wait(timeout=10)
        except Exception:
            p.kill()

    if found:
        print(f"✅ {found[0]}  {found[1]} bytes -> {dest}")
        return 0
    print(f"❌ 未在 tarball 中找到 {want}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
