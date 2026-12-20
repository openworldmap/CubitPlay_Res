#!/usr/bin/env python3
"""用上游 git tree API 的 blob SHA-1 校验本地文件字节完全一致。

比 SHA-256 更强：git blob hash 可与上游仓库对象逐一比对，
证明「字节与上游 Git 对象完全相同」，而不只是「记录了一个哈希」。

用法:
    python3 tools/verify_git_blobs.py <repo-slug> <file> [<file> ...]
    python3 tools/verify_git_blobs.py yw0nam/YUI assets/yui-vrma-neco-emote-pack/files/*.vrma
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_vrm import git_blob_sha256_pairs  # noqa: E402


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    repo = sys.argv[1]
    files = [Path(a) for a in sys.argv[2:]]
    ok, detail = git_blob_sha256_pairs(files, repo)
    for d in detail:
        mark = "✅" if d["ok"] else "❌"
        print(f"  {mark} {d['path']}  size={d.get('size')}  "
              f"blob={str(d.get('localGitBlobSha'))[:12]}  "
              f"upstream={str(d.get('upstreamSha'))[:12]}  "
              f"[{d.get('matchedBy')}] {d.get('upstreamPath') or ''}")
    print(f"\n{'全部 ✅ 通过' if ok else '存在不匹配'}：{sum(1 for d in detail if d['ok'])}/{len(detail)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
