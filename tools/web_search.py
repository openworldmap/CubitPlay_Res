#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""web_search.py —— 多通道网页搜索工具

背景
----
本机网络对 Google / DuckDuckGo / Reddit / 多数 AI 搜索聚合器不可达
（实测连接超时或被墙），但 **Bing 可达**（HTTP 200, ~220KB）。因此本工具
以 Bing HTML 端点为主通道，并预留可插拔的备用通道。

设计要点
--------
1. **通道可插拔**：`CHANNELS` 列表按顺序尝试，首个可用即用；新增通道只需
   追加一个 `(name, url_template)` 元组，无需改调用方。
2. **反爬退避**：Bing 对高频请求会返回精简页/验证码，检测到特征串即
   退避重试并换 User-Agent。
3. **结果结构化**：统一输出 `{title, url, snippet}`，不把 HTML 泄漏给调用方。
4. **零重型依赖**：只用标准库（urllib + re + html），可直接在任何
   最小 Python 环境运行。

用法
----
    python3 tools/web_search.py "查询词" [-n 10]
    python3 tools/web_search.py "a" "b" --json          # 多查询，结果写 stdout
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# ── 通道定义：按优先级排列，可直接追加 ────────────────────────────────
CHANNELS = [
    # 掘金 API：结构化 JSON，对中文技术长尾查询最准（本机实测可用）。
    ("juejin", "https://api.juejin.cn/search_api/v1/search?query={q}&id=0&limit={n}"),
    # 360 搜索：中文内容覆盖广，结果页可达。
    ("so360", "https://www.so.com/s?q={q}"),
    # 今日头条搜索：中文长尾内容覆盖好，结果以 SSR JSON 内嵌。
    ("toutiao", "https://so.toutiao.com/search?keyword={q}"),
    # B 站搜索 API：中文「提示词/教程/公开提示词」类内容密度最高。
    ("bilibili", "https://api.bilibili.com/x/web-interface/search/type?search_type=video&keyword={q}&page=1"),
    # Bing RSS：结构化 XML、无 JS、绕过反爬稳定。
    ("bing_rss", "https://www.bing.com/search?q={q}&format=rss&count={n}"),
    # Bing HTML：兜底。
    ("bing", "https://www.bing.com/search?q={q}&count={n}&first={first}"),
]

UA_POOL = [
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]

# Bing 返回精简页/验证页时的特征串
_BLOCK_MARKERS = (
    "unusual traffic",
    "captcha",
    "verify you are human",
    "please enable javascript",
    "no results found for",
)


class SearchError(RuntimeError):
    """所有通道均失败时抛出。"""


# 通道专属请求头 —— 某些 API 必须带 Referer，否则返回空结果
CHANNEL_HEADERS: dict[str, dict[str, str]] = {
    "bilibili": {"Referer": "https://www.bilibili.com/"},
    "juejin": {"Referer": "https://juejin.cn/"},
    "so360": {"Referer": "https://www.so.com/"},
    "toutiao": {"Referer": "https://so.toutiao.com/"},
}


