#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Live2D (Cubism) 模型包结构解析与完整性校验。

为什么单独一个解析器，而不是复用 ``validate_vrm.py``
----------------------------------------------------
Live2D Cubism 与 glTF/VRM 是**完全不同的格式族**：

- Cubism 3（``.model3.json``）是一个**纯 JSON 描述文件**，本体是 ``.moc3``（二进制），
  纹理是独立 PNG，物理/动作/表情是外部 JSON + ``.motion3.json`` 资源。
- Cubism 2（``.model.json``）用 ``.moc`` 二进制 + ``.cdi3.json`` 物理描述。

两者与 glTF 的 chunk 结构毫无关系。把 Live2D 硬塞进 VRM 校验器会引入
一串 ``if format == 'live2d'`` 的分支，并且让 3D 资产逻辑承担不属于它的负担。
本模块**只负责解析 Live2D**，由独立校验器与独立入库器调用。

解析目标（都是**可判定的结构事实**，不是猜测）：

1. 模型主文件存在且是合法 JSON
2. ``.model3.json`` 的 ``FileReferences`` 中，**每一个被引用的文件都必须真实存在**
   —— 这是 Live2D 包完整性的核心判据（引用的 ``.moc3``/纹理/物理/动作/表情）
3. 反向不检查：目录里存在但未被引用的文件（例如旧版遗留）不算错误，
   但会被记为 ``orphanFiles`` 供人工判断
4. 统计参数数量、纹理数量、动作数量、表情数量、物理设置数量
5. 解析 Cubism 版本号（``Version`` / ``FileReferences.Version`` 字段）

设计约束：零第三方依赖，纯标准库。
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

# Cubism 主文件命名
CUBISM3_MAIN_SUFFIX = ".model3.json"
CUBISM2_MAIN_SUFFIX = ".model.json"

# moc 二进制魔数（用于区分 .moc3 / .moc）
MOC3_MAGIC = b"MOC3"
MOC_MAGIC = b"MOC\0"

# 纹理/资源后缀 → 语义角色
TEXTURE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
MOTION_SUFFIXES = {".motion3.json"}
PHYSICS_SUFFIXES = {".physics3.json"}
EXPRESSION_SUFFIXES = {".exp3.json"}
USERDATA_SUFFIXES = {".cdi3.json", ".userdata3.json"}
MOTION_SOUND_SUFFIXES = {".moc3", ".wav", ".mp3", ".ogg"}


class Live2DError(ValueError):
    """Live2D 包结构非法。消息面向终端用户，不要抛裸异常。"""


def _read_json(path: Path):
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise Live2DError("无法读取 %s: %s" % (path.name, e))
    # 部分工具会用 UTF-8 BOM
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    try:
        return json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError as e:
        raise Live2DError("%s 不是合法 UTF-8: %s" % (path.name, e))
    except json.JSONDecodeError as e:
        raise Live2DError("%s 不是合法 JSON: %s" % (path.name, e))


def detect_cubism_generation(main_path: Path) -> int:
    """根据主文件名后缀判定 Cubism 代次：3 或 2。"""
    name = main_path.name.lower()
    if name.endswith(CUBISM3_MAIN_SUFFIX):
        return 3
    if name.endswith(CUBISM2_MAIN_SUFFIX):
        return 2
    raise Live2DError(
        "主文件 %s 既不是 .model3.json 也不是 .model.json" % main_path.name)


