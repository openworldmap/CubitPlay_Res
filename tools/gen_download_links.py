#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成 docs/DOWNLOAD-LINKS.md —— AI 拟人化 3D 模型下载清单。

单一事实源：上游 `catalog.json`（元数据）+ `SHA256SUMS`（校验和），
两者必须逐条比对通过才写入文档 —— 不一致直接报错，不产出文档。

用法:
    python3 tools/gen_download_links.py [--out docs/DOWNLOAD-LINKS.md]
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BASE = "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0"
RAW = "https://raw.githubusercontent.com/dora2114/ai-girls-3d/main"

# 角色展示名（catalog 里是日文/中文 title，统一成可读名）
DISPLAY = {
    "claude": "Claude —— 橙发大小姐",
    "grok": "Grok —— 月冠少女",
    "chatgpt": "ChatGPT —— 白龙娘",
    "gemini": "Gemini",
    "qwen": "Qwen",
    "deepseek": "DeepSeek",
}
EDITION = {"classic": "标准版", "chibi": "Q 版", "short": "小比例", "lowpoly": "低模"}

# 已知不在 ai-girls-3d 体系内的补充资产（单独一节，手工维护但必须带真实 sha256）
EXTRA = [
    {
        "name": "Claude_Toon.vrm",
        "title": "Claude_Toon (Claudesona) —— 已绑定骨骼的 VRM",
        "url": "https://raw.githubusercontent.com/SkyeShark/claudes-body/main/models/Claude_Toon.vrm",
        "bytes": 848636,
        "sha256": "883eb1d6c63c7409e1cbebb335509af346e92d046c4c9916ebc7695da4c64073",
        "fmt": "VRM 1.0",
        "note": "humanoid 22 骨骼 / 19 表情 / 10 spring joints / 6 mesh / 9 material。"
                "VRM 内嵌许可 `allowRedistribution=false` / `modification=prohibited` / "
                "`avatarPermission=onlyAuthor` → **仅供个人使用，禁止再分发**。"
                "社区二创（角色原型 Claudesona，原画 vgel，3D 建模 SkyeShark），与 Anthropic 无关。",
    },
]


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "CubitPlay_Res/1.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def parse_sums(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) == 2:
            out[parts[1].strip().lstrip("*")] = parts[0].lower()
    return out