def _fetch(url: str, ua: str, timeout: int = 25,
           extra_headers: dict[str, str] | None = None) -> str:
    headers = {
        "User-Agent": ua,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "identity",
        "Connection": "close",
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _strip_tags(fragment: str) -> str:
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    fragment = html.unescape(fragment)
    return re.sub(r"\s+", " ", fragment).strip()


def _parse_bing(page: str) -> list[dict]:
    """从 Bing HTML 中提取结果。

    Bing 的结果块形如：
        <li class="b_algo" ...>
          <h2><a href="URL" ...>TITLE</a></h2>
          <p>SNIPPET</p>
    解析器对属性顺序/引号风格都做了容错，避免页面微调就整体失效。
    """
    out: list[dict] = []
    # 以 b_algo 块切分
    blocks = re.split(r'<li[^>]*class="[^"]*b_algo[^"]*"', page)[1:]
    for blk in blocks:
        # 截断到下一个 <li 以免越界抓取
        cut = blk.find("<li")
        if cut > 0:
            blk = blk[:cut]
        m = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
        if not m:
            m = re.search(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', blk, re.S)
        if not m:
            continue
        url, title = m.group(1), _strip_tags(m.group(2))
        if not title:
            continue
        sn = ""
        sm = re.search(r'<p[^>]*>(.*?)</p>', blk, re.S)
        if sm:
            sn = _strip_tags(sm.group(1))
        out.append({"title": title, "url": url, "snippet": sn})
    return out


def _parse_juejin(page: str) -> list[dict]:
    """掘金搜索 API —— 返回 JSON，标题/摘要里带 <em> 高亮标签需剥离。"""
    try:
        data = json.loads(page)
    except json.JSONDecodeError:
        return []
    out: list[dict] = []
    for item in (data.get("data") or []):
        rm = item.get("result_model") or {}
        ai = rm.get("article_info") or {}
        title = _strip_tags(ai.get("title") or "")
        if not title:
            title = _strip_tags((rm.get("entry") or {}).get("title") or "")
        snippet = _strip_tags(ai.get("brief_content") or ai.get("brief") or "")
        art = rm.get("article_id") or ""
        url = ""
        if art:
            url = f"https://juejin.cn/post/{art}"
        else:
            url = _strip_tags(ai.get("view_url") or "")
        if title and url:
            out.append({"title": title, "url": url, "snippet": snippet})
    return out


def _parse_bing_rss(page: str) -> list[dict]:
    """Bing RSS —— <item><title><link><description>。"""
    out: list[dict] = []
    for it in re.findall(r"<item>(.*?)</item>", page, re.S):
        ti = re.search(r"<title>(.*?)</title>", it, re.S)
        li = re.search(r"<link>(.*?)</link>", it, re.S)
        de = re.search(r"<description>(.*?)</description>", it, re.S)
        if not (ti and li):
            continue
        out.append({
            "title": _strip_tags(ti.group(1)),
            "url": _strip_tags(li.group(1)),
            "snippet": _strip_tags(de.group(1)) if de else "",
        })
    return out


def _parse_toutiao(page: str) -> list[dict]:
    """今日头条搜索 —— SSR 内嵌 JSON，结构随 AB 实验变化。

    稳健做法：不假设整体结构，而是在整页里扫描 ``"title":"..."``，
    再从**同一个对象**里找 url 字段（``article_url`` / ``url`` /
    ``share_url`` / ``display_url``）。命中 ``<em>`` 高亮的需剥离。

    坑位：
    - ``window.searchResult`` 只是初始化代码（``||function(){}``），不是数据；
    - 数据散落在 ``T.qf/T.flow`` 的 ``{ data: {...} }`` 块里，块数随实验变；
    - 因此统一走「全局扫描 + 同对象取值」。
    """
    out: list[dict] = []
    seen: set[str] = set()

    for m in re.finditer(r'"title":"((?:[^"\\]|\\.){6,200})"', page):
        title = m.group(1)
        # 取标题所在对象的上下文（向前 400 / 向后 1200 字符）
        lo = max(0, m.start() - 400)
        ctx = page[lo: m.end() + 1200]
        # URL 优先级：文章页 > 详情 schema > 分享页；
        # 图片域名（toutiaoimg / p3-sign）不是结果页，必须排除。
        url = ""
        for pat in (r'"article_url":"([^"]+)"', r'"display_url":"([^"]+)"',
                    r'"share_url":"([^"]+)"'):
            um = re.search(pat, ctx)
            if um and "toutiaoimg" not in um.group(1):
                url = um.group(1)
                break
        if not url:
            um = re.search(r'"url":"(https?://[^"]+)"', ctx)
            if um and "toutiaoimg" not in um.group(1):
                url = um.group(1)
        if not url:
            continue
        title = _strip_tags(title.replace("\\u003cem\\u003e", "<em>")
                            .replace("\\u003c/em\\u003e", "</em>"))
        url = url.replace("\\u002F", "/").replace("\\/", "/")
        if not title or url in seen:
            continue
        seen.add(url)
        out.append({"title": title, "url": url, "snippet": ""})
    return out


def _parse_bilibili(page: str) -> list[dict]:
    """B 站搜索 API —— 返回 JSON，标题/简介含 <em> 高亮需剥离。

    注意：B 站搜索对「多个不相关关键词组合」常常返回 0 条（分词后无交集），
    因此本工具在 parse 后若 0 条会继续尝试下一个通道。
    """
    try:
        data = json.loads(page)
    except json.JSONDecodeError:
        return []
    res = (data.get("data") or {}).get("result") or []
    out: list[dict] = []
    for it in res:
        title = _strip_tags(it.get("title") or "")
        bvid = it.get("bvid")
        if not title or not bvid:
            continue
        out.append({
            "title": title,
            "url": f"https://www.bilibili.com/video/{bvid}",
            "snippet": _strip_tags(it.get("description") or ""),
            "author": it.get("author") or "",
            "play": it.get("play") or 0,
            "pubdate": it.get("pubdate") or 0,
        })
    return out


def _parse_so360(page: str) -> list[dict]:
    """360 搜索 —— 结果标题在 <h3 class="res-title">，链接是跳转 URL。"""
    out: list[dict] = []
    for m in re.finditer(r'<h3[^>]*class="[^"]*res-title[^"]*"[^>]*>(.*?)</h3>', page, re.S):
        a = re.search(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', m.group(1), re.S)
        if not a:
            continue
        title = _strip_tags(a.group(2))
        if title:
            out.append({"title": title, "url": html.unescape(a.group(1)),
                        "snippet": ""})
    return out


_PARSERS = {
    "bing": _parse_bing,
    "bing_rss": _parse_bing_rss,
    "juejin": _parse_juejin,
    "so360": _parse_so360,
    "toutiao": _parse_toutiao,
    "bilibili": _parse_bilibili,
}


def _is_blocked(page: str) -> bool:
    low = page[:6000].lower()
    return any(m in low for m in _BLOCK_MARKERS)


def search(query: str, count: int = 10, first: int = 1,
           channel: str | None = None, retries: int = 2) -> list[dict]:
    """在可用通道上执行一次搜索，返回结构化结果列表。"""
    q = urllib.parse.quote_plus(query)
    last_err = None

    for name, tpl in CHANNELS:
        if channel and name != channel:
            continue
        url = tpl.format(q=q, n=count, first=first)
        for attempt in range(retries + 1):
            ua = UA_POOL[attempt % len(UA_POOL)]
            try:
                page = _fetch(url, ua, extra_headers=CHANNEL_HEADERS.get(name))
            except (urllib.error.URLError, OSError, TimeoutError) as e:
                last_err = f"{name}: {type(e).__name__}: {e}"
                time.sleep(1.5 * (attempt + 1))
                continue
            if _is_blocked(page):
                last_err = f"{name}: 反爬拦截（第 {attempt + 1} 次）"
                time.sleep(2.0 * (attempt + 1))
                continue
            results = _PARSERS[name](page)
            if results:
                return results[:count]
            last_err = f"{name}: 解析到 0 条结果"
            time.sleep(1.5 * (attempt + 1))

    raise SearchError(f"所有搜索通道均失败：{last_err}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="多通道网页搜索（Bing 主通道）")
    ap.add_argument("queries", nargs="+", help="一个或多个查询词")
    ap.add_argument("-n", "--count", type=int, default=10, help="每查询返回条数")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--channel", default=None, help="指定通道名（默认按优先级）")
    # argv 既可能是 list[str]（脚本调用）也可能是 None（pytest/嵌入调用）
    if argv is None:
        args = ap.parse_args()
    elif isinstance(argv, (list, tuple)):
        args = ap.parse_args(list(argv))
    else:                      # 已经是 Namespace
        args = argv

    payload = {}
    for q in args.queries:
        try:
            payload[q] = search(q, count=args.count, channel=args.channel)
        except SearchError as e:
            payload[q] = {"error": str(e)}
            print(f"[warn] 查询失败 {q!r}: {e}", file=sys.stderr)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
    else:
        for q, res in payload.items():
            print("=" * 74)
            print(f"🔍 {q}")
            if isinstance(res, dict):
                print(f"   [error] {res.get('error')}")
                continue
            for i, r in enumerate(res, 1):
                print(f" {i:2d}. {r['title']}")
                print(f"     {r['url']}")
                if r.get("snippet"):
                    print(f"     {r['snippet'][:180]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
