#!/usr/bin/env python3
"""
深挖候选仓的完整资产清单（codeload 流式，不受 API 配额限制）。
目标仓来自 GitHub search 的人工筛选结果。
"""
import concurrent.futures as cf
import hashlib
import json
import re
import subprocess
import sys
import tarfile

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

MODEL_EXT = (".vrm", ".glb", ".gltf", ".fbx", ".obj", ".pmx", ".pmd", ".blend", ".vrma")
SKIP = ("node_modules/", "/dist/", "/build/", ".min.", "/vendor/")

REPOS = [
    "tegnike/deepseek-chan-vrm",      # 上次成功的 DeepSeek-chan 源仓（对照组）
    "yw0nam/YUI",                      # AI agent companion -> VRM
    "rehan-remade/open-annie",
    "apoorvdarshan/scowld",
    "Moonweave-AI/virea",
    "Lee-unhn/AutoVtuber",
    "pixiv/ChatVRM", "zoan37/ChatVRM",
    "vrm-c/UniVRM", "pixiv/three-vrm",
    "Kirakun0328/text-to-vrma",
    "hinzka/52blendshapes-for-VRoid-face",
]


def stream(repo, branch, timeout=180):
    url = f"https://codeload.github.com/{repo}/tar.gz/refs/heads/{branch}"
    cmd = ["curl", "-s", "-L", "--max-time", str(timeout), "-A", UA, url]
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except Exception:
        return []
    members = []
    try:
        with tarfile.open(fileobj=p.stdout, mode="r|gz") as tf:
            root, prefix = None, ""
            for m in tf:
                if root is None:
                    root = m.name.split("/", 1)[0]
                    prefix = root + "/"
                rel = m.name[len(prefix):] if m.name.startswith(prefix) else m.name
                if not rel or m.isdir():
                    continue
                members.append((rel, m.size))
    except Exception:
        pass
    finally:
        try:
            p.stdout.close()
        except Exception:
            pass
        try:
            p.wait(timeout=10)
        except Exception:
            pass
    return members


def harvest(repo):
    for branch in ("main", "master"):
        mem = stream(repo, branch)
        if mem:
            return repo, branch, mem
    return repo, "", []


def main():
    out = {}
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        for repo, branch, mem in ex.map(harvest, REPOS):
            models = [(r, s) for r, s in mem if r.lower().endswith(MODEL_EXT)
                      and not any(k in r.lower() for k in SKIP)]
            imgs = [(r, s) for r, s in mem if r.lower().endswith((".png", ".jpg", ".webp", ".gif", ".svg"))
                    and not any(k in r.lower() for k in SKIP)]
            print(f"\n=== {repo} [{branch}] members={len(mem)} 3D={len(models)} img={len(imgs)}")
            for r, s in sorted(models, key=lambda x: -x[1])[:25]:
                print(f"   3D {(s or 0)/1e6:8.2f}MB  {r}")
            for r, s in sorted(imgs, key=lambda x: -x[1])[:6]:
                print(f"   IMG {(s or 0)/1e6:8.2f}MB  {r}")
            out[repo] = {"branch": branch,
                         "models": [{"path": r, "size": s,
                                     "url": f"https://raw.githubusercontent.com/{repo}/{branch}/" + r.replace(" ", "%20")}
                                    for r, s in models],
                         "members": len(mem)}
    with open("/tmp/deep_repos.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("\n-> /tmp/deep_repos.json")


if __name__ == "__main__":
    main()
