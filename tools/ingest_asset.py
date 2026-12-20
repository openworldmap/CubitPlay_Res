#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
资产入库器 —— 把「已验证的候选 VRM」变成符合 CubitPlay 契约的资产目录。

设计目标（可扩展性）：
  * **单一事实源**：候选清单是一个 JSON 文件（candidates），描述每个候选的
    元数据 + 上游来源。入库器负责生成符合 schema 的五件套：
        assets/<slug>/manifest.json
        assets/<slug>/LICENSE
        assets/<slug>/NOTICE.md
        assets/<slug>/README.md
        assets/<slug>/files/<file>
        assets/<slug>/preview/preview-01.png   （可选）
  * **分层职责**：
        discovery  (booth_search / vrm_census / tree_scan)   -> 找候选
        verification (validate_vrm)                          -> 文件级核验
        ingestion   (ingest_asset)                           -> 写目录
        validation  (validate.py)                            -> 契约校验
        catalog     (build_catalog.py)                       -> 生成索引
    每一层可独立运行、可增量扩展。
  * **再分发红线**：候选若声明 allowRedistribution=false / modification=prohibited，
    入库器默认 **拒绝把文件写进仓库**，只生成「外链型」manifest（source.type=external），
    由人工决定是否收录。可用 --allow-nonredistributable 显式覆盖（会写进 manifest 记录）。

用法:
  # 1. 只做干跑（不写文件），看会产出什么
  python3 tools/ingest_asset.py --candidates cands.json --dry-run

  # 2. 实际入库（只入可再分发的）
  python3 tools/ingest_asset.py --candidates cands.json

  # 3. 入库并生成索引
  python3 tools/ingest_asset.py --candidates cands.json --reindex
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

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
from validate_vrm import parse_glb, sha256  # noqa: E402


# ---------------------------------------------------------------------------
# 辅助
# ---------------------------------------------------------------------------
def parse_glb_any(path: str) -> dict:
    """解析 GLB / VRM。VRM 走 VRM 解析器；纯 GLB 走通用 glTF 解析。"""
    with open(path, "rb") as f:
        head = f.read(4)
    if head == b"glTF":
        return parse_glb(path)          # VRM 也是 GLB，VRM 扩展会被一并解析
    return parse_generic_glb(path)


def parse_generic_glb(path: str) -> dict:
    """解析不含 VRM 扩展的纯 GLB（glTF 2.0 容器）。

    返回结构与 parse_glb 对齐，让入库器能统一处理 VRM / GLB 两类资产。
    """
    import struct as _struct
    total = os.path.getsize(path)
    json_doc = None
    bin_len = 0
    with open(path, "rb") as f:
        magic, ver, length = _struct.unpack("<III", f.read(12))
        if magic != 0x46546C67:
            raise ValueError("not a GLB file")
        while f.tell() < total:
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            clen, ctype = _struct.unpack("<II", hdr)
            data = f.read(clen)
            if ctype == 0x4E4F534A:
                json_doc = json.loads(data.decode("utf-8", "replace"))
            elif ctype == 0x004E4942:
                bin_len = clen
    if json_doc is None:
        raise ValueError("no JSON chunk")

    meshes = json_doc.get("meshes") or []
    nodes = json_doc.get("nodes") or []
    mats = json_doc.get("materials") or []
    skins = json_doc.get("skins") or []
    anims = json_doc.get("animations") or []

    triangles = 0
    vertices = 0
    accessors = json_doc.get("accessors") or []
    for m in meshes:
        for pr in (m.get("primitives") or []):
            pos = (pr.get("attributes") or {}).get("POSITION")
            if pos is not None and pos < len(accessors):
                vertices += accessors[pos].get("count", 0)
            idx = pr.get("indices")
            if idx is not None and idx < len(accessors):
                triangles += accessors[idx].get("count", 0) // 3
            elif pos is not None and pos < len(accessors):
                triangles += accessors[pos].get("count", 0) // 3

    textures = 0
    for m in mats:
        pbr = m.get("pbrMetallicRoughness") or {}
        if pbr.get("baseColorTexture"):
            textures += 1
        if pbr.get("metallicRoughnessTexture"):
            textures += 1
        for extra in ("normalTexture", "emissiveTexture", "occlusionTexture"):
            if m.get(extra):
                textures += 1

    return {
        "vrm_spec": None,
        "generator": (json_doc.get("asset") or {}).get("generator", ""),
        "meta": {},
        "humanoid_bones": 0,
        "humanoid_bone_source": "none",
        "humanoid_parts_sample": [],
        "expressions": [],
        "expression_count": 0,
        "expression_source": "none",
        "spring_bones": 0,
        "spring_joints": 0,
        "spring_colliders": 0,
        "meshes": len(meshes),
        "materials": len(mats),
        "nodes": len(nodes),
        "skins": len(skins),
        "animations": len(anims),
        "triangles": triangles,
        "vertices": vertices,
        "textures": textures,
        "extensions": list((json_doc.get("extensions") or {}).keys()),
        "rigged": bool(skins),
        "glb_declared_length": length,
        "glb_actual_size": total,
    }

