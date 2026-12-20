#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""web_fetch.py —— 通用网页正文抓取（标准库实现）

与 `web_search.py` 配套：search 负责「找到」，本工具负责「读到正文」。

为什么不用第三方库
------------------
本机对多数站点可达性受限（Google / Reddit / DuckDuckGo 均不可达），
需要的是**能跑就够**的最小抓取器：标准库 urllib + 手工去标签，
零安装、零版本冲突，可直接进 CI。

特性
----
1. **正文抽取**：脚本/样式/导航/页脚剥离后，取最大文本块作为正文，
   避免把菜单和广告当成内容。
2. **反爬退避**：UA 轮换 + 对 403/429 退避重试。
3. **结构化输出**：`{url, status, title, text, links}`，
   `links` 保留正文内的链接（便于从「提示词大全」页继续下钻）。
4. **字符集嗅探**：meta charset → HTTP header → UTF-8 逐级回退。

用法
----
    python3 tools/web_fetch.py URL [URL ...] [--json] [--max-chars 20000]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

UA_POOL = [
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
]

# 剥离型噪声
_DROP_TAGS = ("script", "style", "noscript", "svg", "iframe", "canvas",
              "form", "nav", "header", "footer", "aside")

# 正文里的高价值容器（命中则优先取其内容）
_CONTENT_HINTS = (
    "article", "post-content", "entry-content", "article-content",
    "markdown-body", "post_body", "rich_media_content", "news_txt",
    "content", "main", "body-content",
)


class FetchError(RuntimeError):
    pass


def _decode(raw: bytes, ctype: str) -> str:
    encs = []
    m = re.search(rb'charset=["\']?([\w\-]+)', ctype.encode() or b"", re.I)
    if m:
        encs.append(m.group(1).decode("ascii", "ignore"))
    m2 = re.search(rb'charset=["\']?([\w\-]+)', raw[:4096], re.I)
    if m2:
        encs.append(m2.group(1).decode("ascii", "ignore"))
    encs += ["utf-8", "gb18030", "big5", "latin-1"]
    seen = set()
    for e in encs:
        e = e.strip().lower()
        if not e or e in seen:
            continue
        seen.add(e)
        try:
            return raw.decode(e)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def _drop_noise(doc: str) -> str:
    for tag in _DROP_TAGS:
        doc = re.sub(rf"<{tag}\b.*?</{tag}>", " ", doc, flags=re.S | re.I)
        doc = re.sub(rf"<{tag}\b[^>]*/?>", " ", doc, flags=re.I)
    doc = re.sub(r"<!--.*?-->", " ", doc, flags=re.S)
    return doc


def _clean(text: str) -> str:
    text = html.unescape(text)
    text = re.sub(r"[ \t 　]+", " ", text)
    text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
    return text.strip()


def _extract_title(doc: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", doc, re.S | re.I)
    if m:
        return _clean(re.sub(r"<[^>]+>", "", m.group(1)))
    m = re.search(r'<h1[^>]*>(.*?)</h1>', doc, re.S | re.I)
    return _clean(re.sub(r"<[^>]+>", "", m.group(1))) if m else ""


def _extract_main_text(doc: str) -> str:
    """取正文：优先命中内容容器的块，否则取最大文本块。"""
    best = ""
    for hint in _CONTENT_HINTS:
        for m in re.finditer(
            rf'<(?:div|article|section)[^>]*(?:class|id)=["\'][^"\']*{hint}[^"\']*["\'][^>]*>',
            doc, re.I,
        ):
            # 粗略配对：从开标签到对应结束标签
            start = m.start()
            tag = re.match(r"<(\w+)", m.group(0)).group(1)
            end_m = re.search(rf"</{tag}\s*>", doc[m.end():], re.I)
            chunk = doc[start: m.end() + (end_m.end() if end_m else 12000)]
            txt = _clean(re.sub(r"<[^>]+>", "\n", chunk))
            if len(txt) > len(best):
                best = txt
    if len(best) < 400:
        # 退路：全页去标签后按空行切块，取最长块
        txt = _clean(re.sub(r"<[^>]+>", "\n", doc))
        blocks = [b.strip() for b in txt.split("\n\n") if len(b.strip()) > 120]
        if blocks:
            best = max(blocks, key=len)
        else:
            best = txt
    return best


def _extract_links(doc: str, base: str) -> list[dict]:
    out = []
    for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', doc, re.S | re.I):
        href, text = m.group(1), _clean(re.sub(r"<[^>]+>", " ", m.group(2)))
        if not href.startswith(("http://", "https://")):
            href = urllib.parse.urljoin(base, href)
        if text:
            out.append({"text": text[:160], "url": href})
    return out


def fetch(url: str, timeout: int = 30, retries: int = 2) -> dict:
    last = None
    for attempt in range(retries + 1):
        ua = UA_POOL[attempt % len(UA_POOL)]
        req = urllib.request.Request(url, headers={
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "identity",
            "Connection": "close",
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                status = resp.status
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (403, 429, 503):
                import time
                time.sleep(2.0 * (attempt + 1))
                continue
            raise FetchError(f"{url} -> {last}")
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            last = f"{type(e).__name__}: {e}"
            import time
            time.sleep(1.5 * (attempt + 1))
            continue

        doc = _decode(raw, ctype)
        clean_doc = _drop_noise(doc)
        return {
            "url": url,
            "status": status,
            "title": _extract_title(clean_doc),
            "text": _extract_main_text(clean_doc),
            "links": _extract_links(clean_doc, url),
            "bytes": len(raw),
        }
    raise FetchError(f"{url} -> {last}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="通用网页正文抓取")
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-chars", type=int, default=20000)
    ap.add_argument("--out", default=None, help="把结果写入该 JSON 文件")
    args = ap.parse_args() if argv is None else ap.parse_args(list(argv))

    results = []
    for u in args.urls:
        try:
            r = fetch(u)
        except FetchError as e:
            r = {"url": u, "error": str(e)}
            print(f"[warn] {e}", file=sys.stderr)
        r["text"] = r.get("text", "")[: args.max_chars]
        results.append(r)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(results, fh, ensure_ascii=False, indent=1)
        print(f"已写入 {args.out}（{len(results)} 个页面）", file=sys.stderr)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=1))
    else:
        for r in results:
            print("=" * 74)
            if "error" in r:
                print(f"❌ {r['url']}\n   {r['error']}")
                continue
            print(f"✅ {r['title']}\n   {r['url']}\n   {r['bytes']} B")
            print(r.get("text", "")[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
