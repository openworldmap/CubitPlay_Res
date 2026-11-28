#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CubitPlay_Res 目录索引构建器

扫描 assets/ 下所有资产，生成消费端索引 catalog/index.json。

用法：
    python3 tools/build_catalog.py           # 写入 catalog/index.json
    python3 tools/build_catalog.py --check   # CI 用：索引过期则退出码 1

设计：
  * catalog/index.json 是**生成物**，不手改
  * 输出稳定排序 —— 同样输入必得同样输出，避免 CI 抖动
  * 只依赖标准库
"""

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
CATALOG_DIR = REPO_ROOT / "catalog"
INDEX_PATH = CATALOG_DIR / "index.json"

CATALOG_SCHEMA_VERSION = "1.0"


def build():
    assets = []
    if ASSETS_DIR.is_dir():
        for ad in sorted(ASSETS_DIR.iterdir()):
            if not ad.is_dir() or ad.name.startswith("."):
                continue
            mpath = ad / "manifest.json"
            if not mpath.is_file():
                continue
            try:
                with open(mpath, encoding="utf-8") as fh:
                    m = json.load(fh)
            except (json.JSONDecodeError, OSError) as e:
                print("[warn] 跳过 %s: %s" % (ad.name, e), file=sys.stderr)
                continue

            lic = m.get("license", {}) or {}
            att = m.get("attribution", {}) or {}
            src = m.get("source", {}) or {}

            entry = {
                "slug": m.get("slug", ad.name),
                "name": m.get("name", ad.name),
                "displayName": m.get("displayName", {}),
                "summary": m.get("summary", ""),
                "category": m.get("category", "other"),
                "tags": sorted(m.get("tags", []) or []),
                "version": m.get("version", "0.0.0"),
                "updated": m.get("updated", ""),
                "license": {
                    "spdxId": lic.get("spdxId", ""),
                    "commercialUse": lic.get("commercialUse", False),
                    "attributionRequired": lic.get("attributionRequired", True),
                    "shareAlike": lic.get("shareAlike", False),
                    "url": lic.get("url", ""),
                },
                "attributionText": att.get("attributionText", ""),
                "credits": att.get("credits", []) or [],
                "files": [
                    {
                        "id": f.get("id"),
                        "role": f.get("role"),
                        "format": f.get("format"),
                        "formatVersion": f.get("formatVersion", ""),
                        "path": f.get("path"),
                        "size": f.get("size"),
                        "checksum": f.get("checksum", {}),
                        "technical": f.get("technical", {}),
                    }
                    for f in (m.get("files", []) or [])
                ],
                "previews": [
                    {"path": p.get("path"), "role": p.get("role"), "caption": p.get("caption", {})}
                    for p in (m.get("previews", []) or [])
                ],
                "source": {
                    "type": src.get("type", "original"),
                    "repository": src.get("repository", ""),
                    "path": src.get("path", ""),
                    "retrieved": src.get("retrieved", ""),
                },
            }
            assets.append(entry)

    assets.sort(key=lambda a: a["slug"])

    return {
        "schemaVersion": CATALOG_SCHEMA_VERSION,
        "generator": "tools/build_catalog.py",
        "assetCount": len(assets),
        "commercialUseAllowed": sorted(
            a["slug"] for a in assets if a["license"].get("commercialUse") is True
        ),
        "assets": assets,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="CubitPlay_Res 目录索引构建器")
    ap.add_argument("--check", action="store_true",
                    help="仅检查 catalog/index.json 是否与 assets/ 同步（不写入）")
    args = ap.parse_args(argv)

    catalog = build()
    payload = json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=False) + "\n"

    if args.check:
        if not INDEX_PATH.is_file():
            print("ERROR: %s 不存在，请运行 python3 tools/build_catalog.py"
                  % INDEX_PATH.relative_to(REPO_ROOT), file=sys.stderr)
            return 1
        current = INDEX_PATH.read_text(encoding="utf-8")
        if current != payload:
            print("ERROR: catalog/index.json 与 assets/ 不同步。", file=sys.stderr)
            print("       请运行 python3 tools/build_catalog.py 重新生成。", file=sys.stderr)
            return 1
        print("catalog/index.json 与 assets/ 同步 ✅  (assets=%d)" % catalog["assetCount"])
        return 0

    CATALOG_DIR.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(payload, encoding="utf-8")
    print("已生成 %s (assets=%d, 商用允许=%d)"
          % (INDEX_PATH.relative_to(REPO_ROOT), catalog["assetCount"],
             len(catalog["commercialUseAllowed"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
