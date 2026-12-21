#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Live2D 模型包入库器 —— 把一个 Cubism 模型包写入 assets/<slug>/。

与 ``ingest_asset.py``（VRM/GLB）的关系
--------------------------------------
**共用契约，不共用实现。** 两者产出同一套 manifest 结构、走同一个
``validate.py`` 与 ``build_catalog.py``，因此 Live2D 资产天然享有
catalog、严格校验、变异测试、归档等全部周边能力。

但实现必须独立，原因是三处**结构性的**差异：

1. **单文件 vs 模型包**：VRM 是一个文件；Live2D 是一整个目录
   （``.model3.json`` + ``.moc3`` + 纹理目录 + 表情 + 动作 + 物理），
   且主文件用**相对路径**引用同包内的其它文件 —— 落地时必须保留
   目录结构，否则引用全部断裂。
2. **许可判定依据不同**：VRM 读文件内嵌的 ``meta`` 许可标志；
   Live2D 的许可写在**上游 README / NOTICE / LICENSE.md** 里，
   模型文件本身不带许可元数据。
3. **完整性判据不同**：VRM 校验扩展与骨骼；Live2D 校验
   **「主文件引用的每个文件都真实存在」**。

用法:
    python3 tools/ingest_live2d.py --candidates live2d_candidates.json \\
        --repo . --reindex
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langcore_parser import (
    LangCoreError,
    parse_langcore_pack,
    validate_langcore_pack,
)
from live2d_parser import (  # noqa: E402
    Live2DError, parse_live2d_package, validate_live2d_package,
)

PARSER_VERSION = "1.0.0"

# Live2D 文件 → (role, format)
ROLE_BY_SUFFIX = {
    ".model3.json": ("model", "model3json"),
    ".model.json": ("model", "model3json"),
    ".moc3": ("primary", "moc3"),
    ".moc": ("primary", "moc"),
    ".png": ("texture", "png"),
    ".jpg": ("texture", "jpg"),
    ".jpeg": ("texture", "jpg"),
    ".webp": ("texture", "webp"),
    ".motion3.json": ("animation", "motion3json"),
    ".physics3.json": ("supplementary", "physics3json"),
    ".exp3.json": ("supplementary", "exp3json"),
    ".cdi3.json": ("supplementary", "cdi3json"),
    ".userdata3.json": ("supplementary", "cdi3json"),
    ".vtube.json": ("supplementary", "vtubejson"),
    ".vbridger": ("supplementary", "other"),
}

LFS_THRESHOLD = 8 * 1024 * 1024


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _md5(p: Path) -> str:
    h = hashlib.md5()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def classify(rel: str):
    name = rel.lower()
    # 长后缀优先（.model3.json 必须先于 .json 判定）
    for suf in sorted(ROLE_BY_SUFFIX, key=len, reverse=True):
        if name.endswith(suf):
            return ROLE_BY_SUFFIX[suf]
    return ("supplementary", "other")


def detect_format(pkg_dir: Path, cand: dict) -> str:
    """探测角色包的容器格式。

    优先用候选里显式声明的 ``format``，否则按目录内容自动判定：

    - 有 ``rig.json``（或候选声明 format=langcore）→ langcore
    - 有 ``*.model3.json`` / ``*.model.json``        → cubism
    """
    explicit = (cand.get("format") or "").strip().lower()
    if explicit in ("langcore", "cubism"):
        return explicit
    pkg_dir = Path(pkg_dir)
    if (pkg_dir / "rig.json").is_file():
        return "langcore"
    if list(pkg_dir.glob("*.model3.json")) or list(pkg_dir.glob("*.model.json")):
        return "cubism"
    return "cubism"


def parse_package(pkg_dir: Path, cand: dict):
    """按格式派发到对应解析器，返回 (facts, fmt)。

    两种格式的解析器**完全独立** —— Cubism 的魔数校验、清单形态判定
    对 LangCore 不适用，反之亦然。
    """
    fmt = detect_format(pkg_dir, cand)
    if fmt == "langcore":
        facts = parse_langcore_pack(pkg_dir, cand.get("mainFile"))
        return facts, fmt
    facts = parse_live2d_package(pkg_dir, cand.get("mainFile"))
    return facts, fmt


def validate_package(pkg_dir: Path, cand: dict, fmt: str):
    """按格式派发到对应校验器。"""
    if fmt == "langcore":
        return validate_langcore_pack(pkg_dir, cand.get("mainFile"))
    return validate_live2d_package(pkg_dir, cand.get("mainFile"))


