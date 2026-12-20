#!/usr/bin/env python3
"""
GitHub 仓库 3D/VRM 资产扫描器。

用途：在候选仓库的完整文件树中定位 3D 模型资产（.vrm/.glb/.gltf/.fbx/.obj/.pmx/.blend）
      与 2D 吉祥物 sprite/png，并输出可直接下载的 raw 链接。

可扩展性：
  * REPOS 列表与 SCAN_EXT 可独立扩充。
  * 单仓库 tree 拉取失败（超大/超时）不影响其余仓库。
  * 输出 JSON 便于后续做候选评分与去重。
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import subprocess
import sys

REPOS = [
    "crafter-station/petdex",
    "lokicorvus/crosspet",
    "myunwang/LLMPET",
    "blessonism/grok-icon-study",
    "ruiwuniu/Aivatar-Demo",
    "KebeliSamet0/clawd",
    "nonunsaram/ai-chan-sheets-kr",
    "lenxism/grok-bot-mascot-3d",
    "robzilla1738/grokbot-notch",
    "scrya-com/grokbot-animation",
    "Oxygen925/windowling",
    "bpteam/moviva-fbx-vrm",
    "desuqcafe/cc-mascot",
    "rolandal/pixel-agents-standalone",
    "saimwankhaung/shangyi-usage",
    "Andrea-Gervasoni/vibecrab",
    "nipisarev/ESP32-C6-Touch-LCD-1.47-CLAUDE",
    "2Wren/lulu-codex-pet",
    "zgc37359-lang/taiji-tuanzi",
    "fywdy/chatgpt-chibi-pets",
    "rotejin/sumikko-mascot",
    "Mel0nidas/spark-hud",
    "pvjbuilds/crab-buddy",
    "vickykenin-lang/bubblebee-kids",
    "welykai/claude-code-pet",
]

MODEL_EXT = (".vrm", ".glb", ".gltf", ".fbx", ".obj", ".pmx", ".pmd", ".blend", ".dae", ".3ds")
SPRITE_EXT = (".png", ".gif", ".webp", ".svg", ".aseprite", ".ase", ".psd")


def gh(path: str, accept="application/vnd.github+json") -> tuple[int, str]:
    cmd = ["curl", "-s", "--max-time", "45", "-H", f"Accept: {accept}", path]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout
    except Exception as e:
        return 1, str(e)


def scan(repo: str) -> dict:
    rc, body = gh(f"https://api.github.com/repos/{repo}")
    try:
        meta = json.loads(body)
    except Exception:
        return {"repo": repo, "error": "meta parse fail"}
    if "default_branch" not in meta:
        return {"repo": repo, "error": str(meta.get("message"))[:80]}
    branch = meta["default_branch"]
    rc, body = gh(f"https://api.github.com/repos/{repo}/git/trees/{branch}?recursive=1")
    try:
        tree = json.loads(body)
    except Exception:
        return {"repo": repo, "error": "tree parse fail"}
    if "tree" not in tree:
        return {"repo": repo, "error": str(tree.get("message"))[:80]}
    blobs = [x for x in tree["tree"] if x.get("type") == "blob"]
    models = [x for x in blobs if x["path"].lower().endswith(MODEL_EXT)]
    sprites = [x for x in blobs if x["path"].lower().endswith(SPRITE_EXT)]
    models.sort(key=lambda x: -(x.get("size") or 0))
    sprites.sort(key=lambda x: -(x.get("size") or 0))
    return {
        "repo": repo,
        "stars": meta.get("stargazers_count"),
        "branch": branch,
        "truncated": tree.get("truncated"),
        "blob_count": len(blobs),
        "models": [{"path": x["path"], "size": x.get("size"),
                    "url": f"https://raw.githubusercontent.com/{repo}/{branch}/" + x["path"].replace(" ", "%20")}
                   for x in models],
        "sprites": [{"path": x["path"], "size": x.get("size"),
                     "url": f"https://raw.githubusercontent.com/{repo}/{branch}/" + x["path"].replace(" ", "%20")}
                    for x in sprites[:25]],
        "total_sprite_bytes": sum(x.get("size") or 0 for x in sprites),
    }


def main() -> int:
    out_path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/repo_scan.json"
    results = []
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for r in ex.map(scan, REPOS):
            results.append(r)
            n3d = len(r.get("models", []))
            nsp = len(r.get("sprites", []))
            print(f"{r['repo']:<45} ★{str(r.get('stars')):>6}  3D={n3d:<3} 2D={nsp:<4} "
                  f"{r.get('error','')}", file=sys.stderr)
            for m in r.get("models", [])[:6]:
                print(f"      3D {(m['size'] or 0)/1e6:7.2f}MB  {m['path']}", file=sys.stderr)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n-> {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
