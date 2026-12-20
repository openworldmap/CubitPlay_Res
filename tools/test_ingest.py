#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
入库器变异测试 —— 断言「再分发红线」不可被绕过。

背景：
  ingest_asset.py 决定一个资产的文件本体是否进入仓库。这条红线如果失效，
  会把上游明确禁止再分发的模型直接带进本仓并对外分发 —— 属于合规事故，
  比任何技术 bug 都严重。因此这里用变异测试的方式断言：
    1. 禁止再分发的候选 -> 文件绝不落地
    2. manifest 必须标记 assetLevel=metadata-only / distributed=false
    3. 校验器必须能识别「声称 full 但文件缺失」的不一致
    4. 各种绕过手法（改 manifest、改 flags）都必须被拦住

用法: python3 tools/test_ingest.py
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"
sys.path.insert(0, str(TOOLS))

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> bool:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name}" + (f"  -- {detail}" if detail else ""))
    return cond


# ---------------------------------------------------------------------------
# 构造最小 VRM（VRM 1.0，带禁止再分发的 meta）
# ---------------------------------------------------------------------------
def make_vrm(path: Path, *, allow_redist: bool = True, modification: str = "allow") -> None:
    doc = {
        "asset": {"version": "2.0", "generator": "unit-test"},
        "extensionsUsed": ["VRMC_vrm"],
        "extensions": {
            "VRMC_vrm": {
                "specVersion": "1.0",
                "meta": {
                    "name": "UnitTestModel",
                    "authors": ["unit-tester"],
                    "avatarPermission": "everyone" if allow_redist else "onlyAuthor",
                    "commercialUsage": "personalNonProfit",
                    "modification": modification,
                    "allowRedistribution": allow_redist,
                },
                "humanoid": {"humanBones": {"hips": {"node": 0}, "head": {"node": 1}}},
                "expressions": {"preset": {"aa": {"name": "aa"}}},
            },
            "VRMC_springBone": {"springs": [{"name": "s", "joints": [{"node": 0}]}],
                               "colliders": [{"node": 0}]},
        },
        "nodes": [{"name": "hips"}, {"name": "head"}],
        "meshes": [{"name": "m", "primitives": [{"attributes": {}}]}],
        "materials": [{"name": "mat"}],
    }
    js = json.dumps(doc).encode("utf-8")
    js_pad = js + b" " * ((4 - len(js) % 4) % 4)
    bin_data = b"\x00" * 16
    total = 12 + 8 + len(js_pad) + 8 + len(bin_data)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js_pad), 0x4E4F534A))
        f.write(js_pad)
        f.write(struct.pack("<II", len(bin_data), 0x004E4942))
        f.write(bin_data)


