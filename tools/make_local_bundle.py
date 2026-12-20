#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地模型分发包 —— 把 metadata-only 资产的文件本体收进一个独立 tarball。

为什么需要这个：
  CubitPlay_Res 主仓**不能**存上游禁止再分发的文件（这是合规红线，
  由 tools/test_ingest.py 的变异测试守着）。但使用者仍然需要拿到模型文件。

  所以这里做一个**独立分发包**：
    - 只包含用户自己下载的模型文件 + 许可原文 + 校验清单 + 使用说明
    - 不进主仓，不进 git，不对外再分发
    - 包内自带 sha256 清单，使用者解压后可直接 `sha256sum -c` 校验

用法:
    python3 tools/make_local_bundle.py --out /tmp/pkg/local_models.tar.gz \
        --file /path/a.glb --file /path/b.vrm
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# 上游许可原文（ai-girls-3d NOTICE.md 要点），随包分发以满足署名要求
NOTICE = """本分发包内的模型文件均由使用者自行从上游下载，此处仅做归档整理。

────────────────────────────────────────────────────────────
【署名要求 —— 来自上游 NOTICE.md，务必遵守】

署名 · 非商业

请署名 ZipZipPipe，限非商业用途。未核实具体文件的再分发许可，其他使用请先询问原作者。

本项目没有为该角色授予统一的 CC 或开源许可。涉及再上传、打包分发、
付费使用或其他未明示的用途，请先向相应权利人核实。

────────────────────────────────────────────────────────────
【作者与来源】

AI 拟人形象设计：ZipZipPipe
  https://www.pixiv.net/users/18604994
原作《AI娘化》：https://www.pixiv.net/artworks/148186519
3D 改编与整理：AI Girls 3D
  https://github.com/dora2114/ai-girls-3d
模型生成：Tripo AI（请保留原有 AIGC 标记）

────────────────────────────────────────────────────────────
【各文件的独立许可】

1. ai-girls-3d 系列（*.glb / *.fbx.zip）
   署名 · 非商业，禁止再分发。见上方 NOTICE 原文。

2. Claude_Toon.vrm（SkyeShark/claudes-body）
   VRM 内嵌 meta 声明：
     avatarPermission = onlyAuthor
     commercialUsage  = personalNonProfit
     creditNotation    = required
     modification     = prohibited
     allowRedistribution = false
   → 仅供个人使用，禁止再分发、禁止改造后分发。
   角色原型「Claudesona」原画作者 vgel；3D 建模与绑定 SkyeShark。
   与 Anthropic 无任何隶属或授权关系。

3. deepseek-chan-vrm1.vrm / deepseek-chan-blend1.blend
   许可：CC BY-NC-SA 4.0（署名 · 非商业 · 相同方式共享）
   角色：DeepSeek 大肥鱼（鲸鱼娘）
   署名要求：使用时请注明来源 https://github.com/openworldmap/CubitPlay_Res
   这两个文件本来就在 CubitPlay_Res 主仓里，随包一并提供仅为方便取用。

────────────────────────────────────────────────────────────
【重要提醒】

· 全部为社区同人二创作品，与 OpenAI / Anthropic / xAI / Google / 阿里
  无任何隶属或授权关系。请勿暗示官方背书。
· ai-girls-3d 系列为静态网格（rigged=false，无骨骼、无动画）。
  Claude_Toon.vrm 已绑定骨骼（22 humanoid bones / 19 expressions）。
· 请在本机使用，不要上传到素材站或再分发。
"""

README = """# 本地模型包（个人使用）

这个包把 CubitPlay_Res 收录的 AI 拟人化 3D 模型文件本体放在一起，方便你
一次性取走。

**这些文件不在 CubitPlay_Res 主仓里** —— 因为上游许可禁止再分发。主仓只收录
元数据、许可原文与上游直链（见 `catalog/index.json` 的 `assetLevel` 字段）。

## 内容

```
files/        模型文件本体
MANIFEST.json 每个文件的来源、字节数、sha256、许可
SHA256SUMS    校验清单（可直接 sha256sum -c）
NOTICE.md     许可原文与署名要求（务必阅读）
README.md     本文件
```

## 校验

```bash
sha256sum -c SHA256SUMS
```

## 下载更多

https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/
完整清单（含全部 29 个文件、逐条校验过的 sha256）：
https://github.com/openworldmap/CubitPlay_Res/blob/main/docs/DOWNLOAD-LINKS.md
"""


