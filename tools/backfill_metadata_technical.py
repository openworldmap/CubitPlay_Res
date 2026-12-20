#!/usr/bin/env python3
"""为 metadata-only 资产补写已实测的 technical 数据。

metadata-only 资产的文件本体不在仓内（许可不允许再分发），但我们在上游
下载后做过完整的字节级解析 —— 那些实测数字应该进入 manifest，消费端
才能在"不下载文件"的前提下评估这个资产。
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

from validate_vrm import parse_glb  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--pair", action="append", required=True,
                    metavar="SLUG=LOCAL_PATH",
                    help="资产 slug 与本地已下载文件路径（可重复）")
    args = ap.parse_args()

    root = Path(args.repo)
    for pair in args.pair:
        slug, _, local = pair.partition("=")
        mpath = root / "assets" / slug / "manifest.json"
        if not mpath.exists():
            print(f"❌ {slug}: manifest 不存在")
            continue
        m = json.loads(mpath.read_text(encoding="utf-8"))
        lp = Path(local)
        if not lp.exists():
            print(f"❌ {slug}: 本地文件不存在 {lp}")
            continue
        try:
            info = parse_glb(str(lp))
        except Exception as e:
            print(f"❌ {slug}: 解析失败 {e}")
            continue
        f = (m.get("files") or [{}])[0]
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
        if info["quality_notes"]:
            tech["qualityNotes"] = info["quality_notes"]
        else:
            tech.pop("qualityNotes", None)
        f["technical"] = tech
        if args.apply:
            mpath.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
        print(f"{'✅' if args.apply else '🔍'} {slug}: "
              f"tris={tech['triangles']:,} verts={tech['vertices']:,} "
              f"tex={tech['textures']} bones={tech['humanoidBones']} "
              f"expr={tech['expressions']} sb={tech['springBoneGroups']}/{tech['springJoints']} "
              f"[{tech['qualityLevel']}]")
        for n in tech.get("qualityNotes") or []:
            print(f"     ⚠ {n}")


if __name__ == "__main__":
    main()
