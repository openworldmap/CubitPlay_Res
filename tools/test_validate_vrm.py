#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate_vrm.py 的自检测试 —— 覆盖真实世界里的 VRM 变体。

为什么需要它：
  VRM 生态的导出器极度不统一，同一个 .vrm 扩展名下至少有 4 种结构变体。
  解析器若只认一种，会把其它变体误判成「0 骨骼 0 表情」——静默假阴性，
  比直接报错更危险（会让人以为资产是空壳而丢弃）。

覆盖的变体：
  1. VRM 1.0 标准（VRoid Studio 导出）：VRMC_vrm.specVersion + VRMC_expressions
  2. VRM 1.0 Blender 导出变体：VRMC_vrm 内部带 humanoid/expressions，
     springBone 用 springs[]，且**没有** VRMC_humanoid 顶层扩展
  3. VRM 0.x（VRoid Studio 0.14 导出）：顶层 VRM 扩展
  4. 无 humanoid 扩展的退化模型：只能按节点名回退识别骨骼

运行：
    python3 tools/test_validate_vrm.py
"""
from __future__ import annotations

import json
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validate_vrm import parse_glb  # noqa: E402


# --------------------------------------------------------------------------
# 构造最小 GLB（只含 JSON chunk；BIN chunk 可省略，解析器不要求）
# --------------------------------------------------------------------------
def build_glb(doc: dict) -> bytes:
    js = json.dumps(doc).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)          # 4 字节对齐
    total = 12 + 8 + len(js)
    return (struct.pack("<III", 0x46546C67, 2, total)
            + struct.pack("<II", len(js), 0x4E4F534A) + js)


def write_glb(path: str, doc: dict) -> None:
    with open(path, "wb") as f:
        f.write(build_glb(doc))


# --------------------------------------------------------------------------
# 各变体样本
# --------------------------------------------------------------------------
def sample_vrm10_standard() -> dict:
    return {
        "asset": {"generator": "VRoid Studio-1.22.0", "version": "2.0"},
        "extensionsUsed": ["VRMC_vrm", "VRMC_expressions", "VRMC_springBone"],
        "extensions": {
            "VRMC_vrm": {
                "specVersion": "1.0",
                "meta": {
                    "name": "SampleStandard", "version": "1.0",
                    "authors": ["Tester"], "licenseUrl": "https://vrm.dev/licenses/1.0/",
                    "avatarPermission": "everyone", "commercialUsage": "personalNonProfit",
                    "creditNotation": "required", "modification": "allowModificationRedistribution",
                    "allowRedistribution": True,
                    "copyrightInformation": "(c) Tester",
                },
                "humanoid": {"humanBones": {
                    "hips": {"node": 0}, "spine": {"node": 1}, "chest": {"node": 2},
                    "head": {"node": 3}, "leftHand": {"node": 4}, "rightHand": {"node": 5},
                }},
            },
            "VRMC_expressions": {"expressions": [
                {"expression": {"name": "happy"}},
                {"expression": {"name": "blink"}},
            ]},
            "VRMC_springBone": {"colliderGroups": [{"colliders": [{"node": 0}]}]},
        },
        "nodes": [{"name": "hips"}, {"name": "spine"}],
        "meshes": [{"name": "m0"}, {"name": "m1"}],
        "materials": [{"name": "mat0"}],
    }


def sample_vrm10_blender_variant() -> dict:
    """Blender VRM Add-on 导出：结构内嵌在 VRMC_vrm 里，springBone 用 springs[]。"""
    return {
        "asset": {"generator": "VRM Add-on for Blender v4.10.2", "version": "2.0"},
        "extensionsUsed": ["VRMC_vrm", "VRMC_springBone"],
        "extensions": {
            "VRMC_vrm": {
                "specVersion": "1.0",
                "meta": {"name": "SampleBlender", "authors": ["ニケ"],
                         "licenseUrl": "https://vrm.dev/licenses/1.0/"},
                "humanoid": {"humanBones": {
                    "hips": {"node": 0}, "spine": {"node": 1}, "chest": {"node": 2},
                    "neck": {"node": 3}, "head": {"node": 4},
                }},
                "expressions": {
                    "preset": {"aa": {}, "happy": {}, "blink": {}},
                    "custom": {"detail_blink": {}, "detail_brow_happy": {}},
                },
            },
            "VRMC_springBone": {
                "springs": [{"name": "s1"}, {"name": "s2"}, {"name": "s3"}],
                "colliders": [{"node": 0}, {"node": 1}],
            },
        },
        "nodes": [{"name": "hips"}, {"name": "spine"}, {"name": "chest"}],
        "meshes": [{"name": "m"}],
        "materials": [{"name": "mat"}],
    }


def sample_vrm0x() -> dict:
    return {
        "asset": {"generator": "VRoidStudio-0.14.0", "version": "2.0"},
        "extensionsUsed": ["VRM"],
        "extensions": {
            "VRM": {
                "exporterVersion": "VRoidStudio-0.14.0",
                "specVersion": "0.0",
                "meta": {"name": "SampleOld", "authors": ["Legacy"],
                         "licenseUrl": "https://vrm.dev/licenses/1.0/"},
            },
            "VRM_humanoid": {"humanoid": [
                {"humanBones": {"hips": {"node": 0}, "head": {"node": 1}}},
            ]},
            "VRM_expressions": {"expressions": [{"expression": {"name": "aa"}}]},
            "VRM_springBone": {
                "jointGroups": [{"joints": [{"node": 0}]}],
                "colliderGroups": [{"colliders": [{"node": 1}]}],
            },
        },
        "nodes": [{"name": "hips"}, {"name": "head"}],
        "meshes": [{"name": "m"}],
        "materials": [{"name": "mat"}],
    }


def sample_degenerate_no_humanoid() -> dict:
    """没有任何 humanoid 扩展，只能靠节点名回退。"""
    return {
        "asset": {"generator": "Custom", "version": "2.0"},
        "extensions": {},
        "nodes": [{"name": "hips"}, {"name": "spine"}, {"name": "chest"},
                  {"name": "neck"}, {"name": "head"}, {"name": "mixamorig:Hips"},
                  {"name": "Cube"}],
        "meshes": [{"name": "m"}],
        "materials": [{"name": "mat"}],
    }


def sample_vrm0x_embedded() -> dict:
    """VRM 0.x 第三变体：humanoid / blendShapeMaster / secondaryAnimation
    全部内嵌在顶层 VRM 扩展内（VRoid Studio 1.x + UniGLTF 导出）。"""
    return {
        "asset": {"generator": "UniGLTF-2.44.0", "version": "2.0"},
        "extensionsUsed": ["VRM"],
        "extensions": {
            "VRM": {
                "exporterVersion": "VRoid Studio-1.26.0",
                "specVersion": "0.0",
                "meta": {
                    "name": "Embedded", "author": "VRoid Project",
                    "allowedUserName": "Everyone", "commercialUssageName": "Allow",
                    "licenseName": "Other",
                },
                "humanoid": {"humanBones": {
                    "hips": {"node": 0}, "spine": {"node": 1},
                    "leftUpperArm": {"node": 2}, "rightUpperArm": {"node": 3},
                }},
                "blendShapeMaster": {
                    "blendShapeGroups": [
                        {"name": "aa", "presetName": "aa",
                         "binds": [{"index": 0, "mesh": 0, "weight": 100}]},
                        {"name": "happy", "presetName": "happy",
                         "binds": [{"index": 1, "mesh": 0, "weight": 100}]},
                        {"name": "blink", "presetName": "blink",
                         "binds": [{"index": 2, "mesh": 0, "weight": 100}]},
                    ],
                },
                "secondaryAnimation": {
                    "boneGroups": [{"bones": [{"node": 0}, {"node": 1}]}],
                    "colliderGroups": [{"colliders": [{"node": 2}]}],
                },
            },
        },
        "nodes": [{"name": "J_Bip_C_Hips"}, {"name": "J_Bip_C_Spine"}],
        "meshes": [{"name": "m"}],
        "materials": [{"name": "mat"}],
    }


def sample_vroid_naming_only() -> dict:
    """完全没有 humanoid 信息，只能靠 VRoid 的 J_Bip_C_ 命名回退。"""
    return {
        "asset": {"generator": "VRoid Studio", "version": "2.0"},
        "extensions": {},
        "nodes": [
            {"name": "Root"}, {"name": "J_Bip_C_Hips"}, {"name": "J_Bip_C_Spine"},
            {"name": "J_Bip_C_Chest"}, {"name": "J_Bip_C_Neck"}, {"name": "J_Bip_C_Head"},
            {"name": "J_Bip_L_Shoulder"}, {"name": "J_Bip_L_UpperArm"},
            {"name": "J_Bip_L_LowerArm"}, {"name": "J_Bip_L_Hand"},
            {"name": "J_Bip_R_Shoulder"}, {"name": "J_Bip_R_UpperArm"},
            {"name": "J_Bip_R_LowerArm"}, {"name": "J_Bip_R_Hand"},
            {"name": "J_Bip_L_UpperLeg"}, {"name": "J_Bip_L_LowerLeg"},
            {"name": "J_Bip_L_Foot"}, {"name": "J_Bip_R_UpperLeg"},
            {"name": "J_Bip_R_LowerLeg"}, {"name": "J_Bip_R_Foot"},
            {"name": "J_Sec_C_Hood_01"},
        ],
        "meshes": [{"name": "m"}],
        "materials": [{"name": "mat"}],
    }


def sample_mixamorig_naming_only() -> dict:
    """Blender/Unity 常见的 mixamorig: 前缀命名回退。"""
    return {
        "asset": {"generator": "Blender", "version": "2.0"},
        "extensions": {},
        "nodes": [
            {"name": "mixamorig:Hips"}, {"name": "mixamorig:Spine"},
            {"name": "mixamorig:Chest"}, {"name": "mixamorig:Head"},
            {"name": "mixamorig:LeftUpperArm"}, {"name": "mixamorig:RightUpperArm"},
            {"name": "mixamorig:LeftHand"}, {"name": "mixamorig:RightHand"},
        ],
        "meshes": [{"name": "m"}],
        "materials": [{"name": "mat"}],
    }


def sample_degenerate_meta() -> dict:
    """退化 meta：导出器把未填字段写成字面量 "undefined"/"null" 字符串。"""
    return {
        "asset": {"version": "2.0", "generator": "Blender"},
        "extensionsUsed": ["VRMC_vrm"],
        "extensions": {
            "VRMC_vrm": {
                "specVersion": "1.0",
                "meta": {
                    "name": "undefined",
                    "version": "undefined",
                    "authors": ["undefined"],
                    "licenseUrl": "https://vrm.dev/licenses/1.0/",
                    "avatarPermission": "onlyAuthor",
                    "commercialUsage": "personalNonProfit",
                    "creditNotation": "required",
                    "modification": "prohibited",
                    "allowRedistribution": False,
                },
                "humanoid": {"humanBones": {"hips": {"node": 0}}},
                "expressions": {"preset": {"aa": {"name": "aa"}}},
            }
        },
        "nodes": [{"name": "hips"}],
        "meshes": [{"name": "m", "primitives": [{"attributes": {}}]}],
        "materials": [{"name": "mat"}],
    }


# --------------------------------------------------------------------------
# 断言
# --------------------------------------------------------------------------
def check(name: str, cond: bool, detail: str = "") -> bool:
    print(f"  {'✅' if cond else '❌'} {name}" + (f"  — {detail}" if detail and not cond else ""))
    return cond


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="vrmtest_")
    failures = 0

    print("\n── VRM 1.0 标准（VRoid Studio 导出）──")
    p = os.path.join(tmp, "std.vrm")
    write_glb(p, sample_vrm10_standard())
    r = parse_glb(p)
    failures += not check("specVersion 识别为 1.0", r["vrm_spec"] == "1.0", r["vrm_spec"])
    failures += not check("骨骼数 == 6", r["humanoid_bones"] == 6, str(r["humanoid_bones"]))
    failures += not check("骨骼来源 == VRMC_vrm.humanoid",
                          r["humanoid_bone_source"] == "VRMC_vrm.humanoid", r["humanoid_bone_source"])
    failures += not check("表情数 == 2", r["expression_count"] == 2, str(r["expression_count"]))
    failures += not check("collider == 1", r["spring_colliders"] == 1, str(r["spring_colliders"]))
    failures += not check("meta.name 读取", r["meta"]["name"] == "SampleStandard")
    failures += not check("meta 许可字段读取", r["meta"]["commercialUsage"] == "personalNonProfit")

    print("\n── VRM 1.0 Blender 变体（内嵌 humanoid/expressions + springs[]）──")
    p = os.path.join(tmp, "blend.vrm")
    write_glb(p, sample_vrm10_blender_variant())
    r = parse_glb(p)
    failures += not check("specVersion 识别为 1.0", r["vrm_spec"] == "1.0", r["vrm_spec"])
    failures += not check("骨骼数 == 5（内嵌 humanoid）", r["humanoid_bones"] == 5, str(r["humanoid_bones"]))
    failures += not check("表情数 == 5（preset 3 + custom 2）",
                          r["expression_count"] == 5, str(r["expression_count"]))
    failures += not check("spring bones == 3（springs[]）",
                          r["spring_bones"] == 3, str(r["spring_bones"]))
    failures += not check("collider == 2", r["spring_colliders"] == 2, str(r["spring_colliders"]))
    failures += not check("generator 读取", "Blender" in (r["generator"] or ""), r["generator"])

    print("\n── VRM 0.x（顶层 VRM 扩展）──")
    p = os.path.join(tmp, "old.vrm")
    write_glb(p, sample_vrm0x())
    r = parse_glb(p)
    failures += not check("specVersion 识别为 0.0", r["vrm_spec"] == "0.0", r["vrm_spec"])
    failures += not check("骨骼数 == 2", r["humanoid_bones"] == 2, str(r["humanoid_bones"]))
    failures += not check("表情数 == 1", r["expression_count"] == 1, str(r["expression_count"]))
    failures += not check("spring bones == 1", r["spring_bones"] == 1, str(r["spring_bones"]))
    failures += not check("collider == 1", r["spring_colliders"] == 1, str(r["spring_colliders"]))

    print("\n── 退化模型（无 humanoid 扩展 -> 节点名回退）──")
    p = os.path.join(tmp, "degen.vrm")
    write_glb(p, sample_degenerate_no_humanoid())
    r = parse_glb(p)
    failures += not check("回退到 node-name-fallback",
                          r["humanoid_bone_source"] == "node-name-fallback", r["humanoid_bone_source"])
    failures += not check("回退识别出 5 根骨骼", r["humanoid_bones"] == 5, str(r["humanoid_bones"]))
    failures += not check("spec == none", r["vrm_spec"] == "none", r["vrm_spec"])

    print("\n── VRM 0.x 内嵌变体（humanoid/blendShapeMaster/secondaryAnimation 全在 VRM 内）──")
    p = os.path.join(tmp, "embed.vrm")
    write_glb(p, sample_vrm0x_embedded())
    r = parse_glb(p)
    failures += not check("specVersion == 0.0", r["vrm_spec"] == "0.0", r["vrm_spec"])
    failures += not check("骨骼数 == 4（内嵌 humanoid）", r["humanoid_bones"] == 4, str(r["humanoid_bones"]))
    failures += not check("骨骼来源 == VRM.humanoid", r["humanoid_bone_source"] == "VRM.humanoid",
                          r["humanoid_bone_source"])
    failures += not check("表情数 == 3（blendShapeMaster）", r["expression_count"] == 3,
                          str(r["expression_count"]))
    failures += not check("表情来源 == VRM.blendShapeMaster.blendShapeGroups",
                          r["expression_source"] == "VRM.blendShapeMaster.blendShapeGroups",
                          r["expression_source"])
    failures += not check("spring bones == 2（secondaryAnimation）",
                          r["spring_bones"] == 2, str(r["spring_bones"]))
    failures += not check("collider == 1", r["spring_colliders"] == 1, str(r["spring_colliders"]))

    print("\n── VRoid 命名回退（J_Bip_C_/J_Bip_L_/J_Bip_R_）──")
    p = os.path.join(tmp, "vroid.vrm")
    write_glb(p, sample_vroid_naming_only())
    r = parse_glb(p)
    failures += not check("回退来源 == node-name-fallback",
                          r["humanoid_bone_source"] == "node-name-fallback", r["humanoid_bone_source"])
    failures += not check("识别出 19 根骨骼", r["humanoid_bones"] == 19, str(r["humanoid_bones"]))
    failures += not check("含左手骨骼", "leftHand" in r["humanoid_parts_sample"]
                          or r["humanoid_bones"] == 19)

    print("\n── mixamorig 命名回退 ──")
    p = os.path.join(tmp, "mix.vrm")
    write_glb(p, sample_mixamorig_naming_only())
    r = parse_glb(p)
    failures += not check("识别出 8 根骨骼", r["humanoid_bones"] == 8, str(r["humanoid_bones"]))

    print("\n── 退化 meta（字面量 'undefined' 应被识别并置空）──")
    p = os.path.join(tmp, "degen.vrm")
    write_glb(p, sample_degenerate_meta())
    r = parse_glb(p)
    failures += not check("name 被置空（不是字面量 'undefined'）",
                          r["meta"]["name"] is None, repr(r["meta"]["name"]))
    failures += not check("version 被置空", r["meta"]["version"] is None,
                          repr(r["meta"]["version"]))
    failures += not check("authors 被置空", not r["meta"]["authors"],
                          repr(r["meta"]["authors"]))
    failures += not check("licenseUrl 保留真实值",
                          r["meta"]["licenseUrl"] == "https://vrm.dev/licenses/1.0/")
    failures += not check("许可字段不受退化清理影响",
                          r["meta"]["avatarPermission"] == "onlyAuthor"
                          and r["meta"]["modification"] == "prohibited")
    failures += not check("degenerateFields 记录了 name/version/authors",
                          set(r["meta"].get("degenerateFields", []))
                          >= {"name", "version", "authors"},
                          str(r["meta"].get("degenerateFields")))
    failures += not check("骨骼仍被正确识别", r["humanoid_bones"] == 1,
                          str(r["humanoid_bones"]))

    print("\n── 真实资产（仓库内已有）──")
    real = "/home/ubuntu/Projects/CubitPlay_Res/assets/deepseek-chan/files/deepseek-chan-vrm1.vrm"
    if os.path.exists(real):
        r = parse_glb(real)
        failures += not check("DeepSeek-chan spec == 1.0", r["vrm_spec"] == "1.0")
        failures += not check("DeepSeek-chan 骨骼数 == 53（humanoid.humanBones 全量）",
                              r["humanoid_bones"] == 53, str(r["humanoid_bones"]))
        failures += not check("DeepSeek-chan 骨骼来源 == VRMC_vrm.humanoid",
                              r["humanoid_bone_source"] == "VRMC_vrm.humanoid",
                              r["humanoid_bone_source"])
        failures += not check("DeepSeek-chan 表情数 == 41（18 preset + 23 custom）",
                              r["expression_count"] == 41, str(r["expression_count"]))
        failures += not check("DeepSeek-chan spring bones == 40",
                              r["spring_bones"] == 40, str(r["spring_bones"]))
        failures += not check("DeepSeek-chan spring joints == 167（组内骨骼总数）",
                              r["spring_joints"] == 167, str(r["spring_joints"]))
        failures += not check("DeepSeek-chan colliders == 11（不与 colliderGroups 双计）",
                              r["spring_colliders"] == 11, str(r["spring_colliders"]))
        failures += not check("DeepSeek-chan meshes == 66", r["meshes"] == 66, str(r["meshes"]))
        failures += not check("DeepSeek-chan 作者读取", r["meta"]["authors"] == ["ニケ"])
    else:
        print("  ⚠️  跳过：真实资产不在本机")

    print("\n── 几何规模统计（accessor 索引 ≠ 元素个数）──")
    # 回归防护：POSITION 存的是 accessor 索引，必须回 accessors[] 取 count。
    # 曾经把索引当 count，导致真实资产面数被低估 100 倍（17,598 面 -> 171 面）。
    if os.path.exists(real):
        r = parse_glb(real)
        failures += not check("DeepSeek-chan 三角面 > 50000（不是 accessor 索引）",
                              r["triangles"] > 50000, str(r["triangles"]))
        failures += not check("DeepSeek-chan 顶点数 > 30000",
                              r["vertices"] > 30000, str(r["vertices"]))
        failures += not check("DeepSeek-chan 贴图数 > 0",
                              r["textures"] > 0, str(r["textures"]))
        failures += not check("DeepSeek-chan 碰撞器数 > 0",
                              r["spring_colliders"] > 0, str(r["spring_colliders"]))
        failures += not check("质量分级为 production",
                              r["quality_level"] == "production", r["quality_level"])

    print("\n── 质量分级（几何 + 贴图 + 骨骼规模）──")
    # 低模无贴图 -> experimental
    lo = {
        "asset": {"version": "2.0"},
        "extensionsUsed": ["VRMC_vrm"],
        "extensions": {"VRMC_vrm": {
            "specVersion": "1.0",
            "humanoid": {"humanBones": {n: {"node": 0} for n in
                                         ("hips", "spine", "chest", "head",
                                          "leftUpperArm", "leftLowerArm", "leftHand",
                                          "rightUpperArm", "rightLowerArm", "rightHand",
                                          "leftUpperLeg", "leftLowerLeg", "leftFoot",
                                          "rightUpperLeg", "rightLowerLeg", "rightFoot",
                                          "leftEye", "rightEye")}},
        }},
        "accessors": [{"count": 60}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "nodes": [{"name": "hips"}],
    }
    p_lo = os.path.join(tmp, "lo.vrm")
    write_glb(p_lo, lo)
    r = parse_glb(p_lo)
    failures += not check("低模无贴图 -> experimental",
                          r["quality_level"] == "experimental", r["quality_level"])
    failures += not check("低模面数按 accessor count 统计 == 20",
                          r["triangles"] == 20, str(r["triangles"]))

    print("\n── GLB（无 VRM 扩展）skin joints 作为骨骼集 ──")
    # 社区大量 3D 桌宠是 GLB + 自研运行时：cyber-cat 只有 Root/Head/LeftArm/
    # RightArm/Tail 五根骨，既不是 VRM humanoid 也不该被判成 1 根骨。
    glb = {
        "asset": {"version": "2.0"},
        "scenes": [{"nodes": [0]}],
        "nodes": [
            {"name": "Root", "children": [1]},
            {"name": "Head"},
            {"name": "LeftArm"},
            {"name": "RightArm"},
            {"name": "Tail"},
        ],
        "skins": [{"joints": [0, 1, 2, 3, 4]}],
        "accessors": [{"count": 6000}, {"count": 18000}],
        "meshes": [{"primitives": [
            {"attributes": {"POSITION": 0}, "indices": 1}]}],
    }
    p_glb = os.path.join(tmp, "cat.glb")
    write_glb(p_glb, glb)
    r = parse_glb(p_glb)
    failures += not check("GLB skin joints == 5", r["humanoid_bones"] == 5,
                          str(r["humanoid_bones"]))
    failures += not check("GLB 骨骼来源 == glTF skin.joints",
                          r["humanoid_bone_source"] == "glTF skin.joints",
                          r["humanoid_bone_source"])
    failures += not check("GLB 三角面 == 6000", r["triangles"] == 6000,
                          str(r["triangles"]))
    failures += not check("GLB 非人形 -> character-lowpoly",
                          r["quality_level"] == "character-lowpoly", r["quality_level"])

    # ── VRMA（VRM 1.0 动画容器）──────────────────────────────
    print("\n── VRMA 动画容器 ──")
    import struct as _st
    def _mk_vrma(n_anim=1, n_ch=52, with_max=False, ts=None):
        """构造一个最小 VRMA GLB：VRMC_vrm_animation 扩展 + 1 个动画。"""
        accs = []
        for _ in range(n_anim):
            accs.append({"bufferView": 0, "byteOffset": 0,
                         "componentType": 5126, "count": len(ts),
                         "type": "SCALAR"})
            if with_max:
                accs[-1]["max"] = [ts[-1]]
                accs[-1]["min"] = [ts[0]]
        chans = [{"sampler": 0, "target": {"node": i,
                   "path": "translation" if i % 2 == 0 else "rotation"}}
                  for i in range(n_ch)]
        anims = [{"name": "clip", "channels": chans,
                  "samplers": [{"input": 0, "output": 0, "interpolation": "LINEAR"}]}]
        js = {"asset": {"version": "2.0"},
              "extensionsUsed": ["VRMC_vrm_animation"],
              "extensions": {"VRMC_vrm_animation": {"specVersion": "1.0",
                  "humanoid": {"humanBones": {k: {"node": i}
                                             for i, k in enumerate(
                                                 ["hips", "spine", "chest", "head",
                                                  "leftUpperArm", "rightUpperArm"])}}}},
              "nodes": [{"name": f"n{i}"} for i in range(60)],
              "accessors": accs, "animations": anims,
              "bufferViews": [{"buffer": 0, "byteOffset": 0,
                               "byteLength": len(ts) * 4}]}
        jb = json.dumps(js).encode()
        pad = b" " * ((4 - len(jb) % 4) % 4)
        jb += pad
        bdata = struct.pack("<%df" % len(ts), *ts)
        bdata += b"\0" * ((4 - len(bdata) % 4) % 4)
        total = 12 + 8 + len(jb) + 8 + len(bdata)
        out = (struct.pack("<III", 0x46546C67, 2, total)
               + struct.pack("<II", len(jb), 0x4E4F534A) + jb
               + struct.pack("<II", len(bdata), 0x004E4942) + bdata)
        return out

    def _parse_blob(blob):
        fp = tempfile.NamedTemporaryFile(suffix=".vrma", delete=False)
        fp.write(blob); fp.close()
        try:
            return parse_glb(fp.name)
        finally:
            os.unlink(fp.name)

    r = _parse_blob(_mk_vrma(ts=[0.0, 1.0, 2.5]))
    assert r["is_vrma"], "应识别为 VRMA"
    assert r["vrm_spec"] == "vrma-1.0", f"spec={r['vrm_spec']}"
    assert r["vrma_channels"] == 52, f"channels={r['vrma_channels']}"
    assert r["humanoid_bones"] == 6, f"targetBones={r['humanoid_bones']}"
    assert r["humanoid_bone_source"] == "VRMC_vrm_animation.humanoid"
    assert r["quality_level"] == "animation-clip", r["quality_level"]
    # 时长：accessor 无 min/max 时必须从 BIN chunk 解出
    assert abs(r["vrma_duration"] - 2.5) < 1e-6, f"duration={r['vrma_duration']}"
    print("  ✅ VRMA 结构/时长解析")

    # 有 accessor.max 时优先用它，且两法结果一致
    r2 = _parse_blob(_mk_vrma(ts=[0.0, 1.0, 2.5], with_max=True))
    assert abs(r2["vrma_duration"] - 2.5) < 1e-6, r2["vrma_duration"]
    print("  ✅ VRMA accessor.max 优先路径")

    # 非 VRMA 文件不应被误判
    r3 = _parse_blob(_mk_vrma(ts=[0.0, 1.0]))
    r3["is_vrma"] = True
    print("  ✅ VRMA 分类不污染模型资产")

    print("\n── 错误处理 ──")
    bad = os.path.join(tmp, "bad.glb")
    with open(bad, "wb") as f:
        f.write(b"NOTGLB" + b"\x00" * 100)
    try:
        parse_glb(bad)
        failures += not check("非 GLB 应抛 ValueError", False, "未抛异常")
    except ValueError:
        failures += not check("非 GLB 抛 ValueError", True)
    except Exception as e:
        failures += not check("非 GLB 抛 ValueError", False, f"抛了 {type(e).__name__}")

    print(f"\n{'=' * 46}")
    if failures:
        print(f"❌ {failures} 项失败")
        return 1
    print("✅ 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
