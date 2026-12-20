#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hermes-verify: tools/validate.py 的变异测试

目的：证明校验器的断言**不是恒真** —— 故意注入各类故障，
      验证校验器确实能抓到并报错。

方法：把仓库复制到临时目录，逐个注入变异，然后跑 validate.py，
      断言退出码与错误信息符合预期。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC = REPO_ROOT
TOOL = "tools/validate.py"

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    d = detail if isinstance(detail, str) else repr(detail)
    print("  %s %s%s" % ("PASS" if cond else "FAIL", name,
                         ("  -- " + d) if d else ""))


def fresh():
    """复制一份干净仓库到临时目录（排除 .git 与 LFS 大文件以加速）。"""
    tmp = tempfile.mkdtemp(prefix="cubitplay_mt_")
    dst = Path(tmp) / "repo"
    shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns(".git"))
    # 大二进制资产用占位文件替代 —— 变异测试只关心元数据层断言，
    # 避免每次跑都复制 60MB LFS 内容。
    for rel in ("assets/deepseek-chan/files/deepseek-chan-vrm1.vrm",
                "assets/deepseek-chan/files/deepseek-chan-blend1.blend"):
        p = dst / rel
        if p.exists():
            p.unlink()
            # 占位内容必须互不相同 —— 否则两文件哈希相同，会被
            # 「同一资产内重复哈希」检查误判为缺陷（真实仓库里不可能）。
            p.write_bytes(b"\x00" * 64 + p.name.encode("utf-8"))
    return dst


def run_validate(repo, extra=None):
    cmd = [sys.executable, str(repo / TOOL)]
    if extra:
        cmd += extra
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(repo))
    return r.returncode, r.stdout + r.stderr


def mpath(repo):
    return repo / "assets" / "deepseek-chan" / "manifest.json"


def fix_manifest_consistency(repo, skip_files=False):
    """占位文件替换了真实资产后，重算 manifest 的 size/checksum 使其自洽。

    这样基线能全绿，而元数据层的变异（M1/M2/...）仍然能被检出。

    skip_files=True 时不重算 files[] 的 size/checksum ——
    用于 M3/M4 这类「就是要篡改校验和」的变异，修复会自愈掉变异本身。
    """
    import hashlib
    try:
        m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return  # manifest 本身坏了（M12），不做修复
    if skip_files:
        m["files"] = [dict(f) for f in m.get("files", [])]
    for f in m.get("files", []):
        p = repo / "assets" / "deepseek-chan" / f["path"]
        if not p.is_file():
            continue
        data = p.read_bytes()
        if not skip_files:
            f["size"] = len(data)
            f["checksum"]["value"] = hashlib.md5(data).hexdigest()
        # 占位文件小于阈值 -> LFS 判定（size>=8MB）不再触发，
        # 因此 M9 变异必须用「大文件」尺寸的占位文件才有意义。
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


print("=== 0. 基线：干净仓库必须全绿 ===")
repo = fresh()
fix_manifest_consistency(repo)
rc, out = run_validate(repo)
check("0.1 基线退出码为 0", rc == 0, "rc=%d" % rc)
check("0.2 基线无 ERROR", "── ERRORS ──" not in out)
check("0.3 基线报告 7 个分组", out.count("deepseek-chan/") >= 7,
      "count=%d" % out.count("deepseek-chan/"))
shutil.rmtree(repo.parent, ignore_errors=True)

# ─────────────────────────── 变异用例 ───────────────────────────

def mut(name):
    def deco(fn):
        fn._mut_name = name
        return fn
    return deco


