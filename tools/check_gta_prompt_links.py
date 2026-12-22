#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GTA 类公开提示词候选台账 —— 来源链接抽样自检。

用途
----
台账里每条都带来源 URL。链接失效会让整份台账的可信度下降，
但 1648 条逐条探测成本太高（且 GitHub 网页端很慢），所以本工具：

* **按 host / repo 分层抽样**（每组 N 条），而不是均匀随机 —— 均匀随机会
  漏掉只出现在少数 host 上的坏链接；
* **优先用 raw.githubusercontent.com** 判文件存在性（快、无 HTML 解析），
  网页端只作为回退；
* 输出 JSON 报告，供台账的 `linkReachability` 字段回填。

用法
----
    python3 tools/check_gta_prompt_links.py                 # 抽样自检（默认每组 4 条）
    python3 tools/check_gta_prompt_links.py --sample 10      # 每组 10 条
    python3 tools/check_gta_prompt_links.py --full           # 全量探测（很慢）
    python3 tools/check_gta_prompt_links.py --write-back     # 把结果回填进候选池
"""
from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LEDGER_JSON = REPO_ROOT / "gta_prompt_candidates.json"
POOL_PATH = REPO_ROOT / "catalog" / "gta_prompt_pool.json.gz"
REPORT_PATH = REPO_ROOT / "catalog" / "gta_prompt_link_check.json"

GITHUB_BLOB = re.compile(r"https://github\.com/([^/]+/[^/]+)/blob/([^/]+)/(.+)$")


def load_pool(path=POOL_PATH):
    import gzip
    p = Path(path)
    if p.suffix == ".gz":
        data = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
    else:
        data = json.loads(p.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else data.get("candidates", [])


def http_code(url: str, timeout: int = 25) -> str:
    r = subprocess.run(
        ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
         "--max-time", str(timeout), "-L", "-A", "Mozilla/5.0", url],
        capture_output=True, text=True)
    return (r.stdout or "").strip() or "000"


def _raw_url(url: str) -> str | None:
    """把 github blob URL 转成 raw URL（更快、更准）。"""
    m = GITHUB_BLOB.match(url)
    if not m:
        return None
    return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/{m.group(3)}"


def check(url: str, timeout: int = 25) -> tuple[str, str]:
    """返回 (最终探测 URL, HTTP 状态码)。"""
    raw = _raw_url(url)
    if raw:
        code = http_code(raw, timeout)
        if code != "200":
            # raw 404 但网页端可能仍可达（分支/大小写差异），回退探测
            code = http_code(url, timeout)
            return url, code
        return raw, code
    return url, http_code(url, timeout)


def main(argv=None):
    ap = argparse.ArgumentParser(description="候选台账来源链接抽样自检")
    ap.add_argument("--sample", type=int, default=4, help="每个 host/repo 抽样条数")
    ap.add_argument("--full", action="store_true", help="全量探测（很慢）")
    ap.add_argument("--timeout", type=int, default=25, help="单条超时秒数")
    ap.add_argument("--seed", type=int, default=7, help="随机种子（保证可复现）")
    ap.add_argument("--report", default=str(REPORT_PATH), help="报告输出路径")
    ap.add_argument("--write-back", action="store_true",
                    help="把探测结果回填进候选池的 linkReachability 字段")
    args = ap.parse_args(argv)

    pool = load_pool()
    groups = defaultdict(list)
    for r in pool:
        groups[r.get("url", "")].append(r)

    # 分层：github 按 repo 分组，其余按 host 分组
    buckets = defaultdict(list)
    for url, rows in groups.items():
        m = GITHUB_BLOB.match(url)
        key = ("github", m.group(1)) if m else ("host", re.sub(r"^https?://([^/]+).*", r"\1", url))
        buckets[key].extend(rows)

    random.seed(args.seed)
    report = {"schemaVersion": "1.0", "checkedAt": time.strftime("%Y-%m-%d"),
              "mode": "full" if args.full else "sampled",
              "samplePerGroup": args.sample, "results": []}

    total = 0
    ok = 0
    for key, rows in sorted(buckets.items()):
        picked = rows if args.full else random.sample(rows, min(args.sample, len(rows)))
        for r in picked:
            url = r.get("url", "")
            probe, code = check(url, args.timeout)
            total += 1
            if code == "200":
                ok += 1
            report["results"].append({
                "id": r.get("id"), "group": "/".join(key),
                "url": url, "probeUrl": probe, "code": code,
                "reachable": code == "200",
            })
            flag = "OK " if code == "200" else "XX "
            print(f" {flag} {code} {key[1]}  {url[:76]}", flush=True)

    report["summary"] = {"total": total, "ok": ok,
                         "failed": total - ok,
                         "groups": len(buckets)}
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
    print(f"\n✔ {ok}/{total} 可达（{len(buckets)} 组）→ {args.report}")

    if args.write_back:
        by_id = {r["id"]: r for r in report["results"]}
        changed = 0
        for r in pool:
            hit = by_id.get(r.get("id"))
            if hit:
                r["linkReachability"] = {
                    "reachable": hit["reachable"],
                    "httpStatus": hit["code"],
                    "checkedAt": report["checkedAt"],
                    "probeUrl": hit["probeUrl"],
                }
                changed += 1
        import gzip
        raw = json.dumps(pool, ensure_ascii=False, indent=1).encode("utf-8")
        POOL_PATH.write_bytes(gzip.compress(raw, 9))
        print(f"✔ 已回填 {changed} 条 linkReachability")

    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
