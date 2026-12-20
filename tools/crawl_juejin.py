#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""crawl_juejin.py —— 批量抓取掘金文章正文（含提示词）

为什么走 API 而不是抓 HTML
--------------------------
掘金文章页是纯 CSR：HTML 里没有正文（实测 <article class="markdown-body">
不存在，页面仅 ~2.4KB），正文由前端异步拉取。直接抓 HTML 只会得到空壳。

可用端点（实测 2026-12-19）：
    POST https://api.juejin.cn/content_api/v1/article/detail
    body: {"article_id": "<id>", "client_type": 2608}

坑位：
- 只传 ``article_id`` 会返回 ``err_no=2 参数错误``；
- 必须同时传 ``client_type=2608``，否则 ``err_no=404 内容为空``；
- 搜索 API 与详情 API 不是同一个 host 路径前缀，前者是
  ``/search_api/v1/search``，后者是 ``/content_api/v1/article/detail``。

正文在 ``data.article_info.markdown_content``（Markdown 源），
或 ``data.article_info.content``（渲染后的 HTML）。优先用 markdown_content。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

DETAIL_API = "https://api.juejin.cn/content_api/v1/article/detail"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def _post_json(url: str, payload: dict, timeout: int = 30) -> dict:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body, headers={
        "User-Agent": UA,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Connection": "close",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def fetch_article(article_id: str) -> dict:
    try:
        resp = _post_json(DETAIL_API, {"article_id": article_id, "client_type": 2608})
    except Exception as e:                       # noqa: BLE001
        return {"article_id": article_id, "error": f"{type(e).__name__}: {e}"}
    if resp.get("err_no") != 0:
        return {"article_id": article_id,
                "error": f"err_no={resp.get('err_no')} {resp.get('err_msg')}"}
    info = (resp.get("data") or {}).get("article_info") or {}
    # 正文字段优先级（实测 2026-12-19）：
    #   mark_content     —— Markdown 源，最完整（~6.8KB）
    #   content          —— 有时为空
    #   web_html_content —— 渲染 HTML 的兜底
    md = (info.get("mark_content") or info.get("markdown_content")
          or info.get("content") or "")
    if not md:
        md = re.sub(r"<[^>]+>", " ", info.get("web_html_content") or "")
    return {
        "article_id": article_id,
        "title": info.get("title") or "",
        "brief": info.get("brief_content") or "",
        "markdown": md,
        "chars": len(md),
        "ctime": info.get("ctime"),
        "mtime": info.get("mtime"),
        "view_count": info.get("view_count"),
        "digg_count": info.get("digg_count"),
        "comment_count": info.get("comment_count"),
        "collect_count": info.get("collect_count"),
        "tags": [t.get("tag_name") for t in (info.get("tag_list") or [])],
        "cover": info.get("cover_image_url") or "",
        "url": f"https://juejin.cn/post/{article_id}",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True, help="article_id 列表 JSON")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--delay", type=float, default=0.4)
    args = ap.parse_args()

    ids = json.loads(Path(args.ids).read_text())
    out_path = Path(args.out)
    done: dict[str, dict] = {}
    if out_path.exists():
        for rec in json.loads(out_path.read_text()):
            done[rec["article_id"]] = rec
        print(f"已有 {len(done)} 条，跳过", file=sys.stderr)

    todo = [i for i in ids if i not in done]
    ok = fail = 0
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(fetch_article, i): i for i in todo}
        for fut in cf.as_completed(futs):
            aid = futs[fut]
            rec = fut.result()
            done[aid] = rec
            if rec.get("error"):
                fail += 1
                print(f"  ✗ {aid}: {rec['error']}", file=sys.stderr)
            else:
                ok += 1
                print(f"  ✓ {aid}  {rec['chars']:>7} chars  {rec['title'][:48]}", file=sys.stderr)
            time.sleep(args.delay)

    ordered = [done[i] for i in ids if i in done]
    out_path.write_text(json.dumps(ordered, ensure_ascii=False, indent=1))
    print(f"\n完成：成功 {ok} 失败 {fail} 累计 {len(ordered)} → {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