def _collect_file_refs(doc: dict) -> list[str]:
    """从 FileReferences 中收集所有被引用的相对路径（扁平化为字符串列表）。

    ⚠️ **必须按字段结构显式提取，不能泛化地递归收集所有字符串叶子。**
    这是一个真实踩过的坑：``Expressions`` 的元素形如
    ``{"Name": "f01", "File": "f01.exp3.json"}``，``UserData`` 形如
    ``{"File": "a.cdi3.json", "Name": "x"}`` —— 其中的 ``Name`` 是**表情名 /
    部件名**，不是文件路径。泛化递归会把 ``"f01"``、``"x"`` 当成被引用文件，
    于是解析器报告「被引用的文件缺失: f01 / f02 / x」——
    一个**合法模型被误判为损坏**。

    各字段的真实形状：

    - ``Moc``: ``"foo.moc3"``（字符串）
    - ``Textures``: ``["a.png", ...]``
    - ``Physics``: ``"foo.physics3.json"``
    - ``Motions``: ``{"Idle": [{"File": "a.motion3.json", "Sound": "s.moc3"}], ...}``
    - ``Expressions``: ``[{"Name": "e1", "File": "a.exp3.json"}]``
    - ``UserData``: ``[{"File": "a.cdi3.json", "Name": "x"}]``
    - ``DisplayInfo``: 自由文本（不引用任何文件）

    同时兼容**变体**：某些工具把 ``Expressions`` 写成
    ``[{"f01": {"File": "a.exp3.json"}}]``，或把 ``Textures`` 写成
    ``{"Texture": ["a.png"]}`` —— 因此对未知的 list-of-dict 形态，
    只取其中**形似文件名**的字符串值（带已知扩展名），而不是一律取。
    """
    refs: list[str] = []
    fr = doc.get("FileReferences")
    if not isinstance(fr, dict):
        return refs

    def add(v):
        if isinstance(v, str) and v:
            refs.append(v)

    def looks_like_file(v: str) -> bool:
        """是否是「像文件名」的字符串（用于兼容未知容器形态）。"""
        return isinstance(v, str) and "." in v and not v.startswith("http")

    def take_file_fields(item):
        """从 dict 中取出所有明确是文件引用的字段。

        只认 ``File`` / ``Texture`` / ``Sound`` 这类**键名明确的**引用字段；
        ``Name`` / ``Type`` / ``meta`` 等是元数据，绝不取。

        ⚠️ 早前这里还认 ``Moc`` / ``Physics`` / ``Expression`` / ``Motion``，
        于是 ``UserData`` 条目里的嵌套元数据（例如
        ``{"File": "a.cdi3.json", "meta": {"Moc": "..."}}``）会被误取。
        这些名字是 **FileReferences 的顶层键**，不是列表项的字段名。
        """
        for k in ("File", "Texture", "Sound"):
            if k in item:
                add(item[k])

    # ── 标量字段 ──
    # ⚠️ ``DisplayInfo`` 是 **cdi3（用户数据）的真实引用键**。
    #   Cubism 3 的 ``model3.json`` 用它指向 ``*.cdi3.json``：
    #       "DisplayInfo": "c_0120.cdi3.json"
    #   早前把它误列入 KNOWN（当作"已知但非文件"的元数据键），
    #   导致 cdi3 被判成孤儿文件。必须显式收集。
    for key in ("Moc", "Physics"):
        if key in fr:
            add(fr[key])
    # ``DisplayInfo`` 在 Cubism 3 中指向 cdi3（用户数据）文件，
    # 但在部分导出器里它是**自由文本**。因此只在「像文件名」时才当引用。
    di = fr.get("DisplayInfo")
    if isinstance(di, str) and looks_like_file(di):
        add(di)

    # ── 纹理列表（可能是 list[str] 或 {"Texture": [...]}）──
    tex = fr.get("Textures")
    if isinstance(tex, list):
        for t in tex:
            add(t)
    elif isinstance(tex, dict):
        for v in tex.values():
            if isinstance(v, list):
                for t in v:
                    add(t)

    # ── 动作 ──
    motions = fr.get("Motions")
    if isinstance(motions, dict):
        for _group, items in motions.items():
            if isinstance(items, list):
                for it in items:
                    if isinstance(it, dict):
                        take_file_fields(it)
                    elif isinstance(it, str):
                        add(it)
    elif isinstance(motions, list):
        for it in motions:
            if isinstance(it, dict):
                take_file_fields(it)

    # ── 表情 ──
    exprs = fr.get("Expressions")
    if isinstance(exprs, list):
        for e in exprs:
            if isinstance(e, dict):
                take_file_fields(e)
                # 兼容 [{"f01": {"File": "..."}}] 形态
                for k, v in e.items():
                    if k not in ("Name", "Type") and isinstance(v, dict):
                        take_file_fields(v)
            elif isinstance(e, str):
                add(e)

    # ── 用户数据 ──
    ud = fr.get("UserData")
    if isinstance(ud, list):
        for u in ud:
            if isinstance(u, dict):
                take_file_fields(u)
            elif isinstance(u, str):
                add(u)

    # ── 未知字段：只收「像文件名」的值，避开 Name 等元数据 ──
    KNOWN = {"Moc", "Textures", "Physics", "Motions", "Expressions",
             "UserData", "DisplayInfo", "Version"}
    for key, val in fr.items():
        if key in KNOWN:
            continue
        if isinstance(val, str):
            if looks_like_file(val):
                add(val)
        elif isinstance(val, list):
            for it in val:
                if isinstance(it, str) and looks_like_file(it):
                    add(it)
                elif isinstance(it, dict):
                    take_file_fields(it)
                    for k, v in it.items():
                        if k not in ("Name", "Type") and isinstance(v, str) \
                                and looks_like_file(v):
                            add(v)
        elif isinstance(val, dict):
            for v in val.values():
                if isinstance(v, str) and looks_like_file(v):
                    add(v)
                elif isinstance(v, list):
                    for it in v:
                        if isinstance(it, str) and looks_like_file(it):
                            add(it)

    # 去重保序
    seen = set()
    out = []
    for r in refs:
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def _classify(ref: str) -> str:
    low = ref.lower()
    if low.endswith(CUBISM3_MAIN_SUFFIX) or low.endswith(CUBISM2_MAIN_SUFFIX):
        return "model-main"
    if low.endswith(".moc3"):
        return "moc3"
    if low.endswith(".moc"):
        return "moc2"
    if low.endswith(".motion3.json"):
        return "motion"
    if low.endswith(".physics3.json"):
        return "physics"
    if low.endswith(".exp3.json"):
        return "expression"
    if low.endswith(".cdi3.json") or low.endswith(".userdata3.json"):
        return "userdata"
    for s in TEXTURE_SUFFIXES:
        if low.endswith(s):
            return "texture"
    return "other"


