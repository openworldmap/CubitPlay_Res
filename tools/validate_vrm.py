#!/usr/bin/env python3
"""
VRM 资产验证器 —— 下载候选 .vrm 并做结构/元数据校验。

这是「不靠文件名猜测」的关键：真实解析 VRM（GLB 二进制），
读出 VRM 版本、meta（作者/许可/版权）、humanoid 骨骼数、expressions、springBone。

关键实现要点（踩坑记录）：
  1. **Git LFS**：raw.githubusercontent.com 对 LFS 托管文件返回的是 133 字节指针
     （"version https://git-lfs.github.com/spec/v1"），不是真实内容。
     必须改用 LFS 专用端点：
        https://media.githubusercontent.com/media/<owner>/<repo>/<branch>/<path>
     解析器需识别指针并自动改道。
  2. **VRM 双格式**：
        VRM 0.x -> extensions.VRM          （specVersion 0.0，exporterVersion）
        VRM 1.0 -> extensions.VRMC_vrm      （version 1.0）
     骨骼/表情/弹簧的扩展键也随版本不同：
        VRM 0.x: VRM_humanoid / VRM_expressions / VRM_springBone
        VRM 1.0: VRMC_humanoid / VRMC_expressions / VRMC_springBone
     只认 VRMC_* 会把 0.x 全判成「0 骨骼」假阴性。

用法:
  python3 validate_vrm.py --url <url> --out /tmp/x.vrm
  python3 validate_vrm.py --batch /tmp/candidates.json
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import urllib.parse

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

GLB_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
LFS_OID_RE = re.compile(rb"oid sha256:([0-9a-f]{64})")
LFS_SIZE_RE = re.compile(rb"size (\d+)")


def _curl(url: str, dest: str | None = None, timeout: int = 240) -> tuple[int, bytes, str]:
    """返回 (http_code, body_bytes, resolved_url)。dest 非空时同时落盘。"""
    cmd = ["curl", "-s", "-L", "--max-time", str(timeout), "-A", UA]
    if dest:
        cmd += ["-o", dest]
    cmd += ["-w", "%{http_code}\n%{url_effective}", url]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout + 15)
        raw = r.stdout
        if dest:
            # 末尾是 status\nurl，需要从 stdout 里剥离（-o 时 body 不在 stdout）
            parts = raw.rsplit(b"\n", 1)
            code = parts[0].decode().strip() if parts else "000"
            resolved = parts[1].decode().strip() if len(parts) > 1 else url
            body = b""
        else:
            lines = raw.split(b"\n")
            code = lines[-2].decode().strip() if len(lines) >= 2 else "000"
            resolved = lines[-1].decode().strip()
            body = b"\n".join(lines[:-2])
        return int(code or 0), body, resolved
    except Exception as e:
        return 0, b"", f"ERR {e}"


def lfs_media_url(url: str) -> str | None:
    """raw.githubusercontent.com/<o>/<r>/<branch>/<path> -> media.githubusercontent.com/media/..."""
    m = re.match(r"https://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+)$", url)
    if not m:
        return None
    o, r, branch, path = m.groups()
    return f"https://media.githubusercontent.com/media/{o}/{r}/{branch}/{urllib.parse.quote(path)}"


def _glb_declared_length(path: str) -> int | None:
    """从 GLB header 读取声明的总长度（用于检测下载截断）。"""
    try:
        with open(path, "rb") as f:
            head = f.read(12)
        if len(head) < 12:
            return None
        magic, _ver, length = struct.unpack("<III", head)
        if magic != GLB_MAGIC:
            return None
        return length
    except Exception:
        return None


def fetch_bytes(url: str, dest: str, timeout: int = 300, retries: int = 3) -> tuple[bool, str]:
    """下载；识别 LFS 指针并自动改道 media endpoint；校验完整性（防截断）。"""
    last = ""
    for _attempt in range(1, retries + 1):
        code, _, _ = _curl(url, dest, timeout)
        if code != 200 or not os.path.exists(dest) or os.path.getsize(dest) < 128:
            last = f"http {code}"
            continue

        with open(dest, "rb") as f:
            head = f.read(200)
        if head.startswith(b"version https://git-lfs.github.com/spec/v1"):
            alt = lfs_media_url(url)
            if alt:
                code2, _, _ = _curl(alt, dest, timeout)
                if code2 == 200 and os.path.getsize(dest) > 1024:
                    with open(dest, "rb") as f2:
                        if f2.read(4) == b"glTF":
                            declared = _glb_declared_length(dest)
                            actual = os.path.getsize(dest)
                            if declared and actual < declared:
                                last = f"lfs media truncated {actual}/{declared}"
                                continue
                            return True, "200 (lfs-resolved via media endpoint)"
                last = f"lfs media failed (http {code2})"
                continue
            last = "LFS pointer and no media endpoint available"
            continue
        if head[:4] != b"glTF":
            last = "not a GLB (magic mismatch)"
            continue

        # 完整性：GLB header 声明长度必须与实际文件大小一致（防截断）
        declared = _glb_declared_length(dest)
        actual = os.path.getsize(dest)
        if declared and actual < declared:
            last = f"truncated {actual}/{declared} bytes"
            continue
        return True, "200"

    return False, last or "unknown error"


def _read_scalar_times(json_doc: dict, bin_data: bytes, acc: dict) -> float:
    """从 accessor 解出标量时间戳的末值（动画时长，秒）。

    VRMA 导出器常常省略 accessor.min/max —— 只看 min/max 会把所有
    动画时长读成 0.0。这里直接解 BIN chunk。
    """
    try:
        if acc.get("type") != "SCALAR" or acc.get("componentType") != 5126:
            return 0.0
        bvs = json_doc.get("bufferViews") or []
        bvi = acc.get("bufferView")
        if not isinstance(bvi, int) or not (0 <= bvi < len(bvs)):
            return 0.0
        bv = bvs[bvi]
        start = int(bv.get("byteOffset") or 0) + int(acc.get("byteOffset") or 0)
        cnt = int(acc.get("count") or 0)
        if cnt <= 0:
            return 0.0
        end = start + cnt * 4
        if end > len(bin_data):
            return 0.0
        vals = struct.unpack_from("<%df" % cnt, bin_data, start)
        return float(vals[-1]) - float(vals[0])
    except Exception:
        return 0.0


def parse_glb(path: str) -> dict:
    """解析 GLB -> JSON chunk -> VRM 元数据（兼容 VRM 0.x / 1.0）。"""
    with open(path, "rb") as f:
        magic, version, length = struct.unpack("<III", f.read(12))
        if magic != GLB_MAGIC:
            raise ValueError(f"not a GLB: magic=0x{magic:08x}")
        total = os.path.getsize(path)
        json_doc = None
        bin_data = b""
        bin_len = 0
        while f.tell() < total:
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            clen, ctype = struct.unpack("<II", hdr)
            data = f.read(clen)
            if ctype == CHUNK_JSON:
                json_doc = json.loads(data.decode("utf-8", errors="replace"))
            elif ctype == CHUNK_BIN:
                bin_data = data
                bin_len = clen
        if json_doc is None:
            raise ValueError("no JSON chunk")

    ext = json_doc.get("extensions", {}) or {}

    # ------------------------------------------------------------------
    # 版本识别
    #   VRM 1.0 -> extensions.VRMC_vrm（specVersion 字段）
    #   VRM 0.x -> extensions.VRM（specVersion 字段）
    # 注意：规范字段是 `specVersion`，`version` 只在部分导出器里出现，
    #       必须两者都读，否则会把 1.0 误判成无版本。
    # ------------------------------------------------------------------
    # VRMA (VRM 1.0 动画容器) —— 只有 VRMC_vrm_animation 扩展，没有 VRMC_vrm
    is_vrma = "VRMC_vrm_animation" in ext and "VRMC_vrm" not in ext and "VRM" not in ext

    if "VRMC_vrm" in ext:
        vrm = ext.get("VRMC_vrm") or {}
        spec = str(vrm.get("specVersion") or vrm.get("version") or "1.0")
        meta = vrm.get("meta") or {}
    elif "VRM" in ext:
        vrm = ext.get("VRM") or {}
        spec = str(vrm.get("specVersion") or "0.0")
        meta = vrm.get("meta") or {}
    else:
        vrm, meta = {}, {}
        spec = "vrma-1.0" if is_vrma else "none"

    # 退化 meta 检测：不少 Blender 导出器在字段未填写时会写入字面量
    # "undefined" / "null" / "None" 字符串，而不是省略或置 null。
    # 这些不是有效的元数据，如实标记出来，避免下游把 "undefined" 当成作者名。
    _DEGENERATE = {"undefined", "null", "none", "n/a", "unknown", "todo", "-"}
    degenerate_fields: list[str] = []

    def _clean(val):
        if isinstance(val, str) and val.strip().lower() in _DEGENERATE:
            return None
        if isinstance(val, list):
            out = [v for v in val if not (isinstance(v, str)
                                          and v.strip().lower() in _DEGENERATE)]
            if len(out) != len(val):
                degenerate_fields.append("authors")
            return out or None
        return val

    if meta:
        for _k in ("name", "version", "licenseUrl", "contactInformation",
                   "copyrightInformation", "avatarPermission", "commercialUsage",
                   "creditNotation", "modification"):
            if _k in meta:
                _new = _clean(meta[_k])
                if _new is None and meta[_k] is not None:
                    degenerate_fields.append(_k)
                    meta[_k] = None
                else:
                    meta[_k] = _new
        if "authors" in meta:
            _a = _clean(meta["authors"])
            meta["authors"] = _a
            if _a is None and meta.get("authors") is None:
                meta["authors"] = None

    # ------------------------------------------------------------------
    # humanoid 骨骼 —— 4 种来源，逐一尝试
    #   A. VRM 1.0: VRMC_vrm.humanoid.humanBones（对象）
    #   B. VRM 0.x: VRM.humanoid.humanBones（内嵌，部分导出器如此）
    #   C. VRM 0.x: 顶层 VRM_humanoid.humanoid[].humanBones
    #   D. 回退:   节点名匹配（含 VRoid 的 J_Bip_C_ / mixamorig: 前缀变体）
    # ------------------------------------------------------------------
    # VRoid/Unity/Blender 的骨骼命名变体，统一归一到规范名
    BONE_ALIASES = {
        "hips": "hips", "pelvis": "hips",
        "spine": "spine", "spine1": "spine", "spine2": "spine",
        "chest": "chest", "chest1": "chest", "chest2": "chest",
        "upperchest": "upperChest", "upper_chest": "upperChest",
        "neck": "neck", "neck1": "neck",
        "head": "head",
        "leftshoulder": "leftShoulder", "rightshoulder": "rightShoulder",
        "leftupperarm": "leftUpperArm", "rightupperarm": "rightUpperArm",
        "leftlowerarm": "leftLowerArm", "rightlowerarm": "rightLowerArm",
        "lefthand": "leftHand", "righthand": "rightHand",
        "leftupperleg": "leftUpperLeg", "rightupperleg": "rightUpperLeg",
        "leftlowerleg": "leftLowerLeg", "rightlowerleg": "rightLowerLeg",
        "leftfoot": "leftFoot", "rightfoot": "rightFoot",
        "lefttoe": "leftToes", "lefttoes": "leftToes",
        "righttoe": "rightToes", "righttoes": "rightToes",
        "lefteye": "leftEye", "righteye": "rightEye",
        "jaw": "jaw",
    }

    def _norm_bone(raw: str) -> str | None:
        """把各种命名的骨骼节点名归一到 VRM 规范名。"""
        n = raw.strip()
        if not n:
            return None
        # 1) 剥掉常见前缀。VRoid 的 J_Bip_L_ / J_Bip_R_ 本身就编码了左右，
        #    剥的时候必须把 side 记下来，否则会丢掉信息。
        side = None
        for pat, s in (("J_Bip_L_", "left"), ("J_Bip_R_", "right"), ("J_Bip_C_", None),
                       ("mixamorig:", None), ("Bone ", None),
                       ("Armature.", None), ("Bip01 ", None)):
            if n.startswith(pat):
                if s:
                    side = s
                n = n[len(pat):]
                break
        # 2) 剥掉剩余的左右/中心修饰词（VRoid 的 J_Bip_C_ 之外的写法，
        #    例如 "LeftUpperArm" / "left_upper_arm" / "arm.L"）
        for pre, s in (("left", "left"), ("l_", "left"), ("l.", "left"),
                       ("right", "right"), ("r_", "right"), ("r.", "right")):
            if n.lower().startswith(pre):
                side = side or s
                n = n[len(pre):]
                break
        if n.lower().endswith(".l") or n.lower().endswith("_l"):
            side = side or "left"
            n = n[:-2]
        elif n.lower().endswith(".r") or n.lower().endswith("_r"):
            side = side or "right"
            n = n[:-2]
        n = n.replace("_", "").replace(" ", "").replace("-", "").lower()
        base = BONE_ALIASES.get(n)
        if base is None and side:
            # 组合形式：leftUpperArm / rightHand ...
            base = BONE_ALIASES.get(side + n)
        if base is None:
            return None
        # 有些别名表项本身已含左右（如 leftshoulder），此时不再加前缀
        if side and base in ("leftShoulder", "rightShoulder",
                             "leftUpperArm", "rightUpperArm",
                             "leftLowerArm", "rightLowerArm",
                             "leftHand", "rightHand",
                             "leftUpperLeg", "rightUpperLeg",
                             "leftLowerLeg", "rightLowerLeg",
                             "leftFoot", "rightFoot",
                             "leftToes", "rightToes",
                             "leftEye", "rightEye"):
            return base
        return base

    human_parts: list[str] = []
    bone_source = "none"
    is_vrm10 = "VRMC_vrm" in ext

    # A: VRMC_vrm.humanoid（仅 VRM 1.0）
    hb = vrm.get("humanoid")
    if is_vrm10 and isinstance(hb, dict) and isinstance(hb.get("humanBones"), dict):
        human_parts = list(hb["humanBones"].keys())
        bone_source = "VRMC_vrm.humanoid"
    elif is_vrm10 and isinstance(hb, list):
        for h in hb:
            human_parts.extend((h.get("humanBones") or {}).keys())
        if human_parts:
            bone_source = "VRMC_vrm.humanoid[]"

    # B: VRM.humanoid（VRM 0.x 内嵌）
    if not human_parts and not is_vrm10 and isinstance(hb, dict) \
            and isinstance(hb.get("humanBones"), dict):
        human_parts = list(hb["humanBones"].keys())
        bone_source = "VRM.humanoid"
    if not human_parts:
        for key in ("VRMC_humanoid", "VRM_humanoid"):
            hh = ext.get(key)
            if not isinstance(hh, dict):
                continue
            if isinstance(hh.get("humanBones"), dict):
                human_parts = list(hh["humanBones"].keys())
                bone_source = key
                break
            for h in (hh.get("humanoid") or []):
                human_parts.extend((h.get("humanBones") or {}).keys())
            if human_parts:
                bone_source = key + "[]"
                break

    # C2: 纯 glTF（无 VRM 扩展）—— 用 skin 的 joint 列表作为骨骼集
    #     社区大量 3D 桌宠是 GLB + 自研运行时（cyber-cat / KuroCat naiwa），
    #     它们有 skin 但没有 VRM humanoid；此时 skin joints 才是真实骨骼数。
    skin_joints: list[str] = []
    skins = json_doc.get("skins") or []
    if skins:
        nodes = json_doc.get("nodes") or []
        for sk in skins:
            for ni in (sk.get("joints") or []):
                nm = (nodes[ni].get("name") or "") if isinstance(ni, int) and ni < len(nodes) else ""
                if nm and nm not in skin_joints:
                    skin_joints.append(nm)

    # D: 节点名回退（含命名变体归一）
    if not human_parts:
        found = []
        for n in ((x.get("name") or "") for x in (json_doc.get("nodes") or [])):
            norm = _norm_bone(n)
            if norm and norm not in found:
                found.append(norm)
        human_parts = found
        bone_source = "node-name-fallback" if found else "none"

    # E: GLB 专用 —— skin joints 直接作为骨骼清单
    #    非人形角色（猫/机器人）没有 VRM humanoid，但骨骼数依然是有用信息。
    if not is_vrm10 and not vrm and skin_joints:
        human_parts = skin_joints
        bone_source = "glTF skin.joints"

    # ------------------------------------------------------------------
    # 表情 —— 4 种来源
    #   A. VRM 1.0: VRMC_vrm.expressions.{preset,custom}
    #   B. VRM 0.x: VRM.blendShapeMaster（内嵌）
    #   C. 顶层 VRMC_expressions / VRM_expressions
    #   D. 回退:   morph target 名称
    # ------------------------------------------------------------------
    expressions: list[str] = []
    expr_source = "none"

    ex_obj = vrm.get("expressions")
    if isinstance(ex_obj, dict):
        for group in ("preset", "custom"):
            g = ex_obj.get(group)
            if isinstance(g, dict):
                expressions.extend(g.keys())
        if expressions:
            expr_source = "VRMC_vrm.expressions"

    if not expressions and isinstance(vrm.get("blendShapeMaster"), dict):
        bsm = vrm["blendShapeMaster"]
        # VRM 0.x 的 blendShapeMaster 有两种形态：
        #   a) {"blendShapeGroups": [ {name, presetName, binds:[...]}, ... ]}
        #   b) {"<expressionName>": {bindShapeIndex, ...}, ...}   （部分导出器）
        groups = bsm.get("blendShapeGroups")
        if isinstance(groups, list):
            for g in groups:
                nm = g.get("name") or g.get("presetName")
                if nm:
                    expressions.append(nm)
            if expressions:
                expr_source = "VRM.blendShapeMaster.blendShapeGroups"
        else:
            expressions.extend(list(bsm.keys()))
            if expressions:
                expr_source = "VRM.blendShapeMaster"

    if not expressions:
        for key in ("VRMC_expressions", "VRM_expressions"):
            ee = ext.get(key)
            if isinstance(ee, dict):
                names = []
                for e in (ee.get("expressions") or []):
                    names.append((e.get("expression") or {}).get("name", "?"))
                if not names and isinstance(ee.get("expressions"), dict):
                    names = list(ee["expressions"].keys())
                if names:
                    expressions = names
                    expr_source = key
                    break

    if not expressions:
        # 回退：morph target 名
        mt_names: list[str] = []
        for m in (json_doc.get("meshes") or []):
            for prim in (m.get("primitives") or []):
                for t in (prim.get("targets") or []):
                    for k in (t.get("extras") or {}):
                        if k not in mt_names:
                            mt_names.append(k)
        if mt_names:
            expressions = mt_names
            expr_source = "morphtarget-fallback"

    # ------------------------------------------------------------------
    # springBone
    #   A. VRM 1.0: VRMC_springBone.{springs[],colliders[]}
    #   B. VRM 0.x: VRM.secondaryAnimation（内嵌）
    #   C. 顶层 VRM_springBone.{jointGroups[],colliderGroups[]}
    #
    # 注意计数口径，避免双计：
    #   * VRM 1.0 的 springs[] 元素是「组」，组内骨骼在 joints[]；
    #     spring_bones 记组数，spring_joints 记骨骼总数。
    #   * VRM 1.0 同时存在 colliders[] 和 colliderGroups[]（后者只是前者的
    #     索引分组），两者相加会把碰撞器数量翻倍 —— 优先取 colliders[]。
    # ------------------------------------------------------------------
    spring_bones = 0        # springBone 组数
    spring_joints = 0       # 组内骨骼总数
    spring_colliders = 0
    sb = ext.get("VRMC_springBone") or ext.get("VRM_springBone") or {}
    if isinstance(sb.get("springs"), list):
        spring_bones = len(sb["springs"])
        for s in sb["springs"]:
            spring_joints += len(s.get("joints") or s.get("bones") or [])
    if isinstance(sb.get("jointGroups"), list):
        for g in sb["jointGroups"]:
            spring_bones += len(g.get("joints") or [])
    if isinstance(sb.get("colliders"), list):
        spring_colliders = len(sb["colliders"])
    elif isinstance(sb.get("colliderGroups"), list):
        for g in sb["colliderGroups"]:
            spring_colliders += len(g.get("colliders") or [])

    if spring_bones == 0 and isinstance(vrm.get("secondaryAnimation"), dict):
        sa = vrm["secondaryAnimation"]
        for g in (sa.get("boneGroups") or []):
            n = len(g.get("bones") or [])
            spring_bones += n
            spring_joints += n
        for g in (sa.get("colliderGroups") or []):
            spring_colliders += len(g.get("colliders") or [])


    meshes = json_doc.get("meshes") or []
    materials = json_doc.get("materials") or []

    # ---- 几何规模统计（判断"水货"的关键）----
    # 顶点/三角面数直接反映模型精细度：
    #   < 2k 面   -> 基本是浮空头雕 / 低模挂件
    #   2k-20k 面 -> 简化风格角色
    #   20k-100k  -> 正常 VRM 角色
    #   > 100k    -> 精细角色
    # 注意：glTF 里 attributes.POSITION / indices 存的是 accessor 的**索引**，
    # 不是元素个数。必须回 accessors[] 里取 count，否则会把索引号当面数
    # （曾导致把 9889 点的模型误判成 171 面）。
    accessors = json_doc.get("accessors") or []

    def _count(ref) -> int:
        if isinstance(ref, dict):
            return int(ref.get("count") or 0)
        if isinstance(ref, int) and 0 <= ref < len(accessors):
            return int(accessors[ref].get("count") or 0)
        return 0

    verts = 0
    tris = 0
    for m in meshes:
        for pr in (m.get("primitives") or []):
            n = _count((pr.get("attributes") or {}).get("POSITION"))
            verts += n
            idx = pr.get("indices")
            tris += (_count(idx) // 3) if idx is not None else n // 3
    textures = len(json_doc.get("textures") or [])
    images = len(json_doc.get("images") or [])
    animations = len(json_doc.get("animations") or [])

    # ---- 水货评级 ----
    # 结构上合法 ≠ 能用。只有"头 + 简化骨骼 + 无贴图"的模型在实际驱动中
    # 会立刻露馅：没有身体、没有材质细节、动作穿模。
    quality_notes = []
    if tris < 2000:
        quality_notes.append(f"几何极简（{tris} 面），仅够做浮空头雕/挂件，缺少身体")
    elif tris < 20000:
        quality_notes.append(f"几何简化（{tris} 面），风格化低模")
    if textures == 0 and images == 0:
        quality_notes.append("无任何贴图，全部纯色材质")
    if not animations:
        quality_notes.append("文件内无动画")
    # humanoid 缺关键骨骼（眼/下颌）= 作者做了简化人形
    present = set(human_parts or [])
    # jaw 在 VRM 1.0 里是可选骨骼，不能据此判负；眼睛才影响 look-at / 眨眼表情。
    # 但只有人形规模（>=15 根 humanoid 骨骼）才按人形标准判负 ——
    # 猫/机器人这类 5-6 根骨骼的角色本来就没有眼球。
    if len(human_parts or []) >= 15:
        for req_bone in ("leftEye", "rightEye"):
            if req_bone not in present:
                quality_notes.append(f"缺 humanoid 骨骼 {req_bone}（简化人形，无眼球控制）")
                break

    # ---- 质量分级 ----
    # experimental = 结构合法但基本不可用（面数极低 / 无贴图 / 只有头）
    # simplified   = 风格化低模角色
    # standard     = 正常 VRM 角色
    # production   = 精细角色
    # ------------------------------------------------------------------
    # VRMA（VRM 1.0 动画容器）—— 与模型完全不同的资产类型
    # ------------------------------------------------------------------
    vrma_clips = []
    vrma_duration = 0.0
    vrma_channels = 0
    vrma_target_bones = []
    if is_vrma:
        anims = json_doc.get("animations") or []
        accessors = json_doc.get("accessors") or []
        for a in anims:
            chans = a.get("channels") or []
            vrma_channels += len(chans)
            dur = 0.0
            for ch in chans:
                smp = (a.get("samplers") or [])[ch.get("sampler")] if ch.get("sampler") is not None else {}
                inp = smp.get("input")
                if not (isinstance(inp, int) and 0 <= inp < len(accessors)):
                    continue
                acc = accessors[inp]
                mx = acc.get("max")
                if isinstance(mx, list) and mx:
                    try:
                        dur = max(dur, float(mx[0]))
                        continue
                    except (TypeError, ValueError):
                        pass
                # VRMA 导出器常常不写 accessor.min/max —— 必须解 BIN chunk
                # 才能拿到真实时长（否则永远读到 0.0s）
                d = _read_scalar_times(json_doc, bin_data, acc)
                if d:
                    dur = max(dur, d)
            vrma_clips.append({"name": a.get("name"), "channels": len(chans), "duration": round(dur, 3)})
            vrma_duration = max(vrma_duration, dur)
        # VRMA 的 humanoid 是"被驱动的目标骨骼集合"，与模型的骨骼定义不同
        vrma_hb = ((ext.get("VRMC_vrm_animation") or {}).get("humanoid") or {})
        vrma_target_bones = sorted((vrma_hb.get("humanBones") or {}).keys())

    # 非人形角色（猫/机器人/机械）单独一档：骨骼少是设计选择，不是缺陷
    is_biped = len(human_parts or []) >= 15
    if is_vrma:
        quality_level = "animation-clip" if vrma_channels > 0 else "experimental"
    elif not is_biped:
        quality_level = "character-lowpoly" if tris >= 5000 else "experimental"
    elif tris < 5000 or (textures == 0 and images == 0 and tris < 15000):
        quality_level = "experimental"
    elif tris < 30000:
        quality_level = "simplified"
    elif tris >= 50000 and textures > 0:
        quality_level = "production"
    else:
        quality_level = "standard"

    return {
        "glb_version": version,
        "glb_length": length,
        "bin_length": bin_len,
        "vrm_spec": spec,
        "meta": {
            "name": meta.get("name"),
            "version": meta.get("version"),
            "authors": meta.get("authors"),
            "copyrightInformation": meta.get("copyrightInformation"),
            "licenseUrl": meta.get("licenseUrl"),
            "contactInformation": meta.get("contactInformation"),
            "avatarPermission": meta.get("avatarPermission"),
            "commercialUsage": meta.get("commercialUsage"),
            "creditNotation": meta.get("creditNotation"),
            "modification": meta.get("modification"),
            "allowRedistribution": meta.get("allowRedistribution"),
            # 上游导出器把未填字段写成字面量 "undefined"/"null" 的字段清单
            "degenerateFields": sorted(set(degenerate_fields)),
        },
        # VRMA 没有模型骨骼，它的 humanoid 是"被驱动的目标骨骼集合"
        "humanoid_bones": (len(vrma_target_bones) if is_vrma else len(human_parts)),
        "humanoid_bone_source": ("VRMC_vrm_animation.humanoid" if is_vrma else bone_source),
        "humanoid_parts_sample": human_parts[:8],
        "expressions": expressions,
        "expression_count": len(expressions),
        "expression_source": expr_source,
        "spring_bones": spring_bones,
        "spring_joints": spring_joints,
        "spring_colliders": spring_colliders,
        "is_vrma": is_vrma,
        "vrma_clips": vrma_clips,
        "vrma_channels": vrma_channels,
        "vrma_duration": vrma_duration,
        "vrma_target_bones": len(vrma_target_bones) if is_vrma else 0,
        "meshes": len(meshes),
        "materials": len(materials),
        "vertices": verts,
        "triangles": tris,
        "textures": textures,
        "images": images,
        "animations": animations,
        # 质量评级：空列表 = 未发现明显问题
        "quality_notes": quality_notes,
        "quality_level": quality_level,
        "extensions": sorted(ext.keys()),
        "generator": (json_doc.get("asset") or {}).get("generator"),
    }


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_one(cand: dict, workdir: str) -> dict:
    name = cand.get("name") or "cand"
    ext = ".vrm" if ".vrm" in cand["url"].lower() else (os.path.splitext(cand["url"])[1] or ".bin")
    dest = os.path.join(workdir, f"{cand['id']}{ext}")
    rec = dict(cand)
    rec["local"] = dest
    if os.path.exists(dest) and os.path.getsize(dest) > 1024:
        with open(dest, "rb") as f:
            if f.read(4) == b"glTF":
                rec["download"] = "cached"
            else:
                rec["download"] = "cached-invalid"
                os.remove(dest)
        if rec["download"] == "cached-invalid":
            rec["download"] = "refetch"
    if rec.get("download") != "cached":
        ok, info = fetch_bytes(cand["url"], dest)
        rec["download"] = info
        if not ok:
            rec["error"] = f"download failed ({info})"
            rec["valid"] = False
            return rec
    try:
        rec["size"] = os.path.getsize(dest)
        rec["sha256"] = sha256(dest)
        rec["parsed"] = parse_glb(dest)
        rec["valid"] = True
    except Exception as e:
        rec["error"] = f"parse failed: {e}"
        rec["valid"] = False
    return rec


def report(r: dict) -> None:
    print(f"\n=== {r['name']}  [valid={r.get('valid')}]  dl={r.get('download')}")
    if not r.get("valid"):
        print(f"    error: {r.get('error')}")
        return
    p, m = r["parsed"], r["parsed"]["meta"]
    print(f"    size    : {r['size']/1e6:.2f} MB")
    print(f"    sha256  : {r['sha256']}")
    print(f"    vrm_spec: {p['vrm_spec']}   generator={p['generator']}")
    print(f"    name    : {m.get('name')}")
    print(f"    authors : {m.get('authors')}")
    print(f"    version : {m.get('version')}")
    print(f"    copyright: {(m.get('copyrightInformation') or '')[:140]}")
    print(f"    license : {m.get('licenseUrl')}")
    print(f"    bones   : {p['humanoid_bones']} ({p.get('humanoid_bone_source')})   "
          f"expr: {p['expression_count']} ({p.get('expression_source')})   "
          f"spring: {p.get('spring_bones')} bones / {p.get('spring_colliders')} colliders   "
          f"meshes: {p['meshes']}   mats: {p['materials']}")
    print(f"    perm    : avatar={m.get('avatarPermission')} commercial={m.get('commercialUsage')} "
          f"credit={m.get('creditNotation')} modification={m.get('modification')} "
          f"redistribute={m.get('allowRedistribution')}")
    print(f"    exts    : {p['extensions']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--name", default="candidate")
    ap.add_argument("--out", default="/tmp/vrm_work")
    ap.add_argument("--batch")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    if args.batch:
        cands = json.load(open(args.batch))
    else:
        cands = [{"id": hashlib.sha1(args.url.encode()).hexdigest()[:12],
                  "name": args.name, "url": args.url}]

    results = []
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        for r in ex.map(lambda c: validate_one(c, args.out), cands):
            results.append(r)
            report(r)

    with open(os.path.join(args.out, "validation.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    ok = sum(1 for r in results if r.get("valid"))
    print(f"\n-> {args.out}/validation.json   VALID {ok}/{len(results)}")
    return 0 if ok else 1


# ----------------------------------------------------------------------
# Git blob 级校验 —— 比 SHA-256 更强的「字节与上游 Git 对象一致」证明
# ----------------------------------------------------------------------
def git_blob_sha256_pairs(files, tree_path):
    """用上游 git tree API 的 blob sha 校验本地文件的字节完全一致。

    Git blob hash = sha1("blob " + <字节数> + "\0" + <内容>)。
    可直接与 /git/trees/HEAD?recursive=1 返回的 sha 字段比对 —— 这是
    「与上游仓库对象完全一致」的证明，而不是「记录一个哈希」。

    返回 (ok, detail)；detail 逐条给出 path/size/sha 的比对结果。
    """
    import hashlib
    import json
    import urllib.request
    from pathlib import Path

    url = ("https://gh-proxy.com/https://api.github.com/repos/"
           + tree_path + "/git/trees/HEAD?recursive=1")
    with urllib.request.urlopen(url, timeout=120) as r:
        tree = json.load(r)
    blobs = [t for t in tree["tree"] if t.get("type") == "blob"]
    by_path = {t["path"]: t for t in blobs}
    # 本地文件通常只有文件名，而 tree 里是完整路径 —— 两套索引都要查，
    # 同名多路径时以完整路径优先。
    by_name = {}
    for t in blobs:
        by_name.setdefault(Path(t["path"]).name, t)

    ok, detail = True, []
    for f in files:
        fp = Path(f)
        try:
            data = fp.read_bytes()
        except OSError as e:
            ok = False
            detail.append({"path": str(fp), "ok": False, "error": str(e)})
            continue
        h = hashlib.sha1()
        h.update(b"blob %d\0" % len(data))
        h.update(data)
        local = h.hexdigest()
        upstream = by_path.get(str(fp)) or by_name.get(fp.name)
        want = (upstream or {}).get("sha")
        # 入库时本地文件被重命名过（如 AvatarSample_A.vrm -> avatarsample-a.vrm），
        # 按名字查不到 —— 回退到「同尺寸 + blob sha 相同」的反查。
        matched_by = "path" if upstream else ""
        if not want:
            cands = [t for t in blobs if t.get("size") == len(data)]
            for t in cands:
                if t.get("sha") == local:
                    upstream, want, matched_by = t, local, "content"
                    break
        good = bool(want) and want == local
        ok = ok and good
        detail.append({
            "path": str(fp), "ok": good, "size": len(data),
            "localGitBlobSha": local,
            "upstreamSha": want,
            "upstreamSize": (upstream or {}).get("size"),
            "matchedBy": matched_by or "none",
            "upstreamPath": (upstream or {}).get("path"),
        })
    return ok, detail


if __name__ == "__main__":
    raise SystemExit(main())
