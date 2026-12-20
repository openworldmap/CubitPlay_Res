#!/usr/bin/env python3
"""用 tools/validate_vrm.py 的解析器刷新 manifest 里的 technical 数据与质量评级。

manifest 里的技术数字必须来自实际解析，而不是手工填——本工具就是防止
两者漂移（曾出现 triangles 记成 accessor 索引、springBone 只记组数不记
关节数等情况）。
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

from validate_vrm import parse_glb  # noqa: E402


def refresh(manifest_path: Path, apply: bool = False) -> dict:
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    adir = manifest_path.parent
    changed = []

    for f in m.get("files") or []:
        # 只刷新仓内实际存在的文件本体；metadata-only 的远程资产不重解析
        rel = f.get("path") or ""
        if not rel.startswith("files/"):
            continue
        fp = adir / rel
        if not fp.exists():
            changed.append(f"{f.get('id')}: 文件不存在于仓内，跳过")
            continue
        if fp.suffix.lower() not in (".vrm", ".glb", ".gltf", ".vrma"):
            changed.append(f"{f.get('id')}: {fp.suffix} 非 GLB/VRM/VRMA 容器，跳过（结构数据不适用）")
            continue
        try:
            info = parse_glb(str(fp))
        except Exception as e:
            changed.append(f"{f.get('id')}: 解析失败 {e}")
            continue

        tech = dict(f.get("technical") or {})
        tech.update({
            "triangles": info["triangles"],
            "vertices": info["vertices"],
            "meshes": info["meshes"],
            "textures": info["textures"],
            "humanoidBones": info["humanoid_bones"],
            "expressions": info["expression_count"],
            "springBoneGroups": info["spring_bones"],
            "springJoints": info["spring_joints"],
            "animations": info["animations"],
            "qualityLevel": info["quality_level"],
        })
        if info.get("is_vrma"):
            tech.update({
                "vrmaClips": len(info["vrma_clips"]),
                "vrmaChannels": info["vrma_channels"],
                "vrmaDurationSeconds": round(info["vrma_duration"], 3),
                "vrmaTargetBones": info["vrma_target_bones"],
                "assetKind": "animation",
            })
        if info["quality_notes"]:
            tech["qualityNotes"] = info["quality_notes"]
        else:
            tech.pop("qualityNotes", None)
        f["technical"] = tech

    if apply:
        manifest_path.write_text(
            json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "manifest": str(manifest_path),
        "applied": apply,
        "notes": changed,
        "files": [
            {"id": f.get("id"), "technical": f.get("technical")}
            for f in (m.get("files") or [])
        ],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(REPO), help="仓库根目录")
    ap.add_argument("--apply", action="store_true", help="实际写回（默认只预览）")
    ap.add_argument("manifests", nargs="*", help="manifest.json 路径（留空 = 全部）")
    args = ap.parse_args()

    root = Path(args.repo)
    if args.manifests:
        paths = [Path(p) for p in args.manifests]
    else:
        paths = sorted(root.glob("assets/*/manifest.json"))

    for p in paths:
        r = refresh(p, apply=args.apply)
        print(f"{'✅' if args.apply else '🔍'} {r['manifest']}")
        for n in r["notes"]:
            print("   ", n)
        for f in r["files"]:
            t = f["technical"] or {}
            print(f"    {f['id']:12s} tris={t.get('triangles', 0):>7,} "
                  f"verts={t.get('vertices', 0):>7,} tex={t.get('textures', 0):>3} "
                  f"bones={t.get('humanoidBones', 0):>3} expr={t.get('expressions', 0):>3} "
                  f"sb={t.get('springBoneGroups', 0):>3}/{t.get('springJoints', 0):>4} "
                  f"anim={t.get('animations', 0):>3} [{t.get('qualityLevel')}]")
            for n in (t.get("qualityNotes") or []):
                print(f"        ⚠ {n}")


if __name__ == "__main__":
    main()