def _collect_motions(doc: dict) -> list[dict]:
    """把 FileReferences.Motions 摊平成 [{group, file, sound}]。"""
    out = []
    fr = doc.get("FileReferences") or {}
    motions = fr.get("Motions")
    if isinstance(motions, dict):
        for group, items in motions.items():
            if not isinstance(items, list):
                continue
            for it in items:
                if isinstance(it, dict) and it.get("File"):
                    out.append({"group": group, "file": it["File"],
                                "sound": it.get("Sound")})
                elif isinstance(it, str):
                    out.append({"group": group, "file": it, "sound": None})
    return out


def _collect_expressions(doc: dict) -> list[dict]:
    """把 FileReferences.Expressions 摊平成 [{name, file}]。

    ⚠️ 兼容两种形态：
    - ``[{"Name": "f01", "File": "f01.exp3.json"}]``（标准）
    - ``[{"f01": {"File": "f01.exp3.json"}}]``（某些工具的变体）
    """
    out = []
    fr = doc.get("FileReferences") or {}
    exprs = fr.get("Expressions")
    if isinstance(exprs, list):
        for e in exprs:
            if isinstance(e, dict):
                if "File" in e:
                    out.append({"name": e.get("Name") or "", "file": e["File"]})
                else:
                    for k, v in e.items():
                        if isinstance(v, dict) and v.get("File"):
                            out.append({"name": k, "file": v["File"]})
            elif isinstance(e, str):
                out.append({"name": e, "file": e})
    return out


