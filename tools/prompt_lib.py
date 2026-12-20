#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CubitPlay_Res 提示词库（Prompt Library）

用途
----
把 ``prompts/`` 下每条公开可核验的提示词条目加载、检索、参数化渲染，
供内容/游戏美术管线直接取用。

用法
----
    python3 tools/prompt_lib.py list
    python3 tools/prompt_lib.py show astra-retro-rpg-voxel-bonfire
    python3 tools/prompt_lib.py render astra-isometric-fantasy-game-scene \
        --set artStyle=hand-painted --set renderer="WebGPU + Three.js"
    python3 tools/prompt_lib.py search --tag astra --granularity full-scene
    python3 tools/prompt_lib.py verify          # 校验全部条目

设计约束（与 tools/validate.py 同源）
-------------------------------------
  * 零第三方依赖 —— 只用 Python 标准库
  * 退出码：0 = 通过；1 = 有 error；2 = 用法错误
  * **原文与增强版严格分离**：``sourceText`` 逐字保留，``enhancedText`` 是本地
    参数化产物，渲染时默认输出增强版但同时给出原文对照，绝不静默覆盖
  * 模板参数用 ``{name}`` 占位，未提供的参数回落 ``params[name].default``；
    渲染结果里未解析的占位符视为错误（防止静默产出半成品提示词）

扩展点
------
  * 新增条目：放一个目录，写 ``prompt.json``（schema 见
    ``catalog/schemas/prompt.schema.json``），无需改动本文件
  * 新增渲染目标：继承 :class:`PromptRenderer` 或注册自定义 renderer
  * 新增检索维度：在 :func:`search` 的 ``_match`` 里加规则即可
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROMPTS_DIR = REPO_ROOT / "prompts"
SCHEMA_PATH = REPO_ROOT / "catalog" / "schemas" / "prompt.schema.json"

SCHEMA_VERSION = "1.0"

#: 允许的 granularity（与 prompt.schema.json 保持一致）
GRANULARITIES = ("full-scene", "partial-subject", "style-and-look", "pipeline-refine")

#: 占位符名（Python 风格的标识符，允许点号做层级）
PARAM_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _strip_trailing_stop(value: str) -> str:
    """去掉参数默认值尾部的句点/感叹号。

    模板里通常写成 ``... {param}.`` ，若默认值本身以 ``.`` 结尾会拼出
    ``..``。这里统一裁掉一个尾部句点，避免生成畸形提示词。
    """
    return value[:-1].rstrip() if value.endswith(".") else value


class PromptLibError(RuntimeError):
    """提示词库层面的可预期错误。"""


# --------------------------------------------------------------------------
# 载入
# --------------------------------------------------------------------------
def _iter_prompt_files(prompts_dir: Path = None):
    base = Path(prompts_dir) if prompts_dir else PROMPTS_DIR
    if not base.is_dir():
        return
    for p in sorted(base.iterdir()):
        if p.is_dir():
            f = p / "prompt.json"
            if f.is_file():
                yield f


def load_prompts(prompts_dir: Path = None) -> list[dict]:
    """加载全部提示词条目，按 id 稳定排序。"""
    out = []
    for f in _iter_prompt_files(prompts_dir):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise PromptLibError(f"{f} 不是合法 JSON：{e}") from e
        data["_path"] = str(f.relative_to(REPO_ROOT)) if f.is_relative_to(REPO_ROOT) else str(f)
        out.append(data)
    out.sort(key=lambda d: d.get("id", ""))
    return out


def get_prompt(prompt_id: str, prompts_dir: Path = None) -> dict:
    for d in load_prompts(prompts_dir):
        if d.get("id") == prompt_id:
            return d
    raise PromptLibError(f"未找到提示词条目：{prompt_id}")


# --------------------------------------------------------------------------
# 渲染
# --------------------------------------------------------------------------
#: 原文分节标题形如 "### 2. Scene Geometry ..."，用于按节抽取
SECTION_RE = re.compile(r"^###\s+(\d+)\.\s*(.+)$", re.M)


def extract_section(source_text: str, number) -> str:
    """从原文按 ``### N.`` 标题抽取第 N 节正文（含标题行）。

    用于让参数化模板能引用原文的某一段，而不是留一句人话占位。
    找不到时抛错，避免产出半成品提示词。
    """
    matches = list(SECTION_RE.finditer(source_text))
    for i, m in enumerate(matches):
        if str(m.group(1)) != str(number):
            continue
        end = matches[i + 1].start() if i + 1 < len(matches) else len(source_text)
        # 去掉标题行本身：调用方模板通常已自带 '### N. ...' 标题
        body = source_text[m.end():end].lstrip("\n").rstrip()
        return body
    raise PromptLibError(
        f"原文里找不到第 {number} 节（标题形如 '### {number}. ...'）；"
        f"现有节号：{[m.group(1) for m in matches]}"
    )


