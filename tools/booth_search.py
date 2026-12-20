#!/usr/bin/env python3
"""
booth.pm 搜索结果抓取器 —— 用于寻找「AI 编程助手拟人形象」的 VRM 模型。

设计要点（可扩展性）：
  * 每个查询词 -> 一个 Query；查询词与角色标签解耦，便于批量扩充。
  * 解析 booth SSR HTML：item-card__wrap 区块 -> (item_id, title, price, shop, image)
  * 命中判定用「角色别名表 + 格式关键词表」两轴打分，避免漏检。
  * 输出 JSON，供后续做候选去重/排序。

用法:
  python3 booth_search.py --queries claude_vrm,codex_vrm,grok_vrm --out /tmp/booth.json
  python3 booth_search.py --keywords "claude,anthropic,codex,openai,grok,xai" --out /tmp/booth.json
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import sys
import time
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

# ---- 角色别名表：键 = 规范化角色 id，值 = 匹配用的别名（大小写不敏感） ----
ROLE_ALIASES: dict[str, list[str]] = {
    "claude":   ["claude", "anthropic", "クロード", "クロaude"],
    "codex":    ["codex", "openai", "chatgpt", "codex cli", "オープンai"],
    "grok":     ["grok", "xai", "x.ai", "グロク", "グロック"],
}

# ---- 格式关键词：命中即强候选 ----
FORMAT_KEYS = ["vrm", "vroid", "3d model", "3dモデル", "vrchat", "vrmchat", "moc"]

# ---- booth 搜索 URL 模板 ----
SEARCH_URL = "https://booth.pm/en/search/{q}"
ITEM_URL = "https://booth.pm/en/items/{id}"


def http_get(url: str, timeout: int = 40) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9,ja;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


ITEM_BLOCK = re.compile(r'<div class="item-card__wrap" id="item_(\d+)"(.*?)(?=<div class="item-card__wrap"|$)', re.S)
TITLE_RE = re.compile(r'item-card__title[^>]*>(.*?)</(?:span|h\d|div|p)>', re.S)
PRICE_RE = re.compile(r'item-card__price[^>]*>\s*([\d,\.]+)')
SHOP_RE = re.compile(r'item-card__shop-name[^>]*>(.*?)</(?:span|div|p)>', re.S)
IMG_RE = re.compile(r'data-original="(https://booth\.pximg\.net[^"]+)"')
TAG_RE = re.compile(r'<li class="tag[^"]*">\s*<a[^>]*>(.*?)</a>', re.S)


def _clean(s: str | None) -> str:
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_items(html: str) -> list[dict]:
    items: list[dict] = []
    for m in ITEM_BLOCK.finditer(html):
        item_id, body = m.group(1), m.group(2)
        title = _clean(TITLE_RE.search(body).group(1)) if TITLE_RE.search(body) else ""
        if not title:
            # 回退：从 item 链接后的文本节点取
            alt = re.search(r'href="https://booth\.pm/en/items/%s"[^>]*>\s*([^<]{3,120})' % item_id, body)
            title = _clean(alt.group(1)) if alt else ""
        price = PRICE_RE.search(body)
        shop = SHOP_RE.search(body)
        img = IMG_RE.search(body)
        items.append({
            "id": item_id,
            "title": title,
            "price_jpy": price.group(1) if price else "",
            "shop": _clean(shop.group(1)) if shop else "",
            "image": img.group(1) if img else "",
            "url": ITEM_URL.format(id=item_id),
            "tags": [_clean(t) for t in TAG_RE.findall(body)],
        })
    return items


def score(item: dict, roles: dict[str, list[str]]) -> dict:
    """双轴打分：角色命中 + 格式命中。返回 {roles:[], fmt:bool, score:int}"""
    hay = " ".join([item.get("title", ""), item.get("shop", ""),
                     " ".join(item.get("tags", []))]).lower()
    hit_roles = []
    for role, aliases in roles.items():
        for a in aliases:
            if a.lower() in hay:
                hit_roles.append(role)
                break
    fmt_hit = any(k in hay for k in FORMAT_KEYS)
    # 标题命中角色权重高于标签
    title_l = item.get("title", "").lower()
    score_v = len(hit_roles) * 3 + (2 if fmt_hit else 0)
    if any(a.lower() in title_l for r in hit_roles for a in ROLE_ALIASES.get(r, [])):
        score_v += 3
    return {"roles": hit_roles, "fmt": fmt_hit, "score": score_v}


def fetch_query(q: str, roles: dict[str, list[str]]) -> list[dict]:
    url = SEARCH_URL.format(q=urllib.parse.quote(q))
    try:
        html = http_get(url)
    except Exception as e:
        print(f"  !! query {q!r} failed: {e}", file=sys.stderr)
        return []
    out = []
    for it in parse_items(html):
        it["query"] = q
        it.update(score(it, roles))
        out.append(it)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", help="逗号分隔的 booth 搜索词")
    ap.add_argument("--keywords", help="逗号分隔的角色关键词,组合成 <kw> vrm 搜索")
    ap.add_argument("--roles", help="逗号分隔要启用的角色 id,默认全部")
    ap.add_argument("--out", default="/tmp/booth.json")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--min-score", type=int, default=5)
    args = ap.parse_args()

    roles = ROLE_ALIASES
    if args.roles:
        keep = {r.strip() for r in args.roles.split(",") if r.strip()}
        roles = {k: v for k, v in ROLE_ALIASES.items() if k in keep}

    queries: list[str] = []
    if args.queries:
        queries += [q.strip() for q in args.queries.split(",") if q.strip()]
    if args.keywords:
        for kw in (k.strip() for k in args.keywords.split(",")):
            if not kw:
                continue
            queries.append(f"{kw} vrm")
            queries.append(kw)

    # 去重保序
    seen_q, qs = set(), []
    for q in queries:
        if q.lower() not in seen_q:
            seen_q.add(q.lower())
            qs.append(q)

    print(f"[booth] {len(qs)} queries, roles={list(roles)}", file=sys.stderr)
    all_items: dict[str, dict] = {}
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(fetch_query, q, roles): q for q in qs}
        for fut in cf.as_completed(futs):
            q = futs[fut]
            res = fut.result()
            new = 0
            for it in res:
                if it["id"] not in all_items:
                    it["queries"] = [q]
                    all_items[it["id"]] = it
                    new += 1
                else:
                    all_items[it["id"]]["queries"].append(q)
                    all_items[it["id"]]["score"] = max(all_items[it["id"]]["score"], it["score"])
            print(f"  [{q}] -> {len(res)} items ({new} new)", file=sys.stderr)

    cands = [it for it in all_items.values() if it["score"] >= args.min_score]
    cands.sort(key=lambda x: -x["score"])
    payload = {"queries": qs, "roles": roles, "total_scraped": len(all_items),
               "candidates": cands}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"\n[booth] scraped={len(all_items)} candidates={len(cands)} -> {args.out}", file=sys.stderr)
    for c in cands[:40]:
        print(f"  score={c['score']:<3} roles={','.join(c['roles']) or '-':<14} "
              f"id={c['id']:<9} {c['title'][:70]}  ¥{c['price_jpy']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