def collect_package_files(pkg_dir: Path, main_name: str | None):
    """列出模型包内所有应当入库的文件（相对 pkg_dir 的路径）。

    排除：隐藏文件、``.DS_Store``、``.gitkeep`` 等。
    """
    out = []
    for p in sorted(pkg_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(pkg_dir)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if p.name in ("DS_Store", "Thumbs.db"):
            continue
        out.append(rel)
    return out


def _display_name(cand: dict) -> dict:
    """displayName 必须是 {语言标签: 显示名} 的对象。

    候选里为了好写可能直接给一个字符串 —— 这里补成 ``{"zh-CN": ...}``。
    """
    dn = cand.get("displayName")
    if isinstance(dn, dict):
        return dn or {"zh-CN": cand.get("name", "未命名")}
    if isinstance(dn, str) and dn.strip():
        return {"zh-CN": dn.strip()}
    return {"zh-CN": cand.get("name", "未命名")}


def _live2d_block(facts: dict, fmt: str, redistributed: bool) -> dict:
    """构造 live2d 结构块。

    Cubism 与 LangCore 的结构事实**字段不同**，不能塞在同一套字段里 ——
    LangCore 没有 moc、没有动作/表情、Cubism 没有 parts/groups。
    但它们共享 format / mainFile / referencedFiles / integrity 等公共字段，
    以便下游工具用同一套查询逻辑区分处理。
    """
    common = {
        "format": fmt,
        "mainFile": facts.get("mainFile"),
        "referencedFiles": facts.get("referencedFiles", []),
        "missingReferences": facts.get("missingFiles", []),
        "orphanFiles": facts.get("orphanFiles", []),
        "integrity": "verified-local" if redistributed else "upstream-declared",
        "parserVersion": PARSER_VERSION,
    }

    if fmt == "langcore":
        canvas = facts.get("canvas") or [None, None]
        common.update({
            "rigFile": facts.get("mainFile"),
            "rigSchema": facts.get("rigSchema"),
            "rigVersion": facts.get("rigVersion"),
            "canvas": canvas,
            "partCount": facts.get("partCount"),
            "partGroups": facts.get("groups"),
            "duplicateZIndex": facts.get("duplicateZIndex", []),
            # LangCore 用「部件」而非「纹理」计数
            "textures": [],
            "motionFiles": [],
            "expressionFiles": [],
        })
        return common

    # Cubism
    common.update({
        "cubismGeneration": facts.get("cubismGeneration"),
        "cubismVersion": (str(facts["version"])
                          if facts.get("version") is not None else None),
        "mocFile": (facts.get("roles", {}).get("moc3")
                    or facts.get("roles", {}).get("moc2") or [None])[0],
        "textures": facts.get("roles", {}).get("texture", []),
        "motionFiles": sorted({m["file"] for m in facts.get("motions", [])}),
        "expressionFiles": sorted({e["file"]
                                   for e in facts.get("expressions", [])}),
        "physicsFiles": facts.get("roles", {}).get("physics", []),
        "userDataFiles": facts.get("roles", {}).get("userdata", []),
    })
    return common


def build_manifest(cand: dict, facts: dict, pkg_dir: Path,
                   adir: Path, redistributed: bool, retrieved: str,
                   blocked_reason: str | None, fmt: str = "cubism"):
    """构造 manifest。结构与 VRM 资产一致，附加 live2d 结构块。"""
    files = []
    total = 0
    for rel in collect_package_files(pkg_dir, facts.get("mainFile")):
        src = pkg_dir / rel
        size = src.stat().st_size
        total += size
        # ⚠️ 不要用 fmt 做局部变量名 —— 它会遮蔽函数参数 fmt（容器格式）。
        role, file_fmt = classify(rel.name)
        if rel.name == facts.get("mainFile"):
            role = "model"
        entry = {
            "id": str(rel).replace("/", "__"),
            "role": role,
            "format": file_fmt,
            "path": "files/%s" % rel.as_posix(),
            "size": size,
            "checksum": {"algo": "md5", "value": _md5(src)},
            "lfs": size >= LFS_THRESHOLD,
            "distributed": redistributed,
        }
        if not redistributed:
            entry["notVendoredReason"] = blocked_reason or "上游条款限制再分发"
        files.append(entry)

    # 主文件的技术信息
    main_rel = facts.get("mainFile")
    main_entry = next((f for f in files
                       if f["path"].endswith("/" + main_rel)), None)
    counts = facts.get("counts", {})
    _cv = facts.get("version")
    if _cv is not None:
        _cv = str(_cv)

    technical = {
        # Cubism 专属字段：LangCore 没有 moc / 代次概念，
        # 写 null 会触发 schema 的 integer 类型校验失败。
        **({} if fmt == "langcore" else {
            "cubismGeneration": facts.get("cubismGeneration"),
            "cubismVersion": _cv,
        }),
        "mocCount": len(facts.get("roles", {}).get("moc3", []))
                     + len(facts.get("roles", {}).get("moc2", [])),
        "motions": counts.get("motions", 0),
        "motionSlots": counts.get("motionSlots", 0),
        "expressions": counts.get("expressions", 0),
        "physicsSettings": counts.get("physics", 0),
        "userData": counts.get("userdata", 0),
        "parameters": counts.get("parameters", 0),
        "textures": counts.get("textures", 0),
        "referencedFiles": facts.get("referencedCount", 0),
        "missingReferences": facts.get("missingCount", 0),
        "orphanFiles": facts.get("orphanCount", 0),
        "assetKind": "model",
        "qualityLevel": "production",
        "qualityNotes": facts.get("qualityNotes", []),
    }
    if main_entry is not None:
        main_entry["technical"] = technical

    lic = cand.get("license") or {}
    att = list(cand.get("credits") or [])
    # 候选没显式给 credits 时，从 attribution 字段推导
    if not att and isinstance(cand.get("attribution"), dict):
        a = cand["attribution"]
        if a.get("creator"):
            att.append({"role": "原作者 / 制作者", "name": a["creator"]})
        if a.get("sourceUrl"):
            att.append({"role": "来源", "name": a["sourceUrl"],
                        "url": a["sourceUrl"]})
    attribution_text = cand.get("attributionText") or ""
    if not attribution_text and att:
        attribution_text = " / ".join(
            "%s: %s" % (c.get("role", ""), c.get("name", ""))
            for c in att)

    cubism_version = facts.get("version")
    if cubism_version is not None:
        cubism_version = str(cubism_version)

    manifest = {
        "schemaVersion": "1.0",
        "slug": cand["slug"],
        "name": cand.get("name", cand["slug"]),
        "displayName": _display_name(cand),
        "summary": cand.get("summary", ""),
        "category": cand.get(
            "category",
            "character-2d-langcore" if fmt == "langcore"
            else "character-2d-live2d"),
        "tags": cand.get("tags", []),
        "version": cand.get("version", "1.0.0"),
        "updated": cand.get("updated", retrieved),
        "license": {
            "spdxId": lic.get("spdxId", "NOASSERTION"),
            "commercialUse": bool(lic.get("commercialUse", False)),
            "attributionRequired": bool(lic.get("attributionRequired", True)),
            "shareAlike": bool(lic.get("shareAlike", False)),
            "url": lic.get("url", ""),
            "licenseFile": "LICENSE",
        },
        "attribution": {
            "required": bool(lic.get("attributionRequired", True)),
            "noticeFile": "NOTICE.md",
            "credits": att,
            "attributionText": attribution_text,
        },
        "files": files,
        "previews": [],
        "source": {
            "type": "upstream" if redistributed else "metadata-only",
            "repository": cand.get("repository", ""),
            "path": cand.get("sourcePath", ""),
            "retrieved": retrieved,
            "upstreamLicense": lic.get("spdxId", ""),
            "commit": cand.get("commit", ""),
            "downloadUrl": cand.get("downloadUrl", ""),
        },
        "integrity": {
            "verified": bool(redistributed),
            # ⚠️ metadata-only 时**必须省略** verifiedAt ——
            #    schema 要求它是 ISO 日期（`^\d{4}-\d{2}-\d{2}$`），
            #    空串会校验失败。
            **({"verifiedAt": retrieved} if redistributed else {}),
            "method": cand.get("verifyMethod", ""),
            "notes": cand.get("verifyNotes", ""),
            "notVendored": not redistributed,
            "verificationLevel": "local-byte-verified" if redistributed
                                 else "upstream-declared",
        },
        "assetLevel": "full" if redistributed else "metadata-only",
        "live2d": _live2d_block(facts, fmt, redistributed),
    }
    if cand.get("officialNote"):
        manifest["summary"] = manifest["summary"] + "\n\n" + cand["officialNote"]
    return manifest, total


def write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def ingest_one(cand: dict, opts) -> dict:
    slug = cand["slug"]
    assets_dir = Path(opts.assets_dir)
    adir = assets_dir / slug
    pkg_dir = Path(cand["packageDir"])

    if not pkg_dir.is_dir():
        return {"slug": slug, "ok": False,
                "error": "模型包目录不存在: %s" % pkg_dir}

    try:
        facts, fmt = parse_package(pkg_dir, cand)
    except (Live2DError, LangCoreError) as e:
        return {"slug": slug, "ok": False, "error": str(e)}

    # 完整性：被引用的文件必须齐全
    vres = validate_package(pkg_dir, cand, fmt)
    if not vres["ok"]:
        return {"slug": slug, "ok": False,
                "error": "模型包完整性校验失败: %s" % "; ".join(vres["errors"])}

    # 许可：显式声明不可再分发 → metadata-only
    redistributed = cand.get("redistributable", True) is not False
    reason = cand.get("redistributionBlockReason")
    if not redistributed and not opts.allow_nonredistributable:
        reason = reason or "上游条款限制再分发"

    retrieved = opts.retrieved or date.today().isoformat()

    if opts.dry_run:
        return {"slug": slug, "ok": True, "dry_run": True,
                "redistributable": redistributed,
                "referenced": facts["referencedCount"],
                "orphans": facts["orphanCount"],
                "counts": facts["counts"]}

    if adir.exists():
        shutil.rmtree(adir)
    (adir / "files").mkdir(parents=True, exist_ok=True)
    (adir / "preview").mkdir(parents=True, exist_ok=True)

    manifest, total = build_manifest(cand, facts, pkg_dir, adir,
                                     redistributed, retrieved, reason, fmt)

    # 落地文件（仅可再分发时）
    if redistributed:
        for rel in collect_package_files(pkg_dir, facts.get("mainFile")):
            src = pkg_dir / rel
            dst = adir / "files" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    else:
        # metadata-only：files/ 必须为空（validate_asset_consistency 会强制）
        for p in (adir / "files").rglob("*"):
            if p.is_file():
                p.unlink()

    # 预览图
    # ⚠️ 必须在写 manifest **之前**处理完 —— manifest["previews"] 是
    #    manifest 内容的一部分，写完再补就写不进去了。
    # ⚠️ manifest 里的 previews[] 必须符合 schema：{path, role, caption{}}。
    #    ``sourcePath`` 只是入库期的本地来源，**不得**写进 manifest。
    for pv in cand.get("previews", []):
        src = Path(pv.get("sourcePath", ""))
        if not src.is_file():
            continue
        name = pv["path"].split("/")[-1]
        shutil.copy2(src, adir / "preview" / name)
        cap = pv.get("caption")
        manifest["previews"].append(
            {"path": "preview/%s" % name,
             "role": pv.get("role", "icon"),
             "caption": ({"zh": cap} if isinstance(cap, str)
                         else (cap or {}))}
        )

    write_text(adir / "manifest.json",
               json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    # ⚠️ 只有候选**显式提供**文本时才写。
    #    否则会把已有的 LICENSE / NOTICE.md / README.md 覆盖成空文件
    #    （重新入库时把之前写好的说明抹掉了）。
    for _fn, _key in (("LICENSE", "licenseText"),
                       ("NOTICE.md", "noticeText"),
                       ("README.md", "readmeText")):
        _txt = cand.get(_key)
        if _txt:
            write_text(adir / _fn, _txt)

    # 额外随附文件（上游许可原文、来源存档等）
    # ⚠️ 这些文件**不在** files[] 里登记 —— 它们是文档，不是模型资源。
    #    登记它们会让「登记数 == 落地数」的一致性检查把文档算成模型文件。
    for extra in cand.get("extraFiles", []) or []:
        src = Path(extra.get("sourcePath", ""))
        if not src.is_file():
            continue
        dst = adir / (extra.get("name") or src.name)
        shutil.copy2(src, dst)

    return {"slug": slug, "ok": True, "assetLevel": manifest["assetLevel"],
            "files": len(manifest["files"]), "totalBytes": total,
            "referenced": facts["referencedCount"],
            "orphans": facts["orphanCount"],
            "counts": facts["counts"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Live2D 模型包入库器")
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--repo", help="目标仓库根（默认本仓）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-nonredistributable", action="store_true",
                    help="忽略 redistributable=false（仅用于测试）")
    ap.add_argument("--retrieved", help="抓取日期 YYYY-MM-DD")
    ap.add_argument("--reindex", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve() if args.repo else \
        Path(__file__).resolve().parent.parent
    opts = argparse.Namespace(
        assets_dir=repo / "assets",
        dry_run=args.dry_run,
        allow_nonredistributable=args.allow_nonredistributable,
        retrieved=args.retrieved,
    )

    with open(args.candidates, encoding="utf-8") as fh:
        cands = json.load(fh)
    if isinstance(cands, dict):
        cands = cands.get("candidates", [])

    ok = 0
    for c in cands:
        r = ingest_one(c, opts)
        ok += 1 if r.get("ok") else 0
        if r.get("ok"):
            print("OK   %-46s %s files=%s bytes=%s"
                  % (r["slug"], r.get("assetLevel"), r.get("files"),
                     r.get("totalBytes")))
        else:
            print("FAIL %-46s %s" % (r["slug"], r.get("error")))

    if args.reindex and not args.dry_run:
        r = subprocess.run(
            [sys.executable, str(repo / "tools" / "build_catalog.py")],
            capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr.strip())

    print("合计：通过 %d / 失败 %d（共 %d）" % (ok, len(cands) - ok, len(cands)))
    return 0 if ok == len(cands) else 1


if __name__ == "__main__":
    raise SystemExit(main())