class PromptRenderer:
    """按 ``template.params`` 渲染参数化提示词。

    参数来源优先级：显式 ``overrides`` > ``params[name].default``。
    未提供默认值的占位符会抛错，避免静默产出半成品。
    """

    def __init__(self, prompt: dict):
        self.prompt = prompt
        tpl = prompt.get("template")
        if not tpl:
            raise PromptLibError(f"{prompt.get('id')} 没有 template，无法渲染")
        self.template = tpl["template"]
        self.params = tpl.get("params") or {}

    def available_params(self) -> list[str]:
        return sorted(self.params)

    def resolve(self, overrides: dict = None) -> dict:
        overrides = overrides or {}
        resolved = {}
        for name in self.params:
            if name in overrides:
                resolved[name] = str(overrides[name])
            elif "section" in self.params[name]:
                resolved[name] = extract_section(
                    self.prompt.get("sourceText", {}).get("text", ""),
                    self.params[name]["section"])
            elif "default" in self.params[name]:
                resolved[name] = _strip_trailing_stop(str(self.params[name]["default"]))
            else:
                raise PromptLibError(
                    f"{self.prompt.get('id')} 参数 {name!r} 无默认值，"
                    f"请显式提供 --set {name}=..."
                )
        unknown = set(overrides) - set(self.params)
        if unknown:
            raise PromptLibError(
                f"{self.prompt.get('id')} 未知参数：{sorted(unknown)}；"
                f"可用参数：{self.available_params()}"
            )
        return resolved

    def render(self, overrides: dict = None, use_enhanced: bool = True) -> str:
        resolved = self.resolve(overrides)
        text = self.template
        for name, value in resolved.items():
            text = text.replace("{" + name + "}", value)
        leftover = PARAM_RE.findall(text)
        if leftover:
            raise PromptLibError(
                f"{self.prompt.get('id')} 渲染后仍有未解析占位符：{sorted(set(leftover))}"
            )
        if use_enhanced and self.prompt.get("enhancedText"):
            # 增强版是叠加说明，不替换原文；两者都要给使用者看。
            return (
                text
                + "\n\n---\n\n[enhancedText · 本地参数化增强，附在原文之后]\n\n"
                + self.prompt["enhancedText"]["text"]
            )
        return text


def render_prompt(prompt_id: str, overrides: dict = None,
                  use_enhanced: bool = True, prompts_dir: Path = None) -> str:
    p = get_prompt(prompt_id, prompts_dir)
    return PromptRenderer(p).render(overrides, use_enhanced=use_enhanced)


def original_text(prompt: dict) -> str:
    """取来源原文（逐字保留的 sourceText）。"""
    return prompt.get("sourceText", {}).get("text", "")


# --------------------------------------------------------------------------
# 检索
# --------------------------------------------------------------------------
def _match(p: dict, query: str = None, tag: str = None,
           granularity: str = None, model: str = None) -> bool:
    if tag and tag not in (p.get("tags") or []):
        return False
    if granularity and p.get("scope", {}).get("granularity") != granularity:
        return False
    if model and model.lower() not in (p.get("model", {}).get("name", "").lower()):
        return False
    if query:
        blob = " ".join([
            p.get("title", ""),
            p.get("id", ""),
            " ".join(p.get("tags") or []),
            p.get("scope", {}).get("target", ""),
            original_text(p)[:600],
        ]).lower()
        if query.lower() not in blob:
            return False
    return True


def search(query: str = None, tag: str = None, granularity: str = None,
           model: str = None, prompts_dir: Path = None) -> list[dict]:
    if granularity and granularity not in GRANULARITIES:
        raise PromptLibError(
            f"granularity 必须是 {list(GRANULARITIES)} 之一，收到 {granularity!r}"
        )
    return [p for p in load_prompts(prompts_dir)
            if _match(p, query=query, tag=tag, granularity=granularity, model=model)]


# --------------------------------------------------------------------------
# 校验
# --------------------------------------------------------------------------
class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.passed = 0

    def error(self, msg: str):
        self.errors.append(msg)

    def warn(self, msg: str):
        self.warnings.append(msg)

    def ok(self):
        self.passed += 1


