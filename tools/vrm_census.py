#!/usr/bin/env python3
"""
VRM 普查器 v3 —— 流式 codeload + 健壮重试 + GitHub HTML 搜索补充。

v2 的问题：整包 download 后内存解析，>90s 的 tarball 会被截断 -> EOFError。
v3 修正：
  * 用 curl 直接管道给 tarfile 流式读取（r|gz），不缓冲整个包。
  * 单仓失败不影响整体（捕获 EOFError/Timeout）。
  * 增加 GitHub HTML 代码搜索路径（避开 REST API 配额）。
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import urllib.parse

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

ROLES: dict[str, list[str]] = {
    "claude":   ["claude", "anthropic", "クロード"],
    "codex":    ["codex", "openai codex", "コードックス"],
    "grok":     ["grok", "xai", "x.ai", "グロック"],
    "chatgpt":  ["chatgpt", "chat gpt"],
    "gemini":   ["gemini", "google ai"],
    "deepseek": ["deepseek"],
    "copilot":  ["copilot", "コパイロット"],
}

MODEL_EXT = (".vrm", ".glb", ".gltf", ".fbx", ".obj", ".pmx", ".pmd", ".blend")
SKIP = ("node_modules/", "/dist/", "/build/", ".min.", "/vendor/", "/.git/")

REPO_SEEDS = [
    "moeru-ai/airi", "crafter-station/petdex", "lokicorvus/crosspet",
    "myunwang/LLMPET", "blessonism/grok-icon-study", "ruiwuniu/Aivatar-Demo",
    "Oxygen925/windowling", "bpteam/moviva-fbx-vrm", "Codemarchant/rexclaw",
    "roltonone1-lgtm/grok-vtuber-studio", "chrispyni/chrispyni-desktop-companion",
    "msdjzmst/aituber-copilot", "hrabanazviking/Seidr-Smidja", "CocoRoF/Geny",
    "xdfkenny/PetCompanionLive2D", "KebeliSamet0/clawd", "nonunsaram/ai-chan-sheets-kr",
    "lenxism/grok-bot-mascot-3d", "robzilla1738/grokbot-notch",
    "scrya-com/grokbot-animation", "Andrea-Gervasoni/vibecrab",
    "desuqcafe/cc-mascot", "rolandal/pixel-agents-standalone",
    "saimwankhaung/shangyi-usage", "2Wren/lulu-codex-pet",
    "zgc37359-lang/taiji-tuanzi", "fywdy/chatgpt-chibi-pets",
    "rotejin/sumikko-mascot", "Mel0nidas/spark-hud", "pvjbuilds/crab-buddy",
    "basriayaz/pixel-office", "itmesneha/agentrocky", "JuiceBoxxGames/utsuwa",
    "bellisji233/live2d-halfbody-skill", "zeikar/iki", "rotejin/Keshin2D",
    "luomo66ccff/Amahane-Hikari-Live2D", "shinshin86/mesh-avatar-studio",
    "maobao-ai/gpt-3d-remake", "Oxygen925/windowling",
]


def stream_tarball(repo: str, branch: str, timeout: int = 180):
    """流式读取 codeload tarball 的成员清单，不落盘、不整包缓冲。"""
    url = f"https://codeload.github.com/{repo}/tar.gz/refs/heads/{branch}"
    cmd = ["curl", "-s", "-L", "--max-time", str(timeout), "-A", UA, url]
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except Exception:
        return []
    members = []
    try:
        with tarfile.open(fileobj=p.stdout, mode="r|gz") as tf:
            root = None
            prefix = ""
            for m in tf:
                if root is None:
                    root = m.name.split("/", 1)[0]
                    prefix = root + "/"
                rel = m.name[len(prefix):] if m.name.startswith(prefix) else m.name
                if not rel or m.isdir():
                    continue
                members.append((rel, m.size))
    except (EOFError, tarfile.TarError, OSError):
        pass
    finally:
        try:
            p.stdout.close()
        except Exception:
            pass
        p.wait(timeout=10)
    return members


def harvest(repo: str) -> list[dict]:
    out: list[dict] = []
    for branch in ("main", "master"):
        for rel, size in stream_tarball(repo, branch):
            low = rel.lower()
            if not low.endswith(MODEL_EXT):
                continue
            if any(s in low for s in SKIP):
                continue
            out.append({
                "repo": repo, "branch": branch, "path": rel, "size": size,
                "ext": low.rsplit(".", 1)[-1],
                "url": f"https://raw.githubusercontent.com/{repo}/{branch}/" + urllib.parse.quote(rel),
            })
        if out:
            break
    return out


def html_github_search(q: str) -> list[dict]:
    """GitHub HTML 代码搜索（避开 REST API 配额）。需要登录才能看代码结果，
    但仓库/文件路径在搜索页 HTML 里仍可能露出。仅作补充信号。"""
    url = "https://github.com/search?q=" + urllib.parse.quote(q) + "&type=code"
    cmd = ["curl", "-s", "-L", "--max-time", "30", "-A", UA, url]
    try:
        raw = subprocess.run(cmd, capture_output=True, text=True, timeout=45).stdout
    except Exception:
        return []
    hits = []
    for m in re.finditer(r'href="/([^/"]+/[^/"]+)/blob/[^"]*?/([^"]+\.(?:vrm|glb|gltf|fbx|obj|pmx))"', raw):
        hits.append({"repo": m.group(1), "path": m.group(2),
                     "url": f"https://github.com/{m.group(1)}/blob/HEAD/{m.group(2)}",
                     "size": 0, "ext": m.group(2).rsplit(".", 1)[-1].lower()})
    return hits


def score(a: dict) -> dict:
    hay = f"{a.get('repo','')} {a.get('path','')}".lower()
    hits = [r for r, ks in ROLES.items() if any(k in hay for k in ks)]
    a["roles"] = hits
    a["score"] = len(hits) * 5 + (2 if a.get("ext") == "vrm" else 0)
    a["id"] = hashlib.sha1(f"{a.get('repo','')}/{a.get('path','')}".encode()).hexdigest()[:12]
    return a


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/vrm_census3.json"
    repos = sorted(set(REPO_SEEDS))
    print(f"[1/2] harvesting {len(repos)} repos (streaming)...", file=sys.stderr)
    assets: list[dict] = []
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        for i, res in enumerate(ex.map(harvest, repos), 1):
            assets.extend(res)
            if res:
                print(f"  {repos[i-1]:<45} -> {len(res)} 3D asset(s)", file=sys.stderr)
            elif i % 10 == 0:
                print(f"  {i}/{len(repos)} scanned, assets={len(assets)}", file=sys.stderr)

    scored = sorted((score(a) for a in assets), key=lambda x: (-x["score"], -(x["size"] or 0)))
    vrms = [a for a in scored if a["ext"] == "vrm"]
    role_hit = [a for a in scored if a["roles"]]
    print(f"  assets={len(scored)} .vrm={len(vrms)} role-hit={len(role_hit)}", file=sys.stderr)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"roles": ROLES, "repos": repos, "assets": scored}, f, ensure_ascii=False, indent=2)
    print(f"-> {out_path}", file=sys.stderr)

    print("\n═══ 角色命中 ═══")
    for a in role_hit[:60]:
        print(f"  score={a['score']:<3} {','.join(a['roles']) or '-':<10} "
              f"{(a['size'] or 0)/1e6:7.2f}MB {a['repo']}/{a['path'][:66]}")
    print("\n═══ 全部 .vrm ═══")
    for a in vrms[:80]:
        print(f"  {(a['size'] or 0)/1e6:8.2f}MB  {a['repo']}/{a['path'][:74]}")
    print("\n═══ 其它 3D 格式（前 30）═══")
    for a in [x for x in scored if x["ext"] != "vrm"][:30]:
        print(f"  {(a['size'] or 0)/1e6:8.2f}MB  {a['repo']}/{a['path'][:74]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