def run_ingest(repo: Path, cands: list, *extra) -> subprocess.CompletedProcess:
    cpath = repo / "_cands.json"
    cpath.write_text(json.dumps(cands, ensure_ascii=False), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(TOOLS / "ingest_asset.py"), "--candidates", str(cpath),
         "--repo", str(repo), *extra],
        capture_output=True, text=True, cwd=str(repo))


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ingest_test_"))
    try:
        # 隔离工作副本，避免污染真实 assets/
        repo = tmp / "repo"
        shutil.copytree(REPO, repo, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", "*.pyc", "assets"))
        (repo / "assets").mkdir(exist_ok=True)

        vrm_ok = tmp / "allowed.vrm"
        vrm_bad = tmp / "blocked.vrm"
        make_vrm(vrm_ok, allow_redist=True)
        make_vrm(vrm_bad, allow_redist=False, modification="prohibited")

        # ==============================================================
        print("=== 1. 允许再分发的候选 -> 文件落地 ===")
        # ==============================================================
        cands = [{
            "slug": "unit-allowed",
            "name": "Unit Allowed",
            "localPath": str(vrm_ok),
            "fileName": "unit-allowed.vrm",
            "format": "vrm",
            "repository": "https://example.invalid/repo",
            "sourcePath": "unit.vrm",
            "license": {"spdxId": "MIT", "commercialUse": False,
                        "attributionRequired": True, "shareAlike": False,
                        "url": "https://example.invalid/LICENSE"},
            "credits": [{"role": "Author", "name": "unit-tester"}],
        }]
        r = run_ingest(repo, cands)
        check("入库命令成功", r.returncode == 0, r.stdout[-400:] + r.stderr[-400:])
        mdir = repo / "assets" / "unit-allowed"
        check("资产目录已创建", mdir.is_dir())
        mpath = mdir / "manifest.json"
        check("manifest.json 存在", mpath.is_file())
        if mpath.is_file():
            m = json.loads(mpath.read_text(encoding="utf-8"))
            check("assetLevel == full", m.get("assetLevel") == "full", str(m.get("assetLevel")))
            check("files[0].distributed == True",
                  m["files"][0].get("distributed") is True)
            check("文件本体已落地",
                  (mdir / "files" / "unit-allowed.vrm").is_file())
            check("LICENSE 存在", (mdir / "LICENSE").is_file())
            check("NOTICE.md 存在", (mdir / "NOTICE.md").is_file())
            check("README.md 存在", (mdir / "README.md").is_file())
            check("checksum 非空",
                  bool(m["files"][0].get("checksum", {}).get("value")))

        # ==============================================================
        print("\n=== 2. 禁止再分发的候选 -> 文件绝不落地 ===")
        # ==============================================================
        cands2 = [dict(cands[0], slug="unit-blocked", name="Unit Blocked",
                       localPath=str(vrm_bad), fileName="unit-blocked.vrm")]
        r = run_ingest(repo, cands2)
        check("入库命令成功", r.returncode == 0, r.stdout[-300:] + r.stderr[-300:])
        mdir2 = repo / "assets" / "unit-blocked"
        check("资产目录已创建（收录元数据）", mdir2.is_dir())
        mpath2 = mdir2 / "manifest.json"
        check("manifest.json 存在", mpath2.is_file())
        if mpath2.is_file():
            m2 = json.loads(mpath2.read_text(encoding="utf-8"))
            check("assetLevel == metadata-only",
                  m2.get("assetLevel") == "metadata-only", str(m2.get("assetLevel")))
            check("files[0].distributed == False",
                  m2["files"][0].get("distributed") is False)
            check("integrity.notVendored == True",
                  m2.get("integrity", {}).get("notVendored") is True)
            check("source.type == metadata-only",
                  m2.get("source", {}).get("type") == "metadata-only",
                  str(m2.get("source", {}).get("type")))
            check("有 notVendoredReason 说明",
                  bool(m2["files"][0].get("notVendoredReason")))
        check("❗ 文件本体未落地",
              not (mdir2 / "files" / "unit-blocked.vrm").exists(),
              "禁止再分发的资产文件被写入了仓库！")

        # ==============================================================
        print("\n=== 3. 显式 redistributable=false 的远程资产 ===")
        # ==============================================================
        cands3 = [{
            "slug": "unit-remote",
            "name": "Unit Remote",
            "format": "glb",
            "remoteUrl": "https://example.invalid/x.glb",
            "fileName": "unit-remote.glb",
            "repository": "https://example.invalid/repo",
            "sourcePath": "x.glb",
            "redistributable": False,
            "redistributionBlockReason": "上游条款限制再分发",
            "license": {"spdxId": "LicenseRef-T", "commercialUse": False,
                        "attributionRequired": True, "shareAlike": False,
                        "url": "https://example.invalid/NOTICE"},
            "credits": [{"role": "Author", "name": "unit-tester"}],
            "upstreamMetadata": {"size": 1234, "sha256": "a" * 64,
                                 "triangles": 100, "vertices": 50},
        }]
        r = run_ingest(repo, cands3)
        check("入库命令成功", r.returncode == 0, r.stdout[-300:] + r.stderr[-300:])
        mdir3 = repo / "assets" / "unit-remote"
        mpath3 = mdir3 / "manifest.json"
        check("manifest.json 存在", mpath3.is_file())
        if mpath3.is_file():
            m3 = json.loads(mpath3.read_text(encoding="utf-8"))
            check("assetLevel == metadata-only",
                  m3.get("assetLevel") == "metadata-only", str(m3.get("assetLevel")))
            check("verificationLevel == upstream-declared",
                  m3.get("integrity", {}).get("verificationLevel") == "upstream-declared",
                  str(m3.get("integrity", {}).get("verificationLevel")))
            check("checksum 使用 sha256",
                  m3["files"][0].get("checksum", {}).get("algo") == "sha256")
            check("checksum 值取自上游",
                  m3["files"][0].get("checksum", {}).get("value") == "a" * 64)
            check("source.downloadUrl 已记录",
                  m3.get("source", {}).get("downloadUrl") == "https://example.invalid/x.glb")
            check("format == glb", m3["files"][0].get("format") == "glb")
        check("❗ 远程资产文件未落地",
              not (mdir3 / "files" / "unit-remote.glb").exists())

        # ==============================================================
        print("\n=== 4. 仓库校验器接受 metadata-only 资产 ===")
        # ==============================================================
        # 把仓复制到临时处再跑校验器（需要 catalog/schemas 等）
        r = subprocess.run([sys.executable, str(TOOLS / "validate.py"),
                            "--repo", str(repo)],
                           capture_output=True, text=True, cwd=str(repo))
        out = r.stdout + r.stderr
        check("校验器通过（metadata-only 不算缺失文件）",
              r.returncode == 0, out[-800:])
        check("无 notVendored 相关错误",
              "指向的文件不存在" not in out, out[-400:])

        # ==============================================================
        print("\n=== 5. 变异：把 metadata-only 谎报成 full 应被校验器抓住 ===")
        # ==============================================================
        m4 = json.loads(mpath2.read_text(encoding="utf-8"))
        m4["assetLevel"] = "full"
        m4["files"][0]["distributed"] = True
        m4["source"]["type"] = "upstream"
        m4["integrity"]["notVendored"] = False
        mpath2.write_text(json.dumps(m4, ensure_ascii=False, indent=2), encoding="utf-8")
        r = subprocess.run([sys.executable, str(TOOLS / "validate.py"),
                            "--repo", str(repo)],
                           capture_output=True, text=True, cwd=str(repo))
        out = r.stdout + r.stderr
        check("❗ 校验器识别出「声称有文件但文件不存在」",
              r.returncode != 0 and "指向的文件不存在" in out,
              f"rc={r.returncode}; {out[-400:]}")

        # ==============================================================
        print("\n=== 6. 候选缺少 localPath / remoteUrl 应报错 ===")
        # ==============================================================
        r = run_ingest(repo, [dict(cands[0], slug="unit-empty", localPath=None,
                                   remoteUrl=None)])
        check("入库返回非零退出码", r.returncode != 0, str(r.returncode))
        check("未创建资产目录", not (repo / "assets" / "unit-empty").exists())

        # ==============================================================
        print("\n=== 7. 多文件资产：primary 与 extraFiles 不得重复登记同一字节 ===")
        # ==============================================================
        # 候选常把主文件也列进 extraFiles —— 若不去重，manifest 里会出现
        # 两条指向同一哈希的 file 条目，文件数与实际落地数对不上。
        multi = dict(cands[0])
        multi["slug"] = "unit-multi"
        multi["extraFiles"] = [{
            "id": "clip-a", "name": "clip-a.vrma",
            "localPath": str(vrm_ok),             # 与 primary 同一个文件
            "size": vrm_ok.stat().st_size,
            "sha256": hashlib.sha256(vrm_ok.read_bytes()).hexdigest(),
            "format": "vrma", "role": "animation",
        }]
        r = run_ingest(repo, [multi])
        check("多文件候选入库成功", r.returncode == 0, r.stdout[-400:] + r.stderr[-400:])
        mpath3 = repo / "assets" / "unit-multi" / "manifest.json"
        if mpath3.exists():
            m3 = json.loads(mpath3.read_text(encoding="utf-8"))
            hashes = [f["checksum"]["value"] for f in m3["files"]]
            check("同一字节只登记一次（无重复哈希）",
                  len(hashes) == len(set(hashes)),
                  f"files={len(hashes)} unique={len(set(hashes))}")
            check("primary 的 id 取自文件名而非泛名",
                  m3["files"][0]["id"] != "vrm1",
                  f"id={m3['files'][0]['id']}")
        else:
            check("多文件 manifest 已生成", False, "manifest.json 不存在")

        # ==============================================================
        print("\n=== 8. redistributable=false 显式开关 + metadata-only 多文件 ===")
        # ==============================================================
        # 许可已识别但再分发范围未明确（如「仅非商业免费使用」）的资产，
        # 不能靠 NOASSERTION 兜底 —— 需要候选显式声明不可再分发。
        blocked2 = dict(cands[0])
        blocked2["slug"] = "unit-explicit-block"
        blocked2["redistributable"] = False
        blocked2["redistributionBlockReason"] = "terms-scope-unclear"
        blocked2["license"] = dict(cands[0]["license"],
                                   spdxId="LicenseRef-Some-Custom-Terms")
        r = run_ingest(repo, [blocked2])
        check("显式不可再分发的候选入库成功", r.returncode == 0,
              r.stdout[-300:] + r.stderr[-300:])
        mp4 = repo / "assets" / "unit-explicit-block" / "manifest.json"
        if mp4.exists():
            m5 = json.loads(mp4.read_text(encoding="utf-8"))
            check("被标为 metadata-only", m5.get("assetLevel") == "metadata-only",
                  f"level={m5.get('assetLevel')}")
            check("文件未落地到磁盘",
                  not (repo / "assets" / "unit-explicit-block" / "files" /
                       blocked2.get("fileName", "x")).exists())
            check("记录了阻断原因",
                  "terms-scope-unclear" in (m5["files"][0].get("notVendoredReason") or ""),
                  str(m5["files"][0].get("notVendoredReason")))
        else:
            check("metadata-only manifest 已生成", False, "manifest.json 不存在")

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    print("=" * 60)
    print(f"通过 {PASS} / 失败 {FAIL}")
    print("=" * 60)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