def _check_schema_shape(p: dict, schema: dict) -> list[str]:
    """轻量 Schema 校验：必填、类型、enum、additionalProperties。"""
    errs = []
    props = schema.get("properties", {})
    required = schema.get("required", [])
    for key in required:
        if key not in p:
            errs.append(f"缺少必填字段 {key}")
    if not schema.get("additionalProperties", True):
        for key in p:
            if key.startswith("_"):
                continue
            if key not in props:
                errs.append(f"出现 schema 未定义的字段 {key}")

    def check(node, sch, path):
        t = sch.get("type")
        if t == "object" and isinstance(node, dict):
            for r in sch.get("required", []):
                if r not in node:
                    errs.append(f"{path}.{r} 缺失")
            if not sch.get("additionalProperties", True):
                allowed = set(sch.get("properties", {}))
                for k in node:
                    # 下划线前缀为库内部注入字段（_path 等），不参与 schema 约束
                    if k.startswith("_"):
                        continue
                    if k not in allowed:
                        errs.append(f"{path}.{k} 不在 schema 允许字段内")
            for k, sub in sch.get("properties", {}).items():
                if k in node:
                    check(node[k], sub, f"{path}.{k}")
        elif t == "array" and isinstance(node, list):
            if "minItems" in sch and len(node) < sch["minItems"]:
                errs.append(f"{path} 至少需要 {sch['minItems']} 项，实际 {len(node)}")
            for i, item in enumerate(node):
                if "items" in sch:
                    check(item, sch["items"], f"{path}[{i}]")
        elif t == "string" and isinstance(node, str):
            if "minLength" in sch and len(node) < sch["minLength"]:
                errs.append(f"{path} 长度不足 {sch['minLength']}（实际 {len(node)}）")
            if "maxLength" in sch and len(node) > sch["maxLength"]:
                errs.append(f"{path} 长度超限 {sch['maxLength']}（实际 {len(node)}）")
            if "pattern" in sch and not re.match(sch["pattern"], node):
                errs.append(f"{path} 不匹配 pattern {sch['pattern']}")
            if "enum" in sch and node not in sch["enum"]:
                errs.append(f"{path} 取值非法：{node!r}（允许 {sch['enum']}）")

    check(p, schema, "$")
    return errs


def verify(prompts_dir: Path = None) -> Report:
    """校验全部提示词条目。"""
    rep = Report()
    if not SCHEMA_PATH.is_file():
        rep.error(f"缺少 schema：{SCHEMA_PATH}")
        return rep
    try:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        rep.error(f"schema 不是合法 JSON：{e}")
        return rep

    try:
        items = load_prompts(prompts_dir)
    except PromptLibError as e:
        rep.error(str(e))
        return rep

    if not items:
        rep.error("prompts/ 下没有任何条目")
        return rep

    seen_ids = {}
    for p in items:
        pid = p.get("id", "<no-id>")
        where = p.get("_path", pid)

        if pid in seen_ids:
            rep.error(f"重复 id {pid}（{seen_ids[pid]} 与 {where}）")
            continue
        seen_ids[pid] = where

        for e in _check_schema_shape(p, schema):
            rep.error(f"{where}: {e}")

        # 原文完整性
        st = p.get("sourceText", {})
        text = st.get("text", "")
        if len(text) < 20:
            rep.error(f"{where}: sourceText 过短（{len(text)}），疑似抓取失败")
        else:
            rep.ok()

        # 原文 vs 增强：不得互相覆盖
        et = p.get("enhancedText")
        if et:
            if et.get("text", "") == text:
                rep.error(f"{where}: enhancedText 与 sourceText 完全相同，应为增量增强")
            if len(et.get("rationale", "")) < 10:
                rep.error(f"{where}: enhancedText 缺少 rationale")

        # 模板可渲染性
        tpl = p.get("template")
        if tpl:
            params = tpl.get("params") or {}
            for name in PARAM_RE.findall(tpl["template"]):
                if name not in params:
                    rep.error(f"{where}: 模板占位符 {{{name}}} 未在 params 中声明")
            for name, spec in params.items():
                if "default" not in spec and "section" not in spec:
                    rep.warn(f"{where}: 参数 {name} 无默认值，渲染时必须显式提供")
                if "section" in spec:
                    try:
                        extract_section(p.get("sourceText", {}).get("text", ""),
                                        spec["section"])
                    except PromptLibError as e:
                        rep.error(f"{where}: 参数 {name} 声明的 section 无法从原文抽取 —— {e}")
            try:
                r = PromptRenderer({k: v for k, v in p.items() if k != "_path"})
                out = r.render()
                if len(out) < 20:
                    rep.error(f"{where}: 渲染结果过短")
                else:
                    rep.ok()
            except PromptLibError as e:
                rep.error(f"{where}: 渲染失败 —— {e}")
        else:
            rep.warn(f"{where}: 无 template，只能取 sourceText")

        # 来源可见性
        vis = p.get("source", {}).get("visibility")
        if vis not in ("public-readable", "public-preview"):
            rep.warn(f"{where}: 来源可见性为 {vis}，非公开可读")

        # 版本核验状态
        if p.get("model", {}).get("versionVerified") is False:
            rep.warn(f"{where}: 模型版本 {p.get('model', {}).get('versionClaim')} "
                     f"尚未经官方来源独立确认")

    return rep


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _fmt_entry(p: dict) -> str:
    m = p.get("model", {})
    s = p.get("scope", {})
    src = p.get("source", {})
    return (f"{p.get('id')}\n"
            f"  标题    : {p.get('title')}\n"
            f"  模型    : {m.get('name')}（{m.get('vendor')}）"
            f" 版本号自述={m.get('versionClaim')} 已官方确认={m.get('versionVerified')}\n"
            f"  粒度    : {s.get('granularity')} / 目标={s.get('target')}\n"
            f"  来源    : {src.get('publisher')}\n"
            f"            {src.get('url')}\n"
            f"  可见性  : {src.get('visibility')}　取用方式={src.get('quoteMethod')}\n"
            f"  原文    : {len(p.get('sourceText', {}).get('text', ''))} 字符\n"
            f"  标签    : {', '.join(p.get('tags') or [])}")


