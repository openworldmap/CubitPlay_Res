#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量抓取 GitHub 仓库文件到本地目录（走 blob API，带并发）。

为什么需要：``raw.githubusercontent.com`` 在本机极慢且对中文路径编码不可靠；
``media.githubusercontent.com`` 快但要逐个 GET。**blob API 一次返回整个文件
的 base64**，对中小文件（<3MB）是最快的通道，对中文路径也天然可用。

大文件（>3MB）仍应走 ``media.githubusercontent.com``，因为 API 单响应体有上限。

用法:
    python3 gh_fetch_tree.py --repo o/r --out /tmp/dir \
        --include "assets/model/**" --max-size 3000000
"""
from __future__ import annotations

import argparse
import base64
import concurrent.futures as cf
import fnmatch
import hashlib
import json
import subprocess
import sys
from pathlib import Path

API = "https://api.github.com/repos/{repo}/git/trees/{branch}?recursive=1"
BLOB = "https://api.github.com/repos/{repo}/git/blobs/{sha}"
CDN = "https://media.githubusercontent.com/media/{repo}/{branch}/{path}"


def _curl_json(url: str, timeout: int = 90):
    r = subprocess.run(
        ["curl", "-s", "--max-time", str(timeout),
         "-H", "Accept: application/vnd.github+json", url],
        capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return {"_error": r.stdout[:200] or "empty response"}


def fetch_tree(repo: str, branch: str = "HEAD"):
    d = _curl_json(API.format(repo=repo, branch=branch))
    if "tree" not in d:
        raise SystemExit("tree API 失败: %s" % str(d)[:200])
    if d.get("truncated"):
        print("[warn] tree 被截断，文件清单不完整", file=sys.stderr)
    return [e for e in d["tree"] if e["type"] == "blob"]


def matches(path: str, patterns) -> bool:
    if not patterns:
        return True
    for p in patterns:
        if fnmatch.fnmatch(path, p) or fnmatch.fnmatch(path, p.replace("/**", "/*")):
            return True
        # 支持 "dir/**" 前缀匹配
        if p.endswith("/**") and path.startswith(p[:-3] + "/"):
            return True
    return False


def fetch_blob(repo: str, sha: str, timeout: int = 180):
    d = _curl_json(BLOB.format(repo=repo, sha=sha), timeout=timeout)
    if "content" not in d:
        return None, str(d)[:160]
    raw = base64.b64decode(d["content"])
    return raw, hashlib.sha256(raw).hexdigest()


def fetch_cdn(repo: str, branch: str, path: str, out: Path,
              expect: int, timeout: int = 1200):
    import urllib.parse
    url = CDN.format(repo=repo, branch=branch,
                     path=urllib.parse.quote(path))
    part = out.with_suffix(out.suffix + ".part")
    r = subprocess.run(
        ["curl", "-sL", "--max-time", str(timeout), "--retry", "2",
         "-w", "%{http_code}", "-o", str(part), url],
        capture_output=True, text=True)
    code = r.stdout.strip()[-3:]
    if code not in ("200", "206") or not part.is_file():
        return None, "HTTP %s" % code
    got = part.stat().st_size
    if expect and got != expect:
        return None, "size %d != %d" % (got, expect)
    data = part.read_bytes()
    part.unlink(missing_ok=True)
    return data, hashlib.sha256(data).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--branch", default="HEAD")
    ap.add_argument("--include", action="append", default=[],
                    help="glob，可重复")
    ap.add_argument("--max-size", type=int, default=3_000_000,
                    help="超过此大小改走 CDN")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tree = fetch_tree(args.repo, args.branch)
    sel = [e for e in tree if matches(e["path"], args.include)]
    sel.sort(key=lambda e: e["path"])
    print("仓库文件 %d，命中 %d" % (len(tree), len(sel)))

    results = []
    lock = __import__("threading").Lock()

    def work(e):
        p = e["path"]
        target = out / p
        target.parent.mkdir(parents=True, exist_ok=True)
        size = e.get("size", 0)
        if target.is_file() and target.stat().st_size == size:
            data = target.read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            return {"path": p, "size": size, "sha256": sha, "ok": True,
                    "cached": True}
        if size <= args.max_size:
            data, sha = fetch_blob(args.repo, e["sha"])
            if data is None:
                return {"path": p, "size": size, "ok": False, "error": sha}
            target.write_bytes(data)
            return {"path": p, "size": len(data), "sha256": sha, "ok": True,
                    "cached": False}
        data, sha = fetch_cdn(args.repo, args.branch, p, target, size)
        if data is None:
            return {"path": p, "size": size, "ok": False, "error": sha}
        target.write_bytes(data)
        return {"path": p, "size": len(data), "sha256": sha, "ok": True,
                "cached": False}

    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for r in ex.map(work, sel):
            results.append(r)
            with lock:
                mark = "OK " if r["ok"] else "ERR"
                extra = "" if r["ok"] else "  " + r.get("error", "")[:80]
                print("  %s %10d  %s%s" % (mark, r["size"], r["path"], extra))

    ok = sum(1 for r in results if r["ok"])
    print("合计：通过 %d / 失败 %d（共 %d）"
          % (ok, len(results) - ok, len(results)))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps({"repo": args.repo, "branch": args.branch,
                        "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