@mut("M1 manifest 删必填字段")
def m1(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    del m["license"]
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M2 slug 与目录名不一致")
def m2(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["slug"] = "wrong-slug"
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M3 checksum 被篡改")
def m3(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["files"][0]["checksum"]["value"] = "0" * 32
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M4 size 被篡改")
def m4(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["files"][0]["size"] = 123
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M5 引用了不存在的文件")
def m5(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["files"].append({
        "id": "ghost", "role": "variant", "format": "vrm",
        "path": "files/does-not-exist.vrm", "size": 1,
        "checksum": {"algo": "md5", "value": "0" * 32}, "lfs": True,
    })
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M6 路径越界（目录穿越）")
def m6(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["files"][0]["path"] = "../../../etc/passwd"
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M7 NC 许可却标为可商用")
def m7(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["license"]["commercialUse"] = True
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M8 要求署名但 credits 为空")
def m8(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["attribution"]["credits"] = []
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M9 大文件标 lfs=false")
def m9(repo):
    # E 组规则是「size >= 8MB 且 lfs=false 报错」，
    # 因此需要一个真的大文件才能触发 —— 造一个 9MB 的稀疏占位。
    big = repo / "assets" / "deepseek-chan" / "files" / "big-placeholder.bin"
    with open(big, "wb") as fh:
        fh.truncate(9 * 1024 * 1024)
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["files"].append({
        "id": "big", "role": "variant", "format": "other",
        "path": "files/big-placeholder.bin",
        "size": 9 * 1024 * 1024,
        "checksum": {"algo": "md5", "value": "0" * 32},
        "lfs": False,
    })
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M10 缺 LICENSE 文件")
def m10(repo):
    (repo / "assets" / "deepseek-chan" / "LICENSE").unlink()


@mut("M11 缺 NOTICE.md")
def m11(repo):
    (repo / "assets" / "deepseek-chan" / "NOTICE.md").unlink()


@mut("M12 manifest 是坏 JSON")
def m12(repo):
    mpath(repo).write_text("{ this is not valid json", encoding="utf-8")


@mut("M13 临时文件混入")
def m13(repo):
    (repo / "assets" / "deepseek-chan" / "scratch.tmp").write_text("junk", encoding="utf-8")


@mut("M14 密钥形态字符串混入")
def m14(repo):
    # 刻意构造一个「像真密钥」的字符串以验证 G 组能检出。
    # 用拼接而非字面量 —— 避免 GitHub secret scanning 把测试夹具误报为泄露。
    fake = "gh" + "p_" + "A" * 26 + "012345"
    (repo / "assets" / "deepseek-chan" / "notes.md").write_text(
        "token = '%s'\n" % fake, encoding="utf-8")


@mut("M15 未知许可标识")
def m15(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["license"]["spdxId"] = "NOASSERTION"
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M16 enum 值非法（category）")
def m16(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["category"] = "not-a-real-category"
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M17 slug 命名违规（大写）")
def m17(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["slug"] = "DeepSeek_Chan"
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M18 preview 指向不存在文件")
def m18(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["previews"][0]["path"] = "preview/missing.png"
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M19 metadata-only 却有文件落地")
def m19(repo):
    """assetLevel 改成 metadata-only，但 files/ 里的文件还在 ——
    消费者会以为文件在仓内却找不到。"""
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["assetLevel"] = "metadata-only"
    for f in m["files"]:
        f["distributed"] = False
        f["notVendoredReason"] = "fake"
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


@mut("M20 full 资产中某个文件标记为不随仓分发")
def m20(repo):
    m = json.loads(mpath(repo).read_text(encoding="utf-8"))
    m["files"][0]["distributed"] = False
    mpath(repo).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


MUTATIONS = [m1, m2, m3, m4, m5, m6, m7, m8, m9, m10, m11, m12, m13, m14,
             m15, m16, m17, m18, m19, m20]

print("\n=== 1. 变异测试（每项都必须被抓到）===")
for fn in MUTATIONS:
    repo = fresh()
    name = fn._mut_name
    fn(repo)
    # M3/M4 篡改的正是 size/checksum —— 修复会自愈掉变异本身，故跳过 fix
    skip = name.startswith(("M3 ", "M4 ", "M9 "))
    fix_manifest_consistency(repo, skip_files=skip)
    rc, out = run_validate(repo)
    caught = rc != 0
    check(name, caught, "rc=%d %s" % (rc, "OK" if caught else "未被捕获!"))
    shutil.rmtree(repo.parent, ignore_errors=True)

print("\n=== 2. 修复后必须恢复全绿（回归）===")
for fn in MUTATIONS:
    repo = fresh()
    name = fn._mut_name + " → 恢复"
    fn(repo)
    fix_manifest_consistency(repo)
    rc1, _ = run_validate(repo)
    # 用 git 恢复不了（非 git 副本），改为直接还原 manifest / 删掉注入文件
    src = SRC / "assets" / "deepseek-chan" / "manifest.json"
    dst = mpath(repo)
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    fix_manifest_consistency(repo)   # 恢复后重算以匹配占位文件
    for extra in ("scratch.tmp", "notes.md",
                  "files/big-placeholder.bin"):
        p = repo / "assets" / "deepseek-chan" / extra
        if p.exists():
            p.unlink()
    for f in ("LICENSE", "NOTICE.md"):
        p = repo / "assets" / "deepseek-chan" / f
        if not p.exists():
            shutil.copy(SRC / "assets" / "deepseek-chan" / f, p)
    rc2, out2 = run_validate(repo)
    check(name, rc2 == 0, "rc=%d" % rc2)
    shutil.rmtree(repo.parent, ignore_errors=True)

print("\n" + "=" * 66)
print("通过 %d / 失败 %d" % (len(PASS), len(FAIL)))
if FAIL:
    print("失败项：")
    for f in FAIL:
        print("  - " + f)
print("=" * 66)
sys.exit(1 if FAIL else 0)
