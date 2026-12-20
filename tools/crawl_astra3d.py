#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""crawl_astra3d.py —— 批量抓取 astra3d.app 的 GPT-6 Astra 提示词库

站点结构：/prompts/<slug>，每页含一段可复制的完整提示词（英文原文 +
偶尔的中文原版）。站点 robots.txt 允许抓取 /prompts/*（仅禁 /admin /api）。

为什么需要专门脚本
------------------
- 229 个页面必须**限速**抓取，否则会被服务端按 IP 限流；
- 每页需要提取**提示词正文**而不是页面描述 —— 通用正文抽取器会把
  导航/按钮文案当成正文，必须定位到提示词容器；
- 需要**增量续跑**：中断后从已完成处继续，不重复请求。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

BASE = "https://astra3d.app/prompts/"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def _get(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "close",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    return raw.decode("utf-8", "replace")


def _strip(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t 　]+", " ", s)
    s = re.sub(r"\n\s*\n\s*\n+", "\n\n", s)
    return s.strip()


# 相关推荐卡片 —— 必须先剔除，否则会把邻近 prompt 的摘要串进正文
_CARD_BLOCK = re.compile(r'<article[^>]*class="[^"]*prompt-card[^"]*"[^>]*>.*?</article>', re.S)

# 提示词正文所在的容器特征（按优先级）
_PROMPT_CONTAINERS = (
    # 详情页正文：<pre class="... whitespace-pre-wrap ...">
    r'<pre[^>]*>(.*?)</pre>',
    r'<div[^>]*class="[^"]*(?:prompt-body|prompt-content|prompt-full)[^"]*"[^>]*>(.*?)</div>',
)


def extract_prompt(page: str) -> tuple[str, str]:
    """返回 (标题, 提示词正文)。

    注意顺序：先剔除 prompt-card（相关推荐卡片），再从 <pre> 取正文。
    否则会把邻近 prompt 的标题/摘要粘到当前 prompt 开头。
    """
    tm = re.search(r"<title>(.*?)</title>", page, re.S)
    title = _strip(tm.group(1)) if tm else ""

    # 1) 剔除推荐卡片与侧栏
    clean = _CARD_BLOCK.sub(" ", page)
    clean = re.sub(r"<(script|style|nav|header|footer)\b.*?</\1>", " ", clean, flags=re.S | re.I)

    # 2) <pre> 优先 —— 详情页提示词正文所在
    best = ""
    for m in re.finditer(r'<pre[^>]*>(.*?)</pre>', clean, re.S):
        txt = _strip(m.group(1))
        if len(txt) > len(best):
            best = txt
    if len(best) < 120:
        for pat in _PROMPT_CONTAINERS[1:]:
            for m in re.finditer(pat, clean, re.S):
                txt = _strip(m.group(1))
                if len(txt) > len(best):
                    best = txt

    if len(best) < 200:
        # 退路：取最长连续文本段
        body = _strip(clean)
        blocks = [b for b in body.split("\n\n") if len(b) > 200]
        if blocks:
            best = max(blocks, key=len)
    return title, best


def slug_meta(page: str) -> dict:
    """从 <head>/og 里取分类、描述等元数据。"""
    out = {}
    for key, pat in (
        ("description", r'<meta[^>]+name="description"[^>]+content="([^"]*)"'),
        ("og_description", r'<meta[^>]+property="og:description"[^>]+content="([^"]*)"'),
        ("og_title", r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"'),
    ):
        m = re.search(pat, page, re.S)
        if m:
            out[key] = html.unescape(m.group(1))
    return out


def fetch_one(slug: str) -> dict:
    url = BASE + slug
    try:
        page = _get(url)
    except Exception as e:                       # noqa: BLE001
        return {"slug": slug, "url": url, "error": f"{type(e).__name__}: {e}"}
    title, prompt = extract_prompt(page)
    return {
        "slug": slug,
        "url": url,
        "title": title,
        "prompt": prompt,
        "prompt_chars": len(prompt),
        **slug_meta(page),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--urls", required=True, help="slug 列表 JSON（字符串数组）")
    ap.add_argument("--out", required=True, help="输出 JSON 路径")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--delay", type=float, default=0.35, help="每请求后额外延迟")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    slugs = json.loads(Path(args.urls).read_text())
    if args.limit:
        slugs = slugs[: args.limit]

    out_path = Path(args.out)
    done: dict[str, dict] = {}
    if out_path.exists():
        for rec in json.loads(out_path.read_text()):
            done[rec["slug"]] = rec
        print(f"已有 {len(done)} 条，跳过（增量续跑）", file=sys.stderr)

    todo = [s for s in slugs if s not in done]
    print(f"待抓 {len(todo)} 条，并发 {args.workers}", file=sys.stderr)

    ok = fail = 0
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(fetch_one, s): s for s in todo}
        for fut in cf.as_completed(futs):
            slug = futs[fut]
            rec = fut.result()
            done[slug] = rec
            if rec.get("error"):
                fail += 1
                print(f"  ✗ {slug}: {rec['error']}", file=sys.stderr)
            else:
                ok += 1
                print(f"  ✓ {slug}  {rec['prompt_chars']} chars", file=sys.stderr)
            time.sleep(args.delay)

    ordered = [done[s] for s in slugs if s in done]
    out_path.write_text(json.dumps(ordered, ensure_ascii=False, indent=1))
    print(f"\n完成：成功 {ok}，失败 {fail}，累计 {len(ordered)} → {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