def build(out_path: Path) -> int:
    cat = json.loads(fetch(f"{RAW}/catalog.json").decode("utf-8"))
    sums = parse_sums(fetch(f"{RAW}/SHA256SUMS").decode("utf-8"))

    # ── 交叉校验：catalog 的 sha256 必须与 SHA256SUMS 一致，且文件必须两边都有 ──
    mismatched, missing = [], []
    entries = []
    for m in cat["models"]:
        for f in m.get("files", []):
            n = f.get("name")
            if not n:
                continue
            sha = (f.get("sha256") or "").lower()
            s = sums.get(n)
            if s is None:
                missing.append(n)
                continue
            if sha and s != sha:
                mismatched.append((n, s, sha))
                continue
            entries.append({
                "id": m["id"],
                "character": m.get("character", ""),
                "edition": m.get("edition", ""),
                "title": m.get("title", ""),
                "name": n,
                "bytes": f.get("bytes"),
                "sha256": s,
                "url": f.get("url") or f"{BASE}/{n}",
                "rights": (m.get("rights") or {}).get("label", ""),
                "triangles": (m.get("mesh") or {}).get("triangles"),
                "rigged": (m.get("mesh") or {}).get("rigged"),
                "aliases": m.get("aliases") or [],
            })

    if mismatched or missing:
        print("ERROR 上游自相矛盾，拒绝生成文档：", file=__import__("sys").stderr)
        for n, a, b in mismatched:
            print(f"  MISMATCH {n}: sums={a[:16]} catalog={b[:16]}", file=__import__("sys").stderr)
        for n in missing:
            print(f"  NOT-IN-SUMS {n}", file=__import__("sys").stderr)
        return 1

    # ── 渲染 ──
    L: list[str] = []
    L.append("# AI 拟人化 3D 模型 · 下载清单")
    L.append("")
    L.append("> 本文件由 `tools/gen_download_links.py` 生成，**请勿手改**。")
    L.append(f"> 数据源：上游 `catalog.json` + `SHA256SUMS`（{RAW}/）")
    L.append(f"> 上游仓库：https://github.com/dora2114/ai-girls-3d （Release `v1.0.0`）")
    L.append(f"> 校验状态：{len(entries)} 个文件，catalog 与 SHA256SUMS **逐条一致**，无缺失、无冲突。")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## ⚠️ 使用前必读")
    L.append("")
    L.append("1. **全是社区同人二创**，与 OpenAI / Anthropic / xAI / Google / 阿里 "
             "无任何隶属或授权关系。")
    L.append("2. **许可 = 署名 · 非商业**。上游 NOTICE.md 原文：")
    L.append("")
    L.append("   > 署名 · 非商业")
    L.append("   > 请署名 ZipZipPipe，限非商业用途。未核实具体文件的再分发许可，其他使用请先询问原作者。")
    L.append("   > 本项目没有为该角色授予统一的 CC 或开源许可。涉及再上传、打包分发、付费使用"
             "或其他未明示的用途，请先向相应权利人核实。")
    L.append("")
    L.append("   → **不要二次分发、不要商用、不要上传素材站。** 个人本地使用请署名。")
    L.append("3. **全部为静态网格**：`rigged=false`、`animation_clips=0` —— "
             "**无骨骼绑定、无动画**。要做成桌宠必须自己绑定 + 转 VRM。")
    L.append("4. 保留原有 AIGC 标记（模型由 Tripo AI 生成）。")
    L.append("")
    L.append("---")
    L.append("")

    # 按角色分节
    order = ["claude", "grok", "chatgpt", "gemini", "qwen", "deepseek"]
    for ch in order:
        rows = [e for e in entries if e["character"] == ch]
        if not rows:
            continue
        L.append(f"## {DISPLAY.get(ch, ch)}")
        L.append("")
        L.append("| 版本 | 文件 | 体积 | sha256 |")
        L.append("|---|---|---:|---|")
        for e in sorted(rows, key=lambda x: (x["edition"], x["name"])):
            ed = EDITION.get(e["edition"], e["edition"])
            L.append(f"| {ed} | [{e['name']}]({e['url']}) | {e['bytes']:,} | `{e['sha256']}` |")
        L.append("")

    # 补充资产（Claudius VRM）
    L.append("## 补充：已绑定骨骼的 Claude VRM（非 ai-girls-3d 体系）")
    L.append("")
    L.append("| 文件 | 格式 | 体积 | sha256 |")
    L.append("|---|---|---:|---|")
    for e in EXTRA:
        L.append(f"| [{e['name']}]({e['url']}) | {e['fmt']} | {e['bytes']:,} | `{e['sha256']}` |")
    L.append("")
    for e in EXTRA:
        L.append(f"- **{e['title']}**：{e['note']}")
    L.append("")

    # Codex 结论
    L.append("## Codex —— ❌ 未找到")
    L.append("")
    L.append("**没有任何 Codex / OpenAI Codex 的现成 3D 模型。**")
    L.append("")
    L.append("已验证的检索范围（均无 Codex 成品）：")
    L.append("")
    L.append("- GitHub 全仓 `.vrm`/`.glb` 普查，文件名含 `codex` 的命中全部是"
             "**动画库 / 角色设定 / 运行时宿主**，不含模型文件")
    L.append(f"- `ai-girls-3d` 全 {len(cat['models'])} 个角色里**没有 Codex**"
             "（只有 Claude / Grok / ChatGPT / Gemini / Qwen / DeepSeek）")
    L.append("- Booth 多语种检索（`codex` / `OpenAI` / `コデックス` / `ChatGPT` 等）："
             "召回大量无关商品，无 Codex 角色模型")
    L.append("- `charakuru.com` / `hub.vroid.com`：Cloudflare 拦截，本环境未能枚举（**已知盲区**）")
    L.append("- `api.applaybox.com`（模之屋）：work/search 接口返回 500（**已知盲区**）")
    L.append("")
    L.append("社区实际做的形态：**2D sprite 桌宠**。见 `petdex.dev`（含 `jokebear-codexpet`）、"
             "`lokicorvus/crosspet`、`myunwang/LLMPET` 等 —— 全部是 2D，不是 3D。")
    L.append("")
    L.append("→ Codex 要做 3D，只能自己画 / 自己绑 / 转 VRM，或等社区做。")
    L.append("")
    L.append("---")
    L.append("")

    # 下载命令
    L.append("## 下载命令")
    L.append("")
    L.append("```bash")
    L.append("cd ~/Downloads && mkdir -p ai-girls-3d && cd ai-girls-3d")
    L.append("")
    L.append(f"BASE={BASE}")
    L.append("")
    L.append("# Claude（橙发大小姐）")
    L.append('wget -c "$BASE/claude-classic.glb"')
    L.append('wget -c "$BASE/claude-chibi.glb"')
    L.append("")
    L.append("# Grok（月冠少女）")
    L.append('wget -c "$BASE/grok-classic.glb"')
    L.append('wget -c "$BASE/grok-chibi.glb"')
    L.append("")
    L.append("# 已绑定骨骼的 Claude VRM（桌宠可用）")
    L.append("wget -c https://raw.githubusercontent.com/SkyeShark/claudes-body/main/models/Claude_Toon.vrm")
    L.append("")
    L.append("# 校验")
    L.append(f"curl -sL -O {RAW}/SHA256SUMS")
    L.append("sha256sum -c SHA256SUMS --ignore-missing")
    L.append("```")
    L.append("")
    L.append("> 本机 GitHub raw 实测约 1–10 KB/s，`Claude_Toon.vrm`（848 KB）建议走 "
             "`gh api` / `gh release download` 通道，或用 "
             "`https://codeload.github.com/SkyeShark/claudes-body/tar.gz/refs/heads/main` 解包。")
    L.append("")
    L.append("---")
    L.append("")

    L.append("## 署名字符串（上游要求）")
    L.append("")
    L.append("```")
    L.append("AI 拟人形象设计 by ZipZipPipe (https://www.pixiv.net/users/18604994)")
    L.append("原作《AI娘化》 https://www.pixiv.net/artworks/148186519")
    L.append("3D 改编：AI Girls 3D (https://github.com/dora2114/ai-girls-3d) · Tripo AI 生成")
    L.append("```")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 官方 2D 形象参考（不要做成 3D 声称官方）")
    L.append("")
    L.append("- Claude：橙色 12 瓣星芒吉祥物")
    L.append("- Codex：绿色终端风格")
    L.append("- Grok：黑白几何")
    L.append("")

    out_path.write_text("\n".join(L), encoding="utf-8")
    print(f"✅ 已生成 {out_path.relative_to(REPO)} "
          f"({len(entries)} 个文件条目, {len(EXTRA)} 个补充资产, sha 全部校验通过)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/DOWNLOAD-LINKS.md")
    args = ap.parse_args()
    return build(REPO / args.out)


if __name__ == "__main__":
    raise SystemExit(main())
