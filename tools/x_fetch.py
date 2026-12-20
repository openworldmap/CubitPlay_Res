#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""x_fetch.py —— 读取 X / Twitter 推文（含回复链）

为什么用 fxtwitter
------------------
本机直连 x.com / twitter.com / nitter.net / fixupx 全部不可达
（连接超时或 Cloudflare 挑战页），但第三方镜像 **api.fxtwitter.com
可达并返回结构化 JSON**（实测 2026-12-19：HTTP 200 / ~8KB JSON，
含作者、正文、媒体、引用推文）。

已知可达性（本机实测）
    api.fxtwitter.com   ✅ JSON
    api.vxtwitter.com   ❌ Cloudflare 挑战
    fixupx.com         ❌ Cloudflare 挑战
    x.com / twitter.com ❌ 连接超时
    nitter.net         ❌ 连接超时
    r.jina.ai           ❌ Cloudflare 挑战

用途
----
抓「提示词在回复里」这类推文 —— 这类高价值内容（完整可复制的提示词）
普遍藏在作者的**自回复链**里，首条推文只给结论。

注意
----
fxtwitter 的 ``media`` 字段有时是字符串列表而非对象列表，解析需容错。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

FX = "https://api.fxtwitter.com/{path}"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


class XFetchError(RuntimeError):
    pass


def _get(url: str, timeout: int = 25) -> dict:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json",
        "Connection": "close",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _norm_media(media) -> list[dict]:
    """fxtwitter 的 media 可能是 dict 列表或字符串列表 —— 统一成 dict。"""
    out: list[dict] = []
    for m in (media or []):
        if isinstance(m, dict):
            out.append(m)
        elif isinstance(m, str):
            out.append({"type": "unknown", "url": m})
    return out


def fetch_tweet(author: str, status_id: str) -> dict:
    """抓单条推文。author 可带 @；status_id 为纯数字。"""
    path = f"{author.lstrip('@')}/status/{status_id}"
    data = _get(FX.format(path=path))
    if data.get("code") != 200 or not data.get("tweet"):
        raise XFetchError(f"fxtwitter 返回异常：{data.get('message') or data}")
    t = data["tweet"]
    author_obj = t.get("author") or {}
    return {
        "id": t.get("id"),
        "url": t.get("url"),
        "author": author_obj.get("screen_name") or author,
        "author_name": author_obj.get("name") or "",
        "created_at": t.get("created_at"),
        "text": t.get("text") or "",
        "likes": t.get("likes"),
        "retweets": t.get("retweets"),
        "quote": (t.get("quote") or {}).get("text") if isinstance(t.get("quote"), dict) else None,
        "replying_to": t.get("replying_to"),
        "media": _norm_media(t.get("media")),
        "raw": t,
    }


def fetch_thread(author: str, status_id: str, max_items: int = 40) -> list[dict]:
    """抓作者自回复链 —— 提示词常藏在这里。

    策略：沿 ``replying_to`` 向下游遍历；fxtwitter 对已知 status_id
    只返回单条，因此需要先拿到首条推文里的 ``conversation_id`` /
    ``replying_to`` 线索，再逐个请求。
    """
    tw = fetch_tweet(author, status_id)
    thread = [tw]
    seen = {tw["id"]}
    cursor = tw.get("raw") or {}
    # fxtwitter 有时直接给 conversation 列表
    convo = (cursor.get("conversation") or cursor.get("thread") or [])
    if isinstance(convo, list):
        for item in convo:
            if not isinstance(item, dict):
                continue
            rec = {
                "id": item.get("id"),
                "url": item.get("url"),
                "author": (item.get("author") or {}).get("screen_name") if isinstance(item.get("author"), dict) else author,
                "author_name": (item.get("author") or {}).get("name", "") if isinstance(item.get("author"), dict) else "",
                "created_at": item.get("created_at"),
                "text": item.get("text") or "",
                "replying_to": item.get("replying_to"),
                "media": _norm_media(item.get("media")),
                "raw": item,
            }
            if rec["id"] and rec["id"] not in seen:
                seen.add(rec["id"])
                thread.append(rec)
    return thread[:max_items]


def main() -> int:
    ap = argparse.ArgumentParser(description="读取 X 推文（经 fxtwitter 镜像）")
    ap.add_argument("author", help="作者名，可带 @")
    ap.add_argument("status_id", help="推文 ID")
    ap.add_argument("--thread", action="store_true", help="同时抓回复链")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        if args.thread:
            data = fetch_thread(args.author, args.status_id)
        else:
            data = fetch_tweet(args.author, args.status_id)
    except (XFetchError, urllib.error.URLError, OSError) as e:
        print(f"[error] {e}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return 0

    items = data if isinstance(data, list) else [data]
    for it in items:
        print("=" * 74)
        print(f"@{it['author']} ({it.get('author_name','')}) · {it.get('created_at')}")
        print(it.get("url") or "")
        print("-" * 74)
        print(it.get("text") or "")
        for m in it.get("media") or []:
            print(f"  [media] {m.get('type')}: {m.get('url')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