def _validate_moc_magic(path: Path, kind: str) -> dict:
    """校验 moc 二进制的魔数与版本号（不解析完整结构，只做可判定的头部检查）。"""
    try:
        with path.open("rb") as fh:
            head = fh.read(16)
    except OSError as e:
        raise Live2DError("无法读取 %s: %s" % (path.name, e))
    if len(head) < 4:
        raise Live2DError("%s 太短，无法判断 moc 格式" % path.name)
    if kind == "moc3":
        if not head.startswith(MOC3_MAGIC):
            raise Live2DError("%s 缺少 MOC3 魔数" % path.name)
        # MOC3 头: magic(4) + version(2)
        ver = struct.unpack("<H", head[4:6])[0] if len(head) >= 6 else 0
        return {"magic": "MOC3", "version": ver}
    if kind == "moc2":
        if not head.startswith(MOC_MAGIC):
            raise Live2DError("%s 缺少 MOC 魔数" % path.name)
        return {"magic": "MOC", "version": None}
    return {}


def _collect_vtube_manifest_refs(pkg_dir: Path) -> dict:
    """收集 VTube Studio ``manifest.json`` 里登记的动作与表情。

    为什么必须支持
    --------------
    真实世界里，**表情常常不在 ``model3.json`` 里**。VTube Studio 的模型包
    有一个独立的 ``manifest.json``，用 ``{name: {"File": ...}}`` 的形式登记
    动作与表情；而 ``model3.json`` 的 ``FileReferences.Expressions`` 常常
    **是空的**。

    真实案例（``Andersen216/dsh-whale-girl-live2d``）：
      - ``model3.json`` 只引用 12 个文件，**0 个表情**
      - ``manifest.json`` 登记了 **43 个表情**
    若只读 ``model3.json``，这些表情会被全部误判成「孤儿文件」，
    资产的技术统计也会完全失真。

    返回 ``{"motions": [...], "expressions": [...], "main": str|None}``。
    """
    out = {"motions": [], "expressions": [], "main": None}
    for cand in ("manifest.json", "model.json"):
        p = pkg_dir / cand
        if not p.is_file():
            continue
        try:
            doc = _read_json(p)
        except Live2DError:
            continue
        if not isinstance(doc, dict):
            continue
        # 只有当它看起来像 VTube Studio 清单时才采用
        if "expressions" not in doc and "motions" not in doc:
            continue
        out["main"] = cand
        for kind, key in (("motion", "motions"), ("expression", "expressions")):
            grp = doc.get(key) or {}
            if not isinstance(grp, dict):
                continue
            for name, entry in grp.items():
                rel = None
                if isinstance(entry, str):
                    rel = entry
                elif isinstance(entry, dict):
                    rel = entry.get("File") or entry.get("file")
                if rel:
                    out["%ss" % kind].append(
                        {"name": name, "file": rel, "kind": kind})
        break
    return out


def _collect_vtube_json_refs(pkg_dir: Path) -> dict:
    """收集 VTube Studio ``*.vtube.json``（模型设置文件）里登记的动作与表情。

    真实案例（``YJackie-Li/DeepSeek-chan``）：
      - ``model3.json`` 只引用 8 个文件（moc + 5 纹理 + 物理 + cdi3），
        **0 个动作、0 个表情**
      - 8 个动作在 ``Animation/*.motion3.json``
      - 23 个表情在 ``Exp3/*.exp3.json``
      - 两者都由 ``*.vtube.json`` 登记：
          · 动作 → ``FileReferences.IdleAnimation`` 等
          · 表情 → ``Hotkeys[].File``（Action = "ToggleExpression"）

    返回 ``{"motions": [...], "expressions": [...]}``。
    """
    out = {"motions": [], "expressions": []}
    for p in sorted(pkg_dir.glob("*.vtube.json")):
        try:
            doc = _read_json(p)
        except Live2DError:
            continue
        if not isinstance(doc, dict):
            continue
        fr = doc.get("FileReferences") or {}
        # 动作：IdleAnimation / IdleAnimationWhenTrackingLost 等
        for key, val in fr.items():
            if not isinstance(val, str) or not val:
                continue
            if not val.lower().endswith((".motion3.json", ".motion.json")):
                continue
            out["motions"].append({"name": key, "file": val, "kind": "motion"})
        # 表情：Hotkeys[].File
        for hk in doc.get("Hotkeys") or []:
            if not isinstance(hk, dict):
                continue
            rel = hk.get("File")
            if not isinstance(rel, str) or not rel:
                continue
            if not rel.lower().endswith((".exp3.json", ".exp.json")):
                continue
            out["expressions"].append(
                {"name": hk.get("Name") or rel, "file": rel, "kind": "expression"})
    return out