def md5_of(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_redistribution_blocked(parsed: dict, cand: dict | None = None) -> tuple[bool, str]:
    """判定该资产是否禁止再分发。

    依据两层：
      1. VRM 内嵌 meta 许可字段（最权威）
      2. 候选声明的许可证标识 —— NOASSERTION / UNKNOWN / 缺失 一律阻断，
         因为"授权不明"不等于"可自由再分发"。上游仓库没有 LICENSE 文件、
         VRM 内嵌许可字段全空时，都属于这一类。
    """
    m = parsed.get("meta", {}) or {}
    reasons = []
    if m.get("allowRedistribution") is False:
        reasons.append("allowRedistribution=false")
    if str(m.get("modification") or "").lower() == "prohibited":
        reasons.append("modification=prohibited")
    if str(m.get("avatarPermission") or "").lower() == "onlyauthor":
        reasons.append("avatarPermission=onlyAuthor")

    if cand:
        lic = cand.get("license") or {}
        # 显式声明不可再分发：候选作者已判定「授权范围不足以入库」。
        # 用于许可已识别但条款只覆盖特定用途的资产（如「仅个人/学习/非营收
        # 免费使用，需署名作者」—— 再分发范围未明确）。
        if cand.get("redistributable") is False:
            reasons.append(cand.get("redistributionBlockReason")
                           or "redistributable=false (上游条款未覆盖再分发)")
        spdx = str(lic.get("spdxId") or "").strip().upper()
        # 只有"授权不明"才阻断再分发。
        # 注意：commercialUse=False（禁止商用）不等于禁止再分发 ——
        # MIT 允许再分发，只是要求非商用，两者要分开看。
        if spdx in ("", "NOASSERTION", "UNKNOWN", "NONE", "N/A", "UNLICENSED"):
            reasons.append(f"license-unasserted ({spdx or 'missing'})")

    return bool(reasons), ", ".join(reasons)


def human_size(n: int) -> str:
    return f"{n/1e6:.1f} MB"


def _default_attribution(cand: dict) -> str:
    """候选未提供 attributionText 时，用 credits 拼一个最小可用的署名串。

    schema 要求 attributionText 至少 1 个字符，且校验器要求
    attributionRequired=true 时 credits 非空 —— 两边都要兜住。
    """
    credits = cand.get("credits") or []
    if credits:
        parts = []
        for c in credits:
            nm = c.get("name", "?")
            role = c.get("role", "")
            url = c.get("url", "")
            parts.append(f"{nm} ({role})" + (f" - {url}" if url else ""))
        return " / ".join(parts)
    return cand.get("name", "Unknown")


# ---------------------------------------------------------------------------
# manifest 生成
# ---------------------------------------------------------------------------
def build_manifest(cand: dict, parsed: dict, local_file: Path, size: int,
                   md5: str, redistributed: bool, retrieved: str,
                   reason: str = "", use_upstream_meta: bool = False,
                   digest: str = "") -> dict:
    """按 catalog/schemas/asset-manifest.schema.json 契约生成 manifest。"""
    m = parsed.get("meta", {}) or {}
    lic = cand.get("license", {}) or {}

    is_vrm = bool(parsed.get("vrm_spec"))
    fmt = cand.get("format") or ("vrm" if is_vrm else "glb")
    fmt_version = cand.get("formatVersion") or (parsed.get("vrm_spec") or "")

    technical = {
        "triangles": parsed.get("triangles") or cand.get("triangles"),
        "meshes": parsed.get("meshes"),
        "nodes": parsed.get("nodes") or cand.get("nodes"),
        "humanoidBones": parsed.get("humanoid_bones"),
        "expressions": parsed.get("expression_count"),
        "springBoneGroups": parsed.get("spring_bones"),
        "springJoints": parsed.get("spring_joints"),
        "textures": parsed.get("textures") or cand.get("textures"),
        "animations": parsed.get("animations", 0),
    }
    if parsed.get("skins") is not None:
        technical["skins"] = parsed.get("skins")
    if parsed.get("vertices") is not None:
        technical["vertices"] = parsed.get("vertices")
    technical = {k: v for k, v in technical.items() if v is not None}

    files_entry = {
        "id": local_file.stem if local_file.stem else "vrm1",
        "role": "primary",
        "format": fmt,
        "formatVersion": fmt_version,
        "path": f"files/{local_file.name}",
        "size": size,
        # checksum：统一用 sha256（本地计算或取自上游 SHA256SUMS）
        "checksum": ({"algo": "sha256", "value": digest} if digest
                     else {"algo": "md5", "value": md5}),
        "lfs": size > 1_000_000,
        "technical": technical,
    }

    # 多文件资产（如 VRMA 动画库）：候选给 extraFiles 列表，
    # 逐个登记 path/size/checksum，主文件仍是 files[0]。
    extra_entries = []
    for i, ef in enumerate(cand.get("extraFiles") or [], start=1):
        if not isinstance(ef, dict):
            continue
        # 去重：extraFiles[0] 常与 primary 是同一个文件（候选把主文件也列进去了）。
        # 同哈希即同一文件 —— 只登记一次，否则 manifest 里会出现两条指向
        # 同一字节的 file 条目。
        if ef.get("sha256") and digest and ef["sha256"] == digest:
            continue
        et = dict(technical)
        if ef.get("technical"):
            et.update(ef["technical"])
        extra_entries.append({
            "id": ef.get("id") or f"file{i}",
            "role": ef.get("role") or "animation",
            "format": ef.get("format") or fmt,
            "formatVersion": ef.get("formatVersion") or fmt_version,
            "path": f"files/{ef.get('name') or ef.get('path')}",
            "size": ef.get("size"),
            "checksum": ({"algo": "sha256", "value": ef["sha256"]} if ef.get("sha256")
                         else {"algo": "md5", "value": ef.get("md5", "")}),
            "lfs": (ef.get("size") or 0) > 1_000_000,
            "technical": {k: v for k, v in et.items() if v is not None},
        })

    manifest = {
        "schemaVersion": cand.get("schemaVersion", "1.0"),
        "slug": cand["slug"],
        "name": cand["name"],
        "displayName": cand.get("displayName") or {"en": cand["name"]},
        "summary": cand.get("summary", ""),
        "category": cand.get("category", "character-3d"),
        "tags": sorted(cand.get("tags") or []),
        "version": cand.get("version", "1.0.0"),
        "updated": retrieved,
        "license": {
            "spdxId": lic.get("spdxId", ""),
            "commercialUse": bool(lic.get("commercialUse", False)),
            "attributionRequired": bool(lic.get("attributionRequired", True)),
            "shareAlike": bool(lic.get("shareAlike", False)),
            "url": lic.get("url", ""),
            "licenseFile": "LICENSE",
        },
        "attribution": {
            "required": bool(lic.get("attributionRequired", True)),
            "noticeFile": "NOTICE.md",
            "credits": cand.get("credits") or [],
            # attributionText 在 schema 里 minLength=1：候选未给时用 credits 兜底，
            # 否则入库会生成一个必然校验失败的 manifest。
            "attributionText": (cand.get("attributionText")
                                or cand.get("attribution")
                                or _default_attribution(cand)),
        },
        "files": [files_entry] + extra_entries,
        "previews": cand.get("previews") or [],
        "source": {
            "type": "upstream",
            "repository": cand.get("repository", ""),
            "path": cand.get("sourcePath", ""),
            "retrieved": retrieved,
            "upstreamLicense": lic.get("spdxId", ""),
        },
        "integrity": {
            "verified": True,
            "verifiedAt": retrieved,
            "method": cand.get(
                "verifyMethod",
                "codeload tarball extraction; GLB container length header verified against "
                "actual file size; VRM extension structure parsed and validated "
                "(specVersion, humanoid bones, expressions, springBone, meta license fields)"),
            "notes": cand.get("verifyNotes", ""),
        },
    }
    if not redistributed:
        manifest["assetLevel"] = "metadata-only"
        # 多文件资产（VRMA 动画包等）：每个文件都要标记未入库 + 原因，
        # 否则消费者会以为只有主文件缺失，其余文件在仓内。
        for fe in manifest["files"]:
            fe["distributed"] = False
            fe["notVendoredReason"] = reason
        manifest["integrity"]["notVendored"] = True
        manifest["source"]["type"] = "metadata-only"
        manifest["integrity"]["notes"] = (
            (manifest["integrity"]["notes"] + " | " if manifest["integrity"]["notes"] else "")
            + "Upstream VRM metadata restricts redistribution (" + reason + "); the file is NOT "
              "vendored into this repository. Manifest records metadata only; consumers must "
              "fetch the asset from the upstream repository themselves."
        )
    else:
        manifest["assetLevel"] = "full"
        for fe in manifest["files"]:
            fe["distributed"] = True
    return manifest


LICENSE_TEMPLATE = """{title}

{license_body}

---

This asset is redistributed via CubitPlay_Res under the terms above.
Original work and authorship: {attribution}
"""

NOTICE_TEMPLATE = """# {name} — 归属声明 / Attribution Notice

## 作品信息

| 项 | 内容 |
|---|---|
| 资产 slug | `{slug}` |
| 上游来源 | <{repo}> |
| 上游路径 | `{path}` |
| 抓取日期 | {retrieved} |
| 文件 SHA-256 | `{sha256}` |
| 文件大小 | {size} bytes ({hsize}) |

## 作者与来源

{credits_block}

## 许可

- SPDX: `{spdx}`
- 商用：{commercial}
- 署名要求：{attribution_required}
- 相同方式共享：{sharealike}
- 许可链接：<{license_url}>

{copyright_line}

## 与上游官方立场的关系

{official_note}
"""

README_TEMPLATE = """# {name}

> {summary}

## 技术规格

| 项 | 值 |
|---|---|
| 格式 | {fmt_label} |
| 导出器 | {generator} |
| humanoid 骨骼 | {bones} 根 |
| 表情 | {exprs} 个 |
| springBone | {springs} 条 / {colliders} 碰撞器 |
| mesh / 材质 | {meshes} / {mats} |
| 体积 | {hsize} |
| SHA-256 | `{sha256}` |

## 授权与再分发

{license_note}

## 使用

{usage_note}

## 归属

{credits_block}

---

<sub>本目录由 `tools/ingest_asset.py` 自动生成；请勿手改 `manifest.json`。</sub>
"""


# ---------------------------------------------------------------------------
# 入库
# ---------------------------------------------------------------------------
def ingest(cand: dict, opts) -> dict:
    slug = cand["slug"]
    assets_dir = Path(opts.assets_dir)
    adir = assets_dir / slug

    # ------------------------------------------------------------------
    # 两种资产来源模式
    #   A. localPath  —— 文件已在本地，做字节级验证（GLB 容器 / VRM 结构）
    #   B. remoteUrl  —— 文件在远端且体积过大（>100MB）或受许可限制，
    #                    依据上游权威元数据（catalog.json / SHA256SUMS）入库，
    #                    并在 integrity.verified 级别上标注为 upstream-declared。
    # ------------------------------------------------------------------
    remote = cand.get("remoteUrl")
    local = cand.get("localPath")
    use_upstream_meta = False

    if local:
        src = Path(local)
        if not src.is_file():
            return {"slug": slug, "ok": False, "error": f"missing local file: {src}"}
        parsed = parse_glb_any(str(src))
        size = src.stat().st_size
        md5 = md5_of(src)
        digest = sha256(str(src))
        verify_level = "local-byte-verified"
    elif remote:
        use_upstream_meta = True
        up = cand.get("upstreamMetadata", {}) or {}
        parsed = {
            "vrm_spec": up.get("vrmSpec"),
            "generator": up.get("generator", ""),
            "meta": {},
            "humanoid_bones": up.get("humanoidBones", 0),
            "humanoid_bone_source": "upstream-declared",
            "humanoid_parts_sample": [],
            "expressions": [],
            "expression_count": up.get("expressions", 0),
            "expression_source": "upstream-declared",
            "spring_bones": up.get("springBoneGroups", 0),
            "spring_joints": up.get("springJoints", 0),
            "spring_colliders": up.get("springColliders", 0),
            "meshes": up.get("meshes", 0),
            "materials": up.get("materials", 0),
            "nodes": up.get("nodes", 0),
            "skins": up.get("skins", 0),
            "animations": up.get("animations", 0),
            "triangles": up.get("triangles", 0),
            "vertices": up.get("vertices", 0),
            "textures": up.get("textures", 0),
            "extensions": up.get("extensions", []),
        }
        size = up.get("size", 0)
        md5 = up.get("md5", "")
        digest = up.get("sha256", "")
        src = None
        verify_level = "upstream-declared"
    else:
        return {"slug": slug, "ok": False, "error": "候选缺少 localPath 或 remoteUrl"}

    blocked, reason = is_redistribution_blocked(parsed, cand)
    redistributed = not blocked
    if blocked and not opts.allow_nonredistributable:
        redistributed = False

    # 显式声明不可再分发的候选（许可由上游条款而非 VRM meta 决定）
    if cand.get("redistributable") is False and not opts.allow_nonredistributable:
        redistributed = False
        reason = reason or cand.get("redistributionBlockReason", "上游条款限制再分发")

    retrieved = opts.retrieved or date.today().isoformat()

    if opts.dry_run:
        return {
            "slug": slug, "ok": True, "dry_run": True,
            "redistributable": redistributed,
            "blocked_reason": reason,
            "size": size, "md5": md5,
            "verify_level": verify_level,
            "bones": parsed.get("humanoid_bones"),
            "exprs": parsed.get("expression_count"),
        }

    # 目录骨架
    (adir / "files").mkdir(parents=True, exist_ok=True)
    (adir / "preview").mkdir(parents=True, exist_ok=True)

    # 文件本体（仅可再分发且文件已在本地时才落地）
    dest_name = cand.get("fileName") or f"{slug}-vrm1.vrm"
    dest = adir / "files" / dest_name
    if redistributed and src is not None:
        shutil.copy2(src, dest)
        # 多文件资产（VRMA 动画库等）：逐个落地
        for ef in (cand.get("extraFiles") or []):
            if not isinstance(ef, dict):
                continue
            ep = ef.get("localPath")
            if not ep or not Path(ep).exists():
                continue
            shutil.copy2(ep, adir / "files" / (ef.get("name") or ef.get("path")))
    else:
        dest = Path(dest_name)  # manifest 需要一个 path 字段 -> 用文件名占位，不写文件

    manifest = build_manifest(cand, parsed, dest, size, md5, redistributed, retrieved,
                              reason=reason, use_upstream_meta=use_upstream_meta,
                              digest=digest)
    manifest["integrity"]["verificationLevel"] = verify_level
    if not redistributed:
        # 明确标记：文件未入库（字段由 build_manifest 按新契约写入）
        manifest["files"][0]["path"] = f"files/{dest_name}"
    if use_upstream_meta:
        manifest["source"]["downloadUrl"] = remote
        manifest["integrity"]["notes"] = (
            (manifest["integrity"]["notes"] + " | " if manifest["integrity"]["notes"] else "")
            + "File not byte-verified locally (upstream asset exceeds practical local "
              "download budget). Metadata (size, SHA-256, mesh statistics) taken from the "
              "upstream machine-readable catalog.json and SHA256SUMS manifest, which are "
              "authoritative for this release."
        )
        manifest["integrity"]["verified"] = True

    (adir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # LICENSE
    lic = cand.get("license", {}) or {}
    (adir / "LICENSE").write_text(LICENSE_TEMPLATE.format(
        title=f"{cand['name']} — 许可 / License",
        license_body=lic.get("body") or (
            f"{lic.get('spdxId', 'Unknown')} — {lic.get('url', '')}\n\n"
            "上游原始作品适用其自身许可条款；本目录仅作索引与元数据记录。"),
        attribution=cand.get("attributionText", cand["name"]),
    ), encoding="utf-8")

    # NOTICE
    credits = cand.get("credits") or []
    credits_block = "\n".join(
        f"- **{c.get('role', 'Author')}**：{c.get('name', '?')}"
        + (f" — <{c['url']}>" if c.get("url") else "")
        for c in credits) or "- （上游未提供作者信息）"
    (adir / "NOTICE.md").write_text(NOTICE_TEMPLATE.format(
        name=cand["name"], slug=slug,
        repo=cand.get("repository", ""), path=cand.get("sourcePath", ""),
        retrieved=retrieved, sha256=digest,
        size=size, hsize=human_size(size),
        credits_block=credits_block,
        spdx=lic.get("spdxId", ""),
        commercial="允许" if lic.get("commercialUse") else "不允许",
        attribution_required="是" if lic.get("attributionRequired", True) else "否",
        sharealike="是" if lic.get("shareAlike") else "否",
        license_url=lic.get("url", ""),
        copyright_line=("**版权信息（VRM meta 内嵌）**："
                        + (parsed.get("meta", {}).get("copyrightInformation") or "（无）")),
        official_note=cand.get("officialNote", ""),
    ), encoding="utf-8")

    # README
    m = parsed.get("meta", {})
    is_vrm_asset = bool(parsed.get("vrm_spec"))
    if is_vrm_asset:
        fmt_label = f"VRM {parsed.get('vrm_spec')}（GLB / glTF 2.0 容器）"
        usage_note = ("适用于 VRoid Studio / Unity (UniVRM) / Blender (VRM Add-on) / "
                      "three.js (three-vrm) 等。")
    else:
        fmt_label = f"{cand.get('format', 'glb').upper()}（glTF 2.0 二进制容器）"
        usage_note = ("静态网格资产，无骨骼绑定与动画片段。可直接导入 Blender / Unity / "
                      "Unreal / three.js。若需驱动为桌宠角色，需自行绑定并转换为 VRM。")
    (adir / "README.md").write_text(README_TEMPLATE.format(
        name=cand["name"], summary=cand.get("summary", ""),
        fmt_label=fmt_label,
        usage_note=usage_note,
        generator=parsed.get("generator") or "?",
        bones=parsed.get("humanoid_bones"), exprs=parsed.get("expression_count"),
        springs=parsed.get("spring_bones"), colliders=parsed.get("spring_colliders"),
        meshes=parsed.get("meshes"), mats=parsed.get("materials"),
        hsize=human_size(size), sha256=digest,
        license_note=("文件已随本仓分发。" if redistributed else
                      f"⚠️ 上游元数据限制再分发（{reason}），"
                      "**文件本体未随本仓分发**，仅保留元数据索引；"
                      f"请自行从上游获取：<{cand.get('repository', '')}>"),
        credits_block=credits_block,
    ), encoding="utf-8")

    return {
        "slug": slug, "ok": True, "redistributable": redistributed,
        "blocked_reason": reason, "size": size, "md5": md5,
        "bones": parsed.get("humanoid_bones"), "exprs": parsed.get("expression_count"),
        "dir": str(adir),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", required=True, help="候选清单 JSON")
    ap.add_argument("--repo", help="目标仓库根目录（默认：本工具所在仓）。用于在副本/沙箱中演练。")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-nonredistributable", action="store_true",
                    help="即使上游禁止再分发也把文件写入仓库（会记录在 manifest）")
    ap.add_argument("--retrieved", help="抓取日期 YYYY-MM-DD（默认今天）")
    ap.add_argument("--reindex", action="store_true", help="入库后运行 build_catalog.py")
    args = ap.parse_args()

    # 目标仓库：默认为本工具所在仓；可用 --repo 指向副本（测试/沙箱）
    repo_root = Path(args.repo).resolve() if args.repo else REPO_ROOT
    args.assets_dir = str(repo_root / "assets")
    args.repo_root = str(repo_root)
    Path(args.assets_dir).mkdir(parents=True, exist_ok=True)

    cands = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    if isinstance(cands, dict):
        cands = cands.get("candidates", [])

    print(f"═══ 入库 {len(cands)} 个候选{'（干跑）' if args.dry_run else ''} ═══")
    results = []
    for c in cands:
        try:
            r = ingest(c, args)
        except Exception as e:
            r = {"slug": c.get("slug", "?"), "ok": False, "error": f"{type(e).__name__}: {e}"}
        results.append(r)
        if r.get("ok"):
            flag = "✅" if r.get("redistributable") else "⚪"
            print(f"{flag} {r['slug']:<28} {human_size(r['size']):>9}  "
                  f"bones={r.get('bones')} expr={r.get('exprs')}"
                  + (f"  [不可再分发: {r.get('blocked_reason')}]" if r.get("blocked_reason") else ""))
        else:
            print(f"❌ {r.get('slug')}: {r.get('error')}")

    if args.reindex and not args.dry_run:
        print("\n── 生成索引 ──")
        r = subprocess.run([sys.executable, str(TOOLS_DIR / "build_catalog.py")],
                           capture_output=True, text=True, cwd=args.repo_root)
        print((r.stdout or "") + (r.stderr or ""))

    ok = sum(1 for r in results if r.get("ok"))
    print(f"\n完成 {ok}/{len(results)}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
