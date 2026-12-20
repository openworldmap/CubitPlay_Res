#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 Patchright（反指纹 Chromium）抓取页面正文与图片。

为什么需要它
------------
纯 ``curl`` / ``requests`` 在中文站点上经常拿到空壳页或反爬页：

- 掘金文章正文靠 JS 渲染 → curl 只拿到 14 字符
- 腾讯新闻正文在 JS 里 → curl 拿到 0 字
- 百度移动版 / 头条搜索有 JS 校验 → curl 直接 403

Patchright 是 Playwright 的反指纹分支，能通过这些校验。本模块把浏览器
能力封成两个可复用动作：

- ``fetch_text(url)``  → 页面可见正文（``innerText``）
- ``fetch_images(url)`` → 正文图片列表（含原始宽高，用于挑高清图）

依赖
----
本仓不绑定虚拟环境。运行时按以下顺序探测解释器：

1. ``$SCRAPLING_PYTHON`` 环境变量
2. ``~/Projects/Scrapling/.venv/bin/python``（本机默认）
3. 当前解释器（若已装 patchright）

用法
----
    python3 tools/browser_fetch.py --url https://example.com
    python3 tools/browser_fetch.py --url ... --images --json-out /tmp/page.json
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"
)

# 常见候选解释器路径
CANDIDATE_PYTHONS = [
    os.environ.get("SCRAPLING_PYTHON", ""),
    str(Path.home() / "Projects/Scrapling/.venv/bin/python"),
    sys.executable,
]


def find_python() -> str:
    """找一个装了 patchright 的解释器。"""
    for cand in CANDIDATE_PYTHONS:
        if not cand:
            continue
        p = shutil.which(cand) or cand
        if not Path(p).exists():
            continue
        r = subprocess.run(
            [p, "-c", "import patchright"],
            capture_output=True, text=True,
        )
        if r.returncode == 0:
            return p
    raise RuntimeError(
        "找不到可用的 patchright 解释器。请设置 $SCRAPLING_PYTHON，"
        "或执行：python3 -m patchright install chromium"
    )


# 浏览器侧脚本：结果以 JSON 打到 stdout
_BROWSER_SCRIPT = r'''
import json, sys
from patchright.sync_api import sync_playwright

url = sys.argv[1]
want_images = sys.argv[2] == "1"
min_width = int(sys.argv[3])
wait_ms = int(sys.argv[4])

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"

out = {"url": url, "ok": False, "status": None, "title": "", "text": "", "images": [], "error": None}
try:
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = b.new_context(user_agent=UA, locale="zh-CN", viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        r = pg.goto(url, timeout=60000, wait_until="domcontentloaded")
        out["status"] = r.status if r else None
        if wait_ms:
            pg.wait_for_timeout(wait_ms)
        out["title"] = pg.title()
        out["text"] = pg.evaluate("document.body ? document.body.innerText : ''")
        if want_images:
            imgs = pg.eval_on_selector_all(
                "img",
                "els=>els.map(e=>({src:e.currentSrc||e.src||'', w:e.naturalWidth||0,"
                " h:e.naturalHeight||0, alt:e.alt||''}))",
            )
            out["images"] = [i for i in imgs if i.get("w", 0) >= min_width]
        out["ok"] = True
        ctx.close(); b.close()
except Exception as exc:
    out["error"] = f"{type(exc).__name__}: {exc}"

print("@@JSON@@" + json.dumps(out, ensure_ascii=False))
'''


def _run_browser(py: str, url: str, want_images: bool,
                 min_width: int, wait_ms: int, timeout: int) -> dict:
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False,
                                     encoding="utf-8") as fh:
        fh.write(_BROWSER_SCRIPT)
        script_path = fh.name
    try:
        r = subprocess.run(
            [py, script_path, url, "1" if want_images else "0",
             str(min_width), str(wait_ms)],
            capture_output=True, text=True, timeout=timeout,
        )
        for line in r.stdout.splitlines():
            if line.startswith("@@JSON@@"):
                return json.loads(line[len("@@JSON@@"):])
        return {"url": url, "ok": False, "error":
                f"浏览器无 JSON 输出 (rc={r.returncode}): {r.stderr[-500:]}"}
    except subprocess.TimeoutExpired:
        return {"url": url, "ok": False, "error": f"超时 {timeout}s"}
    finally:
        Path(script_path).unlink(missing_ok=True)


def fetch(url: str, want_images: bool = False, min_width: int = 800,
          wait_ms: int = 2500, timeout: int = 180) -> dict:
    """抓取页面。返回 dict: ok/status/title/text/images/error。"""
    py = find_python()
    return _run_browser(py, url, want_images, min_width, wait_ms, timeout)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Patchright 浏览器抓取")
    ap.add_argument("--url", required=True)
    ap.add_argument("--images", action="store_true", help="同时返回正文图片")
    ap.add_argument("--min-width", type=int, default=800)
    ap.add_argument("--wait-ms", type=int, default=2500)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--text-out", default=None)
    args = ap.parse_args(argv)

    res = fetch(args.url, args.images, args.min_width, args.wait_ms, args.timeout)
    if res.get("ok"):
        print(f"[OK] status={res.get('status')} title={res.get('title','')[:60]!r} "
              f"text_len={len(res.get('text') or '')} "
              f"images={len(res.get('images') or [])}")
    else:
        print(f"[FAIL] {res.get('error')}", file=sys.stderr)

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON: {args.json_out}")
    if args.text_out and res.get("text"):
        Path(args.text_out).write_text(res["text"], encoding="utf-8")
        print(f"TEXT: {args.text_out}")
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