def _resolve_vtube_ref(pkg_dir: Path, rel: str) -> str | None:
    """把 VTube Studio 清单里的路径解析成包内真实相对路径。

    ⚠️ 真实案例里清单的路径前缀**并不一致**：
      - 表情写作 ``expressions/love.exp3.json``（带前缀）
      - 动作写作 ``idle.motion3.json``（**不带** ``motions/`` 前缀）
    而文件实际都在 ``motions/`` 与 ``expressions/`` 子目录里。

    因此解析顺序为：原路径 → ``motions/`` → ``expressions/`` → 同名文件
    在包内任意一级子目录中唯一命中。返回包内相对路径，找不到返回 None。
    """
    if (pkg_dir / rel).is_file():
        return rel
    for prefix in ("motions", "expressions", "Animation", "Exp3",
                   "Motion", "Expression"):
        cand = "%s/%s" % (prefix, rel)
        if (pkg_dir / cand).is_file():
            return cand
    # 包内唯一命中
    hits = [p for p in pkg_dir.rglob(rel) if p.is_file()]
    if len(hits) == 1:
        return str(hits[0].relative_to(pkg_dir))
    return None


def parse_live2d_package(pkg_dir: Path, main_name: str | None = None) -> dict:
    """解析一个 Live2D 模型包目录，返回结构化事实。

    :param pkg_dir: 模型包根目录（含主文件的目录）
    :param main_name: 主文件名；None 时自动探测
    :raises Live2DError: 结构非法
    """
    pkg_dir = Path(pkg_dir)
    if not pkg_dir.is_dir():
        raise Live2DError("模型包目录不存在: %s" % pkg_dir)

    # ── 定位主文件 ──
    if main_name:
        main_path = pkg_dir / main_name
        if not main_path.is_file():
            raise Live2DError("指定的主文件不存在: %s" % main_name)
    else:
        cands = sorted(pkg_dir.glob("*.model3.json"))
        if not cands:
            cands = sorted(pkg_dir.glob("*.model.json"))
        if not cands:
            raise Live2DError("%s 下没有 .model3.json / .model.json" % pkg_dir.name)
        if len(cands) > 1:
            raise Live2DError(
                "%s 下有多个主文件，需显式指定: %s"
                % (pkg_dir.name, ", ".join(c.name for c in cands)))
        main_path = cands[0]

    generation = detect_cubism_generation(main_path)
    doc = _read_json(main_path)

    if not isinstance(doc, dict):
        raise Live2DError("%s 顶层不是对象" % main_path.name)

    # ── 版本号 ──
    version = doc.get("Version") or (doc.get("FileReferences") or {}).get("Version")

    # ── 引用收集与存在性检查 ──
    refs = _collect_file_refs(doc)

    # VTube Studio 清单可能额外登记动作/表情（model3.json 里常常没有）
    vtube = _collect_vtube_manifest_refs(pkg_dir)
    vtube_json = _collect_vtube_json_refs(pkg_dir)
    for kind in ("motions", "expressions"):
        vtube.setdefault(kind, [])
        vtube[kind].extend(vtube_json.get(kind, []))
    vtube_extra = []
    vtube_unresolved = []
    for kind in ("motions", "expressions"):
        for item in vtube.get(kind, []):
            raw = item["file"]
            resolved = _resolve_vtube_ref(pkg_dir, raw)
            if resolved is None:
                vtube_unresolved.append(raw)
                continue
            item["file"] = resolved
            if resolved not in refs:
                vtube_extra.append(resolved)
                refs.append(resolved)

    referenced_abs = set()
    missing = []
    by_role: dict[str, list[str]] = {}
    for ref in refs:
        role = _classify(ref)
        by_role.setdefault(role, []).append(ref)
        target = (pkg_dir / ref)
        try:
            target.resolve().relative_to(pkg_dir.resolve())
        except ValueError:
            raise Live2DError("引用越界模型包目录: %s" % ref)
        if not target.is_file():
            missing.append(ref)
        else:
            referenced_abs.add(target.resolve())
            if target.stat().st_size == 0:
                raise Live2DError("被引用的文件为空: %s" % ref)

    # ── moc 头部校验 ──
    moc_info = {}
    for kind in ("moc3", "moc2"):
        for ref in by_role.get(kind, []):
            moc_info[kind] = _validate_moc_magic(pkg_dir / ref, kind)

    # ── 统计 ──
    motions = _collect_motions(doc)
    expressions = _collect_expressions(doc)
    # 合并 VTube Studio 清单登记的表情/动作（避免漏统计）
    known_expr = {e["file"] for e in expressions}
    for item in vtube.get("expressions", []):
        if item["file"] not in known_expr:
            expressions.append({"name": item["name"], "file": item["file"]})
            known_expr.add(item["file"])
    known_motion = {m["file"] for m in motions}
    for item in vtube.get("motions", []):
        if item["file"] not in known_motion:
            motions.append({"group": item["name"], "file": item["file"],
                            "sound": None})
            known_motion.add(item["file"])
    textures = by_role.get("texture", [])
    params = doc.get("Parameters") if isinstance(doc.get("Parameters"), list) else []
    # Cubism 3 的动作数量按「文件」计（同名文件可能出现在多个 group）
    motion_files = {m["file"] for m in motions}
    expression_files = {e["file"] for e in expressions}

    # ── 孤儿文件（存在但未被引用）──
    # ⚠️ 全部用**绝对路径**做集合运算，再用绝对基准算相对路径。
    #    早前这里混用了相对 pkg_dir 与 resolve() 后的绝对路径，
    #    在 pkg_dir 是相对路径时（如归档内实跑）集合运算会静默错乱，
    #    且 relative_to() 会抛 ValueError。
    pkg_abs = pkg_dir.resolve()
    on_disk = set()
    for p in pkg_abs.rglob("*"):
        if p.is_file() and p.resolve() != main_path.resolve():
            on_disk.add(p.resolve())
    orphans = sorted(
        str(p.relative_to(pkg_abs)) for p in (on_disk - referenced_abs))

    # ── 「已知未登记」：VTube Studio 的清单并不总是登记包内全部资源 ──
    # 真实案例（YJackie-Li/DeepSeek-chan）：
    #   Exp3/ 目录有 23 个表情，*.vtube.json 的 Hotkeys 只登记了 21 个；
    #   Animation/ 目录有 8 个动作，FileReferences 只登记了 2 个。
    # 多出来的是模型作者自备、未挂到 VTS 快捷键/动画槽的资源 ——
    # 它们是**合法内容**，只是没被 VTS 清单引用。
    # 与之相对，「真正的孤儿」是既没被任何清单登记、
    # 也不属于表情/动作扩展名的散落文件。
    res_exts = (".exp3.json", ".exp.json", ".motion3.json", ".motion.json")
    # 清单文件本身（manifest.json / *.vtube.json）不是「孤儿」，
    # 它们是**元数据载体**，只是不被 model3.json 引用。
    meta_files = {"manifest.json", "model.json"}
    known_unregistered = sorted(
        o for o in orphans if o.lower().endswith(res_exts))
    true_orphans = sorted(
        o for o in orphans
        if not o.lower().endswith(res_exts)
        and o not in meta_files
        and not o.lower().endswith(".vtube.json"))

    return {
        "mainFile": main_path.name,
        "mainPath": str(main_path),
        "cubismGeneration": generation,
        "version": version,
        "mocInfo": moc_info,
        "referencedFiles": refs,
        "referencedCount": len(refs),
        "missingFiles": missing,
        "missingCount": len(missing),
        "orphanFiles": true_orphans,
        "orphanCount": len(true_orphans),
        "unregisteredResources": known_unregistered,
        "unregisteredCount": len(known_unregistered),
        "allUnreferenced": orphans,
        "counts": {
            "textures": len(textures),
            "motions": len(motion_files),
            "motionSlots": len(motions),
            "expressions": len(expression_files),
            "expressionSlots": len(expressions),
            "physics": len(by_role.get("physics", [])),
            "userdata": len(by_role.get("userdata", [])),
            "parameters": len(params),
        },
        "roles": by_role,
        "motions": motions,
        "expressions": expressions,
        "vtubeManifest": vtube.get("main"),
        "vtubeJsonFiles": sorted(p.name for p in pkg_dir.glob("*.vtube.json")),
        "vtubeExtraRefs": sorted(set(vtube_extra)),
        "vtubeUnresolved": sorted(set(vtube_unresolved)),
    }


