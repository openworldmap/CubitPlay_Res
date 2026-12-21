#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CubitPlay_Res 仓库校验器

用法：
    python3 tools/validate.py            # 校验当前仓
    python3 tools/validate.py --strict   # 额外要求 warnings 归零
    python3 tools/validate.py --asset deepseek-chan   # 只校验单个资产

设计约束：
  * 零第三方依赖 —— 只用 Python 标准库，保证在任何裸 Python 环境可跑
  * 退出码：0 = 通过；1 = 有 error；2 = 用法错误

检查组：
  A 结构      每个资产目录的必备文件
  B Schema    manifest.json 通过 JSON Schema 校验（内置轻量校验器）
  C 引用完整性 manifest 里引用的路径真实存在
  D 校验和    重新计算文件 checksum 并比对
  E LFS       大文件走 LFS；LFS 指针已还原为真实内容
  F 许可      SPDX 与 commercialUse / attribution 一致性
  G 目录卫生  超大普通文件、临时文件、密钥形态字符串
"""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
CATALOG_DIR = REPO_ROOT / "catalog"
SCHEMA_PATH = CATALOG_DIR / "schemas" / "asset-manifest.schema.json"

LFS_THRESHOLD = 8 * 1024 * 1024        # 超过 8MB 必须走 LFS
GIT_HARD_BLOCK = 50 * 1024 * 1024       # GitHub 单文件硬阻塞

REQUIRED_FILES = ("manifest.json", "LICENSE", "NOTICE.md", "README.md")
REQUIRED_DIRS = ("files", "preview")

SECRET_PATTERNS = [
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "GitHub token"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "OpenAI-style API key"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key id"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
    (re.compile(r"(?i)\b(password|passwd|secret|api[_-]?key)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]"), "hardcoded secret"),
]

TEXT_SUFFIXES = {".md", ".json", ".yml", ".yaml", ".txt", ".py", ".sh", ".css", ".js", ".ts"}


class Report:
    """收集并渲染校验结果。"""

    def __init__(self, strict=False):
        self.errors = []
        self.warnings = []
        self.passed = 0
        self.strict = strict
        self.groups = {}          # 组名 -> 检查项计数
        self.group_names = []     # 保持出现顺序

    def _touch(self, group):
        if group not in self.groups:
            self.groups[group] = {"ok": 0, "err": 0, "warn": 0}
            self.group_names.append(group)

    def error(self, group, msg):
        self._touch(group)
        self.groups[group]["err"] += 1
        self.errors.append((group, msg))

    def warn(self, group, msg):
        self._touch(group)
        self.groups[group]["warn"] += 1
        self.warnings.append((group, msg))

    def ok(self, group, msg):
        self._touch(group)
        self.groups[group]["ok"] += 1
        self.passed += 1

    def check(self, group, cond, ok_msg, err_msg, warn_only=False):
        if cond:
            self.ok(group, ok_msg)
            return True
        if warn_only:
            self.warn(group, err_msg)
        else:
            self.error(group, err_msg)
        return False

    def render(self):
        total = self.passed + len(self.errors) + len(self.warnings)
        lines = []
        lines.append("=" * 72)
        lines.append("CubitPlay_Res 校验报告")
        lines.append("=" * 72)
        lines.append("")
        lines.append("── 分组汇总 ──")
        for g in self.group_names:
            c = self.groups[g]
            status = "✅" if c["err"] == 0 and c["warn"] == 0 else (
                "⚠️" if c["err"] == 0 else "❌")
            lines.append("  %s %-22s  通过 %2d  失败 %2d  警告 %2d"
                         % (status, g, c["ok"], c["err"], c["warn"]))
        lines.append("")
        lines.append("  合计：通过 %d / 失败 %d / 警告 %d  （共 %d 项）"
                     % (self.passed, len(self.errors), len(self.warnings), total))
        lines.append("")
        if self.errors:
            lines.append("── ERRORS ──")
            for g, m in self.errors:
                lines.append("  [%s] %s" % (g, m))
            lines.append("")
        if self.warnings:
            lines.append("── WARNINGS ──")
            for g, m in self.warnings:
                lines.append("  [%s] %s" % (g, m))
            lines.append("")
        if not self.errors and not self.warnings:
            lines.append("  ✅ 全部检查通过，无错误无警告。")
            lines.append("")
        lines.append("=" * 72)
        return "\n".join(lines)


# ─────────────────────────── JSON Schema 轻量校验器 ───────────────────────────

def validate_json_schema(instance, schema, path="$"):
    """返回一个错误消息列表。覆盖 draft-07 的常用子集。

    支持：type / required / properties / additionalProperties / enum / pattern /
          minimum / maximum / minLength / maxLength / minItems / maxItems /
          items / uniqueItems / format(uri) / allOf / if-then-else / anyOf
    不支持：$ref（跨文件）、oneOf、not、dependentRequired —— 本仓 schema 未使用。
    """
    errs = []
    t = schema.get("type")
    if t:
        types = t if isinstance(t, list) else [t]
        if not any(_type_ok(instance, tt) for tt in types):
            errs.append("%s: 期望类型 %s，实际 %s"
                        % (path, "/".join(types), type(instance).__name__))
            return errs  # 类型不对，后面的子校验没意义

    if "enum" in schema and instance not in schema["enum"]:
        errs.append("%s: 值 %r 不在允许集合 %r" % (path, instance, schema["enum"]))

    if isinstance(instance, str):
        if "pattern" in schema:
            pat = schema["pattern"]
            try:
                if not re.search(pat, instance):
                    errs.append("%s: 不匹配正则 %s（值=%r）" % (path, pat, instance[:80]))
            except re.error as e:
                errs.append("%s: schema 正则非法 %s (%s)" % (path, pat, e))
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errs.append("%s: 长度 %d < 最小 %d" % (path, len(instance), schema["minLength"]))
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errs.append("%s: 长度 %d > 最大 %d" % (path, len(instance), schema["maxLength"]))
        if schema.get("format") == "uri" and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", instance):
            errs.append("%s: 不是合法 URI (%r)" % (path, instance[:80]))

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errs.append("%s: %s < 最小 %s" % (path, instance, schema["minimum"]))
        if "maximum" in schema and instance > schema["maximum"]:
            errs.append("%s: %s > 最大 %s" % (path, instance, schema["maximum"]))

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errs.append("%s: 元素数 %d < 最小 %d" % (path, len(instance), schema["minItems"]))
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errs.append("%s: 元素数 %d > 最大 %d" % (path, len(instance), schema["maxItems"]))
        if schema.get("uniqueItems"):
            seen = [json.dumps(x, sort_keys=True) for x in instance]
            if len(set(seen)) != len(seen):
                errs.append("%s: 存在重复元素" % path)
        if "items" in schema:
            for i, item in enumerate(instance):
                errs.extend(validate_json_schema(item, schema["items"], "%s[%d]" % (path, i)))

    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                errs.append("%s: 缺少必填字段 %r" % (path, req))
        props = schema.get("properties", {})
        for key, val in instance.items():
            if key in props:
                errs.extend(validate_json_schema(val, props[key], "%s.%s" % (path, key)))
            else:
                ap = schema.get("additionalProperties", True)
                if ap is False:
                    errs.append("%s: 不允许的额外字段 %r" % (path, key))
                elif isinstance(ap, dict):
                    errs.extend(validate_json_schema(val, ap, "%s.%s" % (path, key)))

    for sub in schema.get("allOf", []):
        errs.extend(validate_json_schema(instance, sub, path))
    if "anyOf" in schema:
        if not any(not validate_json_schema(instance, s, path) for s in schema["anyOf"]):
            errs.append("%s: 不满足 anyOf 的任一分支" % path)
    if "if" in schema:
        if not validate_json_schema(instance, schema["if"], path):
            if "then" in schema:
                errs.extend(validate_json_schema(instance, schema["then"], path))
        elif "else" in schema:
            errs.extend(validate_json_schema(instance, schema["else"], path))

    return errs


def _type_ok(v, t):
    if t == "object":
        return isinstance(v, dict)
    if t == "array":
        return isinstance(v, list)
    if t == "string":
        return isinstance(v, str)
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "boolean":
        return isinstance(v, bool)
    if t == "null":
        return v is None
    return True


# ─────────────────────────── 工具函数 ───────────────────────────

def sha_of(path, algo="md5", chunk=1024 * 1024):
    h = hashlib.new(algo)
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def is_lfs_pointer(path):
    """LFS 指针文件以 'version https://git-lfs.github.com/spec/v1' 开头。"""
    try:
        with open(path, "rb") as fh:
            head = fh.read(200)
    except OSError:
        return False
    return head.startswith(b"version https://git-lfs.github.com/spec/v1")


def looks_like_secret(text):
    for pat, label in SECRET_PATTERNS:
        if pat.search(text):
            return label
    return None


# ─────────────────────────── 校验各组 ───────────────────────────

def validate_asset(asset_dir, schema, rep):
    slug = asset_dir.name
    G = slug

    # ── A 结构 ──
    for f in REQUIRED_FILES:
        p = asset_dir / f
        if not p.is_file():
            rep.error(G + "/A", "缺少必备文件 %s" % f)
        elif p.stat().st_size == 0:
            rep.error(G + "/A", "必备文件为空: %s" % f)
    for d in REQUIRED_DIRS:
        if not (asset_dir / d).is_dir():
            rep.error(G + "/A", "缺少必备目录 %s/" % d)
    struct_errs = [e for e in rep.errors if e[0] == G + "/A"]
    if not struct_errs:
        rep.ok(G + "/A", "必备文件与目录齐备 (%s)" % ", ".join(REQUIRED_FILES))
    if rep.errors and any("缺少必备" in e[1] for e in rep.errors):
        return None

    # ── 读 manifest ──
    mpath = asset_dir / "manifest.json"
    try:
        with open(mpath, encoding="utf-8") as fh:
            manifest = json.load(fh)
    except json.JSONDecodeError as e:
        rep.error(G + "/B", "manifest.json 不是合法 JSON: %s" % e)
        return None
    except OSError as e:
        rep.error(G + "/B", "读取 manifest.json 失败: %s" % e)
        return None

    # ── B Schema ──
    schema_errs = validate_json_schema(manifest, schema)
    if schema_errs:
        for e in schema_errs:
            rep.error(G + "/B", "manifest schema: " + e)
    else:
        rep.ok(G + "/B", "manifest.json 通过 JSON Schema 校验")
    rep.ok(G + "/B", "manifest.json 解析成功")

    # ── slug 一致性 ──
    if manifest.get("slug") != slug:
        rep.error(G + "/B", "manifest.slug(%r) 与目录名(%r) 不一致"
                  % (manifest.get("slug"), slug))
    else:
        rep.ok(G + "/B", "slug 与目录名一致")

    # ── C 引用完整性 ──
    lic = manifest.get("license", {}) or {}
    att = manifest.get("attribution", {}) or {}
    src = manifest.get("source", {}) or {}

    def check_ref(rel, label, group="C", must_exist=True):
        if not rel:
            rep.error(G + "/" + group, "%s 引用为空" % label)
            return None
        target = asset_dir / rel
        # 防目录穿越
        try:
            target.resolve().relative_to(asset_dir.resolve())
        except ValueError:
            rep.error(G + "/" + group, "%s 路径越界资产目录: %s" % (label, rel))
            return None
        if not target.is_file():
            if must_exist:
                rep.error(G + "/" + group, "%s 指向的文件不存在: %s" % (label, rel))
                return None
            # distributed=false：文件本体不随仓分发，仅做路径格式与越界检查
            rep.ok(G + "/" + group, "%s 指向未落地文件（distributed=false，元数据收录）: %s"
                   % (label, rel))
            return None
        return target

    check_ref(lic.get("licenseFile"), "license.licenseFile")
    check_ref(att.get("noticeFile"), "attribution.noticeFile")

    files = manifest.get("files", []) or []
    if not files:
        rep.error(G + "/C", "files 为空，资产没有任何可消费文件")
    file_ids = set()
    resolved_files = {}
    for f in files:
        fid = f.get("id")
        if fid in file_ids:
            rep.error(G + "/C", "files[].id 重复: %r" % fid)
        file_ids.add(fid)
        # distributed=false -> 文件不随仓分发（metadata-only 资产），不要求落地
        distributed = f.get("distributed", True)
        target = check_ref(f.get("path"), "files[%s].path" % fid, must_exist=distributed)
        if target:
            resolved_files[fid] = (f, target)

    for p in manifest.get("previews", []) or []:
        check_ref(p.get("path"), "previews[].path")

    c_errs = [e for e in rep.errors if e[0] == G + "/C"]
    if not c_errs:
        rep.ok(G + "/C", "所有引用路径均存在且未越界 (%d 个文件引用)"
               % (len(resolved_files) + len(manifest.get("previews", []) or []) + 2))

    # ── D 校验和 + E LFS ──
    for fid, (f, target) in resolved_files.items():
        actual_size = target.stat().st_size
        declared_size = f.get("size")
        if declared_size != actual_size:
            rep.error(G + "/D", "files[%s] size 不符: manifest=%s 实际=%s"
                      % (fid, declared_size, actual_size))
        else:
            rep.ok(G + "/D", "files[%s] size 一致 (%d)" % (fid, actual_size))

        cs = f.get("checksum", {}) or {}
        algo = cs.get("algo")
        want = cs.get("value")
        if algo and want:
            got = sha_of(target, algo)
            if got != want:
                rep.error(G + "/D", "files[%s] checksum 不符 (%s): manifest=%s 实际=%s"
                          % (fid, algo, want, got))
            else:
                rep.ok(G + "/D", "files[%s] checksum 一致 (%s)" % (fid, algo))

        # E — LFS 判定
        declared_lfs = bool(f.get("lfs"))
        too_big = actual_size >= LFS_THRESHOLD
        if too_big and not declared_lfs:
            rep.error(G + "/E", "files[%s] 大小 %d ≥ %d 字节但 lfs=false"
                      % (fid, actual_size, LFS_THRESHOLD))
        if actual_size > GIT_HARD_BLOCK:
            rep.error(G + "/E", "files[%s] 超过 GitHub 单文件硬阻塞 %d 字节"
                      % (fid, GIT_HARD_BLOCK))
        if is_lfs_pointer(target):
            rep.error(G + "/E", "files[%s] 仍是 LFS 指针（未 checkout 还原）: %s"
                      % (fid, f.get("path")))

    d_errs = [e for e in rep.errors if e[0] == G + "/D"]
    if not d_errs:
        rep.ok(G + "/D", "全部文件 size 与 checksum 一致")
    e_errs = [e for e in rep.errors if e[0] == G + "/E"]
    if not e_errs:
        rep.ok(G + "/E", "LFS 策略与 checkout 状态正常")

    # ── F 许可 ──
    spdx = lic.get("spdxId", "") or ""
    cu = lic.get("commercialUse")
    ar = lic.get("attributionRequired")
    if "-NC" in spdx.upper():
        if cu is not False:
            rep.error(G + "/F", "SPDX %r 含 -NC 但 commercialUse 不是 false" % spdx)
        else:
            rep.ok(G + "/F", "NC 许可与 commercialUse=false 一致")
    if spdx.upper().endswith("-ND") or "-ND-" in spdx.upper():
        rep.warn(G + "/F", "ND（禁止改作）许可，改动该资产再发布有合规风险")
    if ar is True:
        credits = att.get("credits") or []
        if not credits:
            rep.error(G + "/F", "attributionRequired=true 但 credits 为空")
        elif not (att.get("attributionText") or "").strip():
            rep.error(G + "/F", "attributionRequired=true 但 attributionText 为空")
        else:
            rep.ok(G + "/F", "署名要求完整（%d 条 credits + attributionText）" % len(credits))
    if not spdx:
        rep.error(G + "/F", "缺少 SPDX 许可标识")
    elif spdx.upper() in ("UNKNOWN", "NOASSERTION"):
        rep.error(G + "/F", "许可不明（%s）的资产不得入库" % spdx)
    else:
        rep.ok(G + "/F", "SPDX 许可标识有效: %s" % spdx)

    # ── G 目录卫生 ──
    for root, dirs, names in os.walk(asset_dir):
        for name in names:
            p = Path(root) / name
            rel = p.relative_to(asset_dir)
            if name.endswith((".tmp", ".bak", ".log", ".swp")) or name.startswith("."):
                rep.error(G + "/G", "临时/隐藏文件不应入库: %s" % rel)
                continue
            if p.stat().st_size > GIT_HARD_BLOCK:
                rep.error(G + "/G", "文件超过 GitHub 硬阻塞且未走 LFS: %s" % rel)
            if p.suffix.lower() in TEXT_SUFFIXES:
                try:
                    txt = p.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                label = looks_like_secret(txt)
                if label:
                    rep.error(G + "/G", "%s 中疑似包含 %s: %s" % (rel, label, rel))

    g_errs = [e for e in rep.errors if e[0] == G + "/G"]
    if not g_errs:
        rep.ok(G + "/G", "目录卫生检查通过（无临时文件 / 无密钥 / 无超大普通文件）")

    # ── H Live2D 模型包专项 ──
    # 只对 Live2D 类资产生效；3D/VRM 资产完全不受影响。
    #   character-2d-live2d  = Cubism 容器
    #   character-2d-langcore = LangCore character pack 容器
    # 判据来自 Live2D 的**模型包**语义：主文件引用的每个文件都必须落地。
    if manifest.get("category") in ("character-2d-live2d",
                                   "character-2d-langcore"):
        validate_live2d_manifest(asset_dir, manifest, rep)

    return manifest


def validate_live2d_manifest(asset_dir, manifest, rep):
    """Live2D 资产专属检查（H 组）。

    检查项：
      H1  live2d 结构块存在且主文件登记
      H2  主文件在 files[] 中登记
      H3  主文件引用的每个文件都在 files[] 中登记（引用图闭合）
      H4  full 资产：引用文件全部落地（files/ 下真实存在）
      H5  metadata-only 资产：files/ 为空，且 missingReferences 必须为空
      H6  Cubism 代次与 moc 魔数自洽
    """
    G = asset_dir.name + "/H"
    l2d = manifest.get("live2d") or {}
    if not l2d:
        rep.error(G, "Live2D 类资产缺少 live2d 结构块")
        return

    main_file = l2d.get("mainFile")
    if not main_file:
        rep.error(G, "live2d.mainFile 为空")
        return
    rep.ok(G, "live2d 结构块存在，主文件 %s" % main_file)

    registered = set()
    for f in manifest.get("files", []) or []:
        p = f.get("path") or ""
        if p.startswith("files/"):
            registered.add(p[len("files/"):])

    # H2 主文件必须登记
    if main_file not in registered:
        rep.error(G, "主文件 %s 未在 files[] 中登记" % main_file)
    else:
        rep.ok(G, "主文件已登记")

    # H3 引用图闭合：live2d.referencedFiles 的每一项都必须在 files[] 里
    refs = l2d.get("referencedFiles") or []
    unregistered = [r for r in refs if r not in registered]
    if unregistered:
        rep.error(G, "主文件引用的 %d 个文件未在 files[] 中登记: %s"
                  % (len(unregistered), ", ".join(unregistered[:3])))
    else:
        rep.ok(G, "引用图闭合（%d 个被引用文件均已登记）" % len(refs))

    # H5a missingReferences 必须为空（上游就已缺文件时不允许入库）
    missing = l2d.get("missingReferences") or []
    if missing:
        rep.error(G, "模型包存在缺失引用: %s" % ", ".join(missing[:3]))
    else:
        rep.ok(G, "无缺失引用")

    level = manifest.get("assetLevel")

    if level == "full":
        # H4 full 资产：被引用的文件必须真的落地
        fdir = asset_dir / "files"
        absent = []
        for r in refs:
            if not (fdir / r).is_file():
                absent.append(r)
        if absent:
            rep.error(G, "full 资产的引用文件未落地: %s" % ", ".join(absent[:3]))
        else:
            rep.ok(G, "full 资产的引用文件全部落地")
        # 目录结构必须保留（Live2D 用相对路径引用）
        if any("/" in r for r in registered):
            rep.ok(G, "模型包目录结构已保留（存在子路径引用）")
        else:
            rep.warn(G, "模型包无子路径引用，确认是否确为扁平布局")
    elif level == "metadata-only":
        fdir = asset_dir / "files"
        on_disk = [p for p in fdir.rglob("*") if p.is_file()] if fdir.is_dir() else []
        if on_disk:
            rep.error(G, "metadata-only 资产不应落地模型文件: %s"
                      % ", ".join(p.name for p in on_disk[:3]))
        else:
            rep.ok(G, "metadata-only 资产未落地模型文件")

    # H7 LangCore 专属结构检查
    fmt = l2d.get("format") or "cubism"
    if fmt == "langcore":
        if l2d.get("rigSchema") != 2:
            rep.error(G, "LangCore rigSchema 应为 2，实际 %r"
                      % (l2d.get("rigSchema"),))
        else:
            rep.ok(G, "LangCore rig schema 2")
        pc = l2d.get("partCount")
        if not pc:
            rep.error(G, "LangCore partCount 为空")
        else:
            rep.ok(G, "LangCore 部件数 %d" % pc)
        dupz = l2d.get("duplicateZIndex") or []
        if dupz:
            rep.error(G, "LangCore 存在重复 zIndex: %s" % dupz[:3])
        else:
            rep.ok(G, "LangCore 无 zIndex 冲突")
        canvas = l2d.get("canvas") or []
        if len(canvas) != 2 or not all(isinstance(x, int) and x > 0
                                       for x in canvas):
            rep.error(G, "LangCore canvas 非法: %r" % (canvas,))
        else:
            rep.ok(G, "LangCore 画布 %dx%d" % tuple(canvas))
        return

    # H6 Cubism 代次与 moc 魔数自洽
    gen = l2d.get("cubismGeneration")
    moc = l2d.get("mocFile")
    if gen == 3 and moc and not moc.lower().endswith(".moc3"):
        rep.error(G, "Cubism 3 资产的 moc 应为 .moc3，实为 %s" % moc)
    if gen == 2 and moc and not moc.lower().endswith(".moc"):
        rep.error(G, "Cubism 2 资产的 moc 应为 .moc，实为 %s" % moc)
    if gen in (2, 3) and moc:
        rep.ok(G, "Cubism 代次(%s) 与 moc(%s) 一致" % (gen, moc))



def validate_asset_consistency(asset_dir, manifest, rep):
    """资产级一致性：登记的 files[] 与磁盘实际落地必须严格对应。

    这是入库器最容易出回归的地方 —— 历史上出现过两类问题：
      1. 同一字节被登记两次（primary 与 extraFiles 指向同一文件）；
      2. metadata-only 只给主文件标了 distributed=false，其余文件
         看起来像「在仓内但没落地」。

    规则：
      · 同一资产内 SHA-256 必须唯一；
      · full 资产：files[] 登记数 == files/ 目录实际文件数，且全部 distributed=true；
      · metadata-only 资产：files/ 目录必须为空，且每个文件都有
        distributed=false 与 notVendoredReason。
    """
    G = asset_dir.name + "/X"
    files = manifest.get("files") or []
    if not files:
        return

    # 1) 哈希唯一性
    hashes = [(f.get("checksum") or {}).get("value") for f in files]
    dupes = {h for h in hashes if h and hashes.count(h) > 1}
    if dupes:
        rep.error(G, "同一资产内存在重复文件哈希: %s" % ", ".join(sorted(dupes)[:3]))
        return
    rep.ok(G, "文件哈希唯一 (%d 个文件)" % len(files))

    # 2) 登记 vs 落地
    # ⚠️ 必须用**相对路径**比较，不能用 basename。
    #    VRM/GLB 资产都是平铺的单文件，basename 够用；但 Live2D 模型包
    #    必须保留子目录结构（主文件用相对路径引用同包资源），
    #    basename 会把 ``motions/x.json`` 与 ``expressions/x.json`` 混为一谈。
    fdir = asset_dir / "files"
    on_disk = set()
    if fdir.is_dir():
        for p in fdir.rglob("*"):
            if p.is_file():
                on_disk.add(p.relative_to(fdir).as_posix())
    registered = set()
    for f in files:
        pth = f.get("path") or ""
        if pth.startswith("files/"):
            registered.add(pth[len("files/"):])
    level = manifest.get("assetLevel")

    if level == "full":
        missing = registered - on_disk
        extra = on_disk - registered
        if missing:
            rep.error(G, "full 资产声称含文件但未落地: %s" % ", ".join(sorted(missing)[:3]))
        if extra:
            rep.error(G, "files/ 目录存在未登记的文件: %s" % ", ".join(sorted(extra)[:3]))
        not_dist = [f.get("id") for f in files if f.get("distributed") is not True]
        if not_dist:
            rep.error(G, "full 资产中标记为不随仓分发的文件: %s" % ", ".join(map(str, not_dist[:3])))
        if not missing and not extra and not not_dist:
            rep.ok(G, "full 资产登记与落地一致 (%d 个文件)" % len(files))
    elif level == "metadata-only":
        if on_disk:
            rep.error(G, "metadata-only 资产不应落地文件，实有: %s" % ", ".join(sorted(on_disk)[:3]))
        bad = [f.get("id") for f in files
               if f.get("distributed") is not False or not f.get("notVendoredReason")]
        if bad:
            rep.error(G, "metadata-only 资产中未标记未入库原因的文件: %s" % ", ".join(map(str, bad[:3])))
        if not on_disk and not bad:
            rep.ok(G, "metadata-only 资产未落地文件且每个文件均标注原因 (%d 个文件)" % len(files))
    else:
        rep.warn(G, "未知 assetLevel: %r" % level)


def validate_repo(rep, only=None, assets_dir=None, schema_path=None):
    assets_dir = Path(assets_dir) if assets_dir else ASSETS_DIR
    schema_path = Path(schema_path) if schema_path else SCHEMA_PATH
    if not assets_dir.is_dir():
        rep.error("A", "assets/ 目录不存在")
        return []
    if not schema_path.is_file():
        rep.error("B", "缺少 %s" % schema_path.name)
        return []
    try:
        with open(schema_path, encoding="utf-8") as fh:
            schema = json.load(fh)
    except json.JSONDecodeError as e:
        rep.error("B", "asset-manifest.schema.json 不是合法 JSON: %s" % e)
        return []

    asset_dirs = sorted(d for d in assets_dir.iterdir() if d.is_dir() and not d.name.startswith("."))
    if only:
        asset_dirs = [d for d in asset_dirs if d.name == only]
        if not asset_dirs:
            rep.error("A", "未找到资产 %r" % only)

    slugs = [d.name for d in asset_dirs]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        rep.error("A", "slug 重复: %s" % ", ".join(sorted(dupes)))

    manifests = []
    for ad in asset_dirs:
        m = validate_asset(ad, schema, rep)
        if m is not None:
            validate_asset_consistency(ad, m, rep)
            manifests.append(m)
    return manifests


def main(argv=None):
    ap = argparse.ArgumentParser(description="CubitPlay_Res 仓库校验器")
    ap.add_argument("--strict", action="store_true", help="警告也视为失败")
    ap.add_argument("--asset", help="只校验指定 slug")
    ap.add_argument("--repo",
                    help="目标仓库根目录（默认：本工具所在仓）。用于在副本/沙箱中演练。")
    args = ap.parse_args(argv)

    repo_root = Path(args.repo).resolve() if args.repo else REPO_ROOT
    assets_dir = repo_root / "assets"
    schema_path = repo_root / "catalog" / "schemas" / "asset-manifest.schema.json"

    rep = Report(strict=args.strict)
    validate_repo(rep, only=args.asset, assets_dir=assets_dir, schema_path=schema_path)
    print(rep.render())

    if rep.errors:
        return 1
    if args.strict and rep.warnings:
        print("--strict 模式下存在警告，判定为失败。\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