def _resolve_dir() -> "Path | None":
    """当前生效的提示词目录；None 表示使用库默认。"""
    return globals().get("_DEFAULT_PROMPTS_DIR")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="CubitPlay_Res 提示词库",
        epilog="示例：python3 tools/prompt_lib.py --prompts-dir ./prompts render <id>")
    # 全局参数：所有子命令共用，便于消费端从任意目录调用
    ap.add_argument("--prompts-dir", default=None,
                    help="提示词条目目录（默认 <repo>/prompts）")
    ap.add_argument("--repo-root", default=None,
                    help="仓库根目录（默认按本文件位置推断）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="列出全部条目")
    sub.add_parser("verify", help="校验全部条目")

    sp = sub.add_parser("show", help="显示单条详情")
    sp.add_argument("id")

    sp = sub.add_parser("render", help="渲染参数化提示词")
    sp.add_argument("id")
    sp.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="覆盖参数，可重复")
    sp.add_argument("--original", action="store_true", help="只输出来源原文")

    sp = sub.add_parser("search", help="检索条目")
    sp.add_argument("--query")
    sp.add_argument("--tag")
    sp.add_argument("--granularity", choices=list(GRANULARITIES))
    sp.add_argument("--model")

    args = ap.parse_args(argv) if argv is not None else ap.parse_args()

    # 解析目录：显式 --prompts-dir > --repo-root/prompts > 默认仓库位置
    prompts_dir = None
    if getattr(args, "prompts_dir", None):
        prompts_dir = Path(args.prompts_dir).expanduser()
    elif getattr(args, "repo_root", None):
        prompts_dir = Path(args.repo_root).expanduser() / "prompts"
    if prompts_dir is not None:
        if not prompts_dir.is_dir():
            print(f"[error] 提示词目录不存在：{prompts_dir}", file=sys.stderr)
            return 2
        # 让库函数统一走这个目录
        globals()["_DEFAULT_PROMPTS_DIR"] = prompts_dir

    try:
        if args.cmd == "list":
            items = load_prompts(_resolve_dir())
            for p in items:
                print(_fmt_entry(p))
                print()
            print(f"共 {len(items)} 条")
            return 0

        if args.cmd == "show":
            print(_fmt_entry(get_prompt(args.id, _resolve_dir())))
            return 0

        if args.cmd == "render":
            p = get_prompt(args.id, _resolve_dir())
            if args.original:
                print(original_text(p))
                return 0
            overrides = {}
            for kv in args.set:
                if "=" not in kv:
                    raise PromptLibError(f"--set 需要 KEY=VALUE 形式，收到 {kv!r}")
                k, v = kv.split("=", 1)
                overrides[k.strip()] = v
            print(PromptRenderer(p).render(overrides))
            return 0

        if args.cmd == "search":
            items = search(query=args.query, tag=args.tag,
                           granularity=args.granularity, model=args.model,
                           prompts_dir=_resolve_dir())
            for p in items:
                print(f"{p.get('id'):42s} | {p.get('title')[:48]}")
            print(f"\n共 {len(items)} 条")
            return 0

        if args.cmd == "verify":
            rep = verify(_resolve_dir())
            for e in rep.errors:
                print(f"[error] {e}", file=sys.stderr)
            for w_ in rep.warnings:
                print(f"[warn ] {w_}", file=sys.stderr)
            print(f"通过 {rep.passed} 项，错误 {len(rep.errors)}，警告 {len(rep.warnings)}")
            return 1 if rep.errors else 0

    except PromptLibError as e:
        print(f"[error] {e}", file=sys.stderr)
        return 2

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