def validate_live2d_package(pkg_dir: Path, main_name: str | None = None) -> dict:
    """完整性校验：返回 {'ok': bool, 'errors': [...], 'warnings': [...], 'facts': {...}}。

    判据（全部可判定，无主观项）：
    - 主文件可解析
    - 所有被引用的文件都存在且非空
    - 至少有一个 moc（moc3 或 moc2）
    - 至少一张纹理
    - moc 魔数正确

    警告项（不算失败）：
    - 存在孤儿文件（未被引用）
    - 没有动作 / 没有表情 / 没有物理
    """
    errors: list[str] = []
    warnings: list[str] = []
    facts = {}
    try:
        facts = parse_live2d_package(pkg_dir, main_name)
    except Live2DError as e:
        return {"ok": False, "errors": [str(e)], "warnings": [], "facts": {}}

    for m in facts["missingFiles"]:
        errors.append("被引用的文件缺失: %s" % m)

    counts = facts["counts"]
    if not (facts["roles"].get("moc3") or facts["roles"].get("moc2")):
        errors.append("模型未引用 moc 本体（moc3/moc2）")
    if counts["textures"] == 0:
        errors.append("模型未引用任何纹理")
    if counts["parameters"] == 0:
        warnings.append("Parameters 为空（Cubism 3 通常不内嵌参数表，属正常）")
    if counts["motions"] == 0:
        warnings.append("未引用任何动作文件")
    if counts["expressions"] == 0:
        warnings.append("未引用任何表情文件")
    if counts["physics"] == 0:
        warnings.append("未引用物理设置文件")
    if facts["orphanCount"]:
        warnings.append("存在 %d 个未被引用的文件: %s"
                        % (facts["orphanCount"], ", ".join(facts["orphanFiles"][:5])))
    if facts.get("unregisteredCount"):
        warnings.append("有 %d 个表情/动作文件未被 VTube Studio 清单登记（合法但未挂载）"
                        % facts["unregisteredCount"])

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "facts": facts,
    }


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Live2D 模型包结构解析与校验")
    ap.add_argument("package", help="模型包目录")
    ap.add_argument("--main", help="主文件名（多主文件时必填）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args(argv)

    res = validate_live2d_package(Path(args.package), args.main)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
    else:
        f = res["facts"]
        print("包       : %s" % args.package)
        if f:
            print("主文件   : %s (Cubism %s, Version=%s)"
                  % (f["mainFile"], f["cubismGeneration"], f["version"]))
            print("引用文件 : %d (缺失 %d, 孤儿 %d)"
                  % (f["referencedCount"], f["missingCount"], f["orphanCount"]))
            c = f["counts"]
            print("统计     : 纹理 %d / 动作 %d / 表情 %d / 物理 %d / 参数 %d"
                  % (c["textures"], c["motions"], c["expressions"],
                     c["physics"], c["parameters"]))
            print("moc      : %s" % (f["mocInfo"] or "-"))
        for e in res["errors"]:
            print("ERROR  : %s" % e)
        for w in res["warnings"]:
            print("WARN   : %s" % w)
        print("结论    : %s" % ("通过" if res["ok"] else "失败"))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
