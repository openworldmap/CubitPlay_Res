#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LangCore character pack 解析器。

LangCore Live2D Studio 的角色包是**另一种 Live2D 容器**，
与 Cubism 完全不同的结构：

===================  ======================  =====================
                     Cubism (Cubism 3)       LangCore character pack
===================  ======================  =====================
主文件               *.model3.json           pack.json (schema 1)
绑定数据             *.moc3 (二进制)          rig.json (schema 2)
资源                 纹理 PNG + 动作 + 表情   部件 PNG (parts/*.png)
引用方式             主文件 FileReferences     rig.json parts[].src
文件布局             平铺或少量子目录           固定 parts/ 子目录
===================  ======================  =====================

两者**不共用实现**：Cubism 的引用闭合、魔数校验、清单形态判定
对 LangCore 全不适用。本模块独立实现 LangCore 的结构校验。

为什么单独一个模块
----------------
1. **语义不同**：Cubism 的 moc3 是编译后的绑定二进制，LangCore 的
   rig.json 是明文 JSON —— 前者只能验魔数，后者可以逐字段校验。
2. **引用基准不同**：Cubism 的引用相对主文件所在目录；
   LangCore 的 ``parts[].src`` 是**相对引擎根**的路径
   （如 ``./characters/ai-deepseek/parts/x.png``），
   与包目录不一致，必须做多基准回退解析。
3. **许可主体不同**：LangCore 角色包的许可写在包内 ``LICENSE.md``
   或引擎侧 ``pack.json`` 的 ``license`` 字段，与 Cubism 生态的
   README 条款模型不同。

引用解析的多基准回退
--------------------
``rig.json`` 里的 ``src`` 写的是引擎仓库内的路径。收录一个角色包时，
包目录里只有 ``parts/xxx.png``，路径对不上。实测存在以下变体：

- ``./characters/<id>/parts/x.png``  —— 引擎仓库内的完整路径
- ``parts/x.png``                 —— 相对包目录
- ``x.png``                       —— 相对 parts/ 目录

因此解析时按上述顺序逐个尝试，找不到才算缺失。
"""

from __future__ import annotations

import json
from pathlib import Path

__all__ = [
    "LangCoreError",
    "parse_langcore_pack",
    "validate_langcore_pack",
    "detect_langcore_pack",
]


class LangCoreError(ValueError):
    """LangCore 角色包结构非法。"""


# rig.json 的 parts[].src 可能出现的基准，按优先级排列
_SRC_BASES = (
    "pkg",        # 相对包目录
    "parts",      # 相对包目录的 parts/ 子目录
    "pkgparent",  # 相对包目录的上一级（引擎的 characters/<id>/ 布局）
)


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        raise LangCoreError("JSON 解析失败 %s: %s" % (path.name, e)) from e


def _resolve_src(src: str, pkg_dir: Path, rig_path: Path) -> Path | None:
    """把 ``parts[].src`` 解析成实际存在的文件路径。

    找不到时返回 None（由调用方决定是「缺失」还是「孤儿」）。
    """
    if not src:
        return None
    # 统一成 POSIX 风格相对路径
    rel = src.replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    if rel.startswith("/"):
        rel = rel.lstrip("/")

    parts = Path(rel).parts
    cands = []

    # 1) 相对包目录
    cands.append(pkg_dir / rel)

    # 2) 若路径含 characters/<id>/ 前缀，去掉前缀后再试
    if len(parts) >= 2 and parts[0] == "characters":
        # characters/<id>/parts/x.png → parts/x.png
        if len(parts) >= 3:
            cands.append(pkg_dir / Path(*parts[2:]))
        # 也可能上层是 characters/ 本身
        cands.append(pkg_dir.parent / Path(*parts[1:]))

    # 3) 相对 parts/ 目录
    if len(parts) >= 1:
        cands.append(pkg_dir / "parts" / Path(*parts))
        cands.append(rig_path.parent / "parts" / Path(*parts))

    # 4) 只取文件名（最后的兜底）
    if parts:
        cands.append(pkg_dir / "parts" / parts[-1])
        cands.append(rig_path.parent / parts[-1])

    seen = set()
    for c in cands:
        key = str(c)
        if key in seen:
            continue
        seen.add(key)
        try:
            if c.is_file():
                return c.resolve()
        except OSError:
            continue
    return None


def detect_langcore_pack(pkg_dir: Path) -> bool:
    """判断一个目录是否是 LangCore 角色包。"""
    pkg_dir = Path(pkg_dir)
    if (pkg_dir / "rig.json").is_file():
        return True
    if (pkg_dir / "pack.json").is_file():
        return True
    return False


def parse_langcore_pack(pkg_dir: Path, main_name: str | None = None) -> dict:
    """解析一个 LangCore 角色包，返回结构化事实。

    :param pkg_dir: 角色包根目录
    :param main_name: rig.json 文件名；None 时用默认 ``rig.json``
    :raises LangCoreError: 结构非法
    """
    pkg_dir = Path(pkg_dir)
    if not pkg_dir.is_dir():
        raise LangCoreError("角色包目录不存在: %s" % pkg_dir)

    rig_name = main_name or "rig.json"
    rig_path = pkg_dir / rig_name
    if not rig_path.is_file():
        raise LangCoreError("缺少 rig.json: %s" % pkg_dir.name)

    rig = _read_json(rig_path)
    if not isinstance(rig, dict):
        raise LangCoreError("rig.json 顶层不是对象")

    schema = rig.get("schema")
    if schema != 2:
        raise LangCoreError("rig.json schema 应为 2，实际 %r" % (schema,))

    parts = rig.get("parts")
    if not isinstance(parts, list):
        raise LangCoreError("rig.json 缺少 parts 数组")
    if not parts:
        raise LangCoreError("rig.json parts 为空")

    # ── 逐部件解析 ──
    part_rows = []
    referenced = set()
    missing = []
    for p in parts:
        if not isinstance(p, dict):
            raise LangCoreError("parts[] 存在非对象元素")
        pid = p.get("id")
        src = p.get("src")
        if not pid:
            raise LangCoreError("parts[] 存在缺 id 的元素")
        row = {
            "id": pid,
            "name": p.get("name"),
            "nameZh": p.get("nameZh"),
            "group": p.get("group"),
            "zIndex": p.get("zIndex"),
            "src": src,
            "meshCols": p.get("meshCols"),
            "meshRows": p.get("meshRows"),
            "pivot": p.get("pivot"),
            "bounds": p.get("bounds"),
            "clipBy": p.get("clipBy"),
            "visible": p.get("visible", True),
            "opacity": p.get("opacity", 1),
            "resolved": None,
            "exists": False,
        }
        if src:
            resolved = _resolve_src(src, pkg_dir, rig_path)
            if resolved is not None:
                row["resolved"] = str(resolved)
                row["exists"] = True
                referenced.add(resolved)
            else:
                row["resolved"] = None
                missing.append({"id": pid, "src": src})
        part_rows.append(row)

    # ── 孤儿文件 ──
    # ⚠️ 角色包里的**元文件**（许可原文、头像、说明）本来就不被 rig.json
    #    引用，它们不是「孤儿模型部件」，不该报警告。
    META_NAMES = {"license.md", "license.txt", "avatar.png", "readme.md",
                  "notice.md", "credits.md", "pack.json"}
    pkg_abs = pkg_dir.resolve()
    rig_abs = rig_path.resolve()
    on_disk = set()
    for f in pkg_abs.rglob("*"):
        if not f.is_file():
            continue
        if f.resolve() == rig_abs:
            continue
        if f.name.lower() in META_NAMES:
            continue
        on_disk.add(f.resolve())
    orphans = sorted(str(f.relative_to(pkg_abs)) for f in (on_disk - referenced))

    # ── 打包元数据 ──
    # pack.json 属于**引擎侧**配置（描述角色的展示元数据），
    # 收录单个角色包时通常不在包目录里 —— 许可因此可能缺失。
    # 引擎侧的 pack.json 通过 manifest 的 technical.pack 字段带入。
    pack = {}
    pack_path = pkg_dir / "pack.json"
    if pack_path.is_file():
        try:
            pack = _read_json(pack_path)
        except LangCoreError:
            pack = {}

    # ── 部件分组统计 ──
    groups = {}
    for r in part_rows:
        g = r.get("group") or "(未分组)"
        groups[g] = groups.get(g, 0) + 1

    # ── zIndex 唯一性（渲染顺序依赖它）──
    zidx = [r.get("zIndex") for r in part_rows if r.get("zIndex") is not None]
    dup_z = sorted({z for z in zidx if zidx.count(z) > 1})

    return {
        "format": "langcore",
        "packageDir": str(pkg_dir),
        "mainFile": rig_name,
        "rigSchema": schema,
        "rigVersion": rig.get("version"),
        "modelName": rig.get("modelName"),
        "canvas": [rig.get("canvasWidth"), rig.get("canvasHeight")],
        "parts": part_rows,
        "partCount": len(part_rows),
        "groups": groups,
        "duplicateZIndex": dup_z,
        "referencedCount": len(referenced),
        "referencedFiles": sorted(
            str(f.relative_to(pkg_abs)) for f in referenced),
        "missingCount": len(missing),
        "missingFiles": missing,
        "orphanCount": len(orphans),
        "orphanFiles": orphans,
        "roles": {},
        "pack": pack,
        "license": pack.get("license"),
        "counts": {
            "parts": len(part_rows),
            "textures": len({r["resolved"] for r in part_rows if r["resolved"]}),
            "motions": 0,
            "expressions": 0,
        },
    }


def validate_langcore_pack(pkg_dir: Path, main_name: str | None = None) -> dict:
    """校验一个 LangCore 角色包。返回 ``{"ok":bool,"errors":[...],"warnings":[...]}``。"""
    errors: list[str] = []
    warnings: list[str] = []

    try:
        f = parse_langcore_pack(pkg_dir, main_name)
    except LangCoreError as e:
        return {"ok": False, "errors": [str(e)], "warnings": [], "facts": None}

    # 1) 引用闭合
    for m in f["missingFiles"]:
        errors.append("引用缺失: %s → %s" % (m["id"], m["src"]))

    # 2) 孤儿
    for o in f["orphanFiles"]:
        warnings.append("未被 rig.json 引用的文件: %s" % o)

    # 3) zIndex 冲突
    for z in f["duplicateZIndex"]:
        errors.append("zIndex 冲突: %s" % z)

    # 4) 画布
    cw, ch = f["canvas"]
    # ⚠️ 必须先判 None 再判大小 —— 0 是 falsy，
    #    `if not cw` 会把「尺寸为 0」误判成「缺失」而只报警告。
    if cw is None or ch is None:
        warnings.append("canvasWidth/canvasHeight 缺失")
    elif cw <= 0 or ch <= 0:
        errors.append("画布尺寸非法: %sx%s" % (cw, ch))

    # 5) 网格
    for r in f["parts"]:
        if r["meshCols"] is not None and r["meshRows"] is not None:
            if r["meshCols"] <= 0 or r["meshRows"] <= 0:
                errors.append("网格非法: %s (%sx%s)"
                              % (r["id"], r["meshCols"], r["meshRows"]))

    # 6) 许可声明
    lic = f.get("license")
    if not lic:
        warnings.append("包内未找到许可声明（pack.json 缺失或无 license 字段）")

    # 7) 部件 id 唯一
    ids = [r["id"] for r in f["parts"]]
    dup_ids = sorted({i for i in ids if ids.count(i) > 1})
    for i in dup_ids:
        errors.append("部件 id 重复: %s" % i)

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "facts": f,
    }


def main(argv=None) -> int:  # pragma: no cover - CLI
    import argparse
    import json as _json
    import sys

    ap = argparse.ArgumentParser(description="LangCore 角色包解析/校验")
    ap.add_argument("--dir", required=True, help="角色包目录")
    ap.add_argument("--main", default=None, help="rig.json 文件名")
    args = ap.parse_args(argv)

    v = validate_langcore_pack(Path(args.dir), args.main)
    f = v["facts"]
    if f:
        print("包       : %s" % f["packageDir"])
        print("格式     : LangCore character pack (rig schema %s v%s)"
              % (f["rigSchema"], f["rigVersion"]))
        print("画布     : %sx%s" % tuple(f["canvas"]))
        print("部件     : %d（引用 %d / 缺失 %d / 孤儿 %d）"
              % (f["partCount"], f["referencedCount"],
                 f["missingCount"], f["orphanCount"]))
        print("分组     : %s" % ", ".join(
            "%s×%d" % (k, v2) for k, v2 in sorted(f["groups"].items())))
        print("许可     : %s" % (f.get("license") or "(未声明)"))
    for e in v["errors"]:
        print("ERROR   : %s" % e)
    for w in v["warnings"]:
        print("WARN    : %s" % w)
    print("结论    : %s" % ("通过" if v["ok"] else "失败"))
    print(_json.dumps({"ok": v["ok"]}, ensure_ascii=False))
    return 0 if v["ok"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