def sha256_of(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


# 已知的上游信息（与上游 SHA256SUMS 一致，用于填充 MANIFEST.json）
KNOWN = {
    "grok-classic.glb": {
        "url": "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/grok-classic.glb",
        "repo": "https://github.com/dora2114/ai-girls-3d",
        "character": "Grok 月冠少女（标准版）",
        "license": "署名·非商业（未核实再分发许可）",
        "rigged": False,
    },
    "claude-classic.glb": {
        "url": "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/claude-classic.glb",
        "repo": "https://github.com/dora2114/ai-girls-3d",
        "character": "Claude 橙发大小姐（标准版）",
        "license": "署名·非商业（未核实再分发许可）",
        "rigged": False,
    },
    "grok-chibi.glb": {
        "url": "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/grok-chibi.glb",
        "repo": "https://github.com/dora2114/ai-girls-3d",
        "character": "Grok 月冠少女（Q 版）",
        "license": "署名·非商业（未核实再分发许可）",
        "rigged": False,
    },
    "claude-chibi.glb": {
        "url": "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/claude-chibi.glb",
        "repo": "https://github.com/dora2114/ai-girls-3d",
        "character": "Claude 橙发大小姐（Q 版）",
        "license": "署名·非商业（未核实再分发许可）",
        "rigged": False,
    },
    "chatgpt-classic.glb": {
        "url": "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/chatgpt-classic.glb",
        "repo": "https://github.com/dora2114/ai-girls-3d",
        "character": "ChatGPT 白龙娘（标准版）",
        "license": "署名·非商业（未核实再分发许可）",
        "rigged": False,
    },
    "chatgpt-chibi.glb": {
        "url": "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/chatgpt-chibi.glb",
        "repo": "https://github.com/dora2114/ai-girls-3d",
        "character": "ChatGPT 白龙娘（Q 版）",
        "license": "署名·非商业（未核实再分发许可）",
        "rigged": False,
    },
    "deepseek-lowpoly.fbx": {
        "url": "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/deepseek-lowpoly.fbx",
        "repo": "https://github.com/dora2114/ai-girls-3d",
        "character": "DeepSeek 鲸鱼娘（低模）",
        "license": "署名·非商业（未核实再分发许可）",
        "rigged": False,
    },
    "claude-chibi.glb": {
        "url": "https://github.com/dora2114/ai-girls-3d/releases/download/v1.0.0/claude-chibi.glb",
        "repo": "https://github.com/dora2114/ai-girls-3d",
        "character": "Claude 橙发大小姐（Q 版）",
        "license": "署名·非商业（未核实再分发许可）",
        "rigged": False,
    },
    "deepseek-chan-vrm1.vrm": {
        "url": "https://github.com/openworldmap/CubitPlay_Res",
        "repo": "https://github.com/openworldmap/CubitPlay_Res",
        "character": "DeepSeek 大肥鱼（鲸鱼娘）—— 已绑定骨骼的 VRM",
        "license": "CC BY-NC-SA 4.0（署名·非商业·相同方式共享）",
        "rigged": True,
    },
    "deepseek-chan-blend1.blend": {
        "url": "https://github.com/openworldmap/CubitPlay_Res",
        "repo": "https://github.com/openworldmap/CubitPlay_Res",
        "character": "DeepSeek 大肥鱼 —— Blender 源工程",
        "license": "CC BY-NC-SA 4.0（署名·非商业·相同方式共享）",
        "rigged": True,
    },
    "Claude_Toon.vrm": {
        "url": "https://raw.githubusercontent.com/SkyeShark/claudes-body/main/models/Claude_Toon.vrm",
        "repo": "https://github.com/SkyeShark/claudes-body",
        "character": "Claude_Toon (Claudesona) —— 已绑定骨骼的 VRM",
        "license": "VRM 内嵌：onlyAuthor / personalNonProfit / modification=prohibited / allowRedistribution=false",
        "rigged": True,
    },
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="输出 tar.gz 路径")
    ap.add_argument("--file", action="append", default=[], help="要打包的文件（可重复）")
    args = ap.parse_args()

    files = [Path(f) for f in args.file]
    missing = [f for f in files if not f.is_file()]
    if missing:
        print("ERROR 找不到文件:", [str(m) for m in missing])
        return 1
    if not files:
        print("ERROR 至少要给一个 --file")
        return 1

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    entries = []
    with tempfile.TemporaryDirectory() as td:
        stage = Path(td) / "local-models"
        (stage / "files").mkdir(parents=True)
        for f in files:
            dest = stage / "files" / f.name
            shutil.copy2(f, dest)
            sha = sha256_of(dest)
            meta = KNOWN.get(f.name, {})
            entries.append({
                "name": f.name,
                "size": dest.stat().st_size,
                "sha256": sha,
                "character": meta.get("character", ""),
                "sourceUrl": meta.get("url", ""),
                "repository": meta.get("repo", ""),
                "license": meta.get("license", ""),
                "rigged": meta.get("rigged"),
            })
            print(f"  + {f.name}  {dest.stat().st_size:>12,} B  {sha[:16]}")

        (stage / "MANIFEST.json").write_text(
            json.dumps({
                "generated": "local bundle for personal use only",
                "note": "文件本体不在主仓（上游禁止再分发）；此包仅供本机使用，请勿再分发。",
                "files": entries,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        (stage / "SHA256SUMS").write_text(
            "".join(f"{e['sha256']}  files/{e['name']}\n" for e in entries),
            encoding="utf-8")
        (stage / "NOTICE.md").write_text(NOTICE, encoding="utf-8")
        (stage / "README.md").write_text(README, encoding="utf-8")

        with tarfile.open(out, "w:gz") as tf:
            for p in sorted(stage.rglob("*")):
                if p.is_file():
                    tf.add(p, arcname=p.relative_to(stage))

    print(f"✅ {out}  ({out.stat().st_size:,} B, {len(entries)} 个文件)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
