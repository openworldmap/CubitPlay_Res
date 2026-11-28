# git-ssh-lfs-fix — GitHub LFS over SSH 适配器

## 为什么需要它

GitHub 的 **Git LFS 服务在 SSH 上是可用的**（通过 `git-lfs-authenticate` 命令），
但 **git-lfs 3.x 与 GitHub 之间存在两个不兼容**，导致私有仓的 LFS 推送/拉取静默失败：

### 问题 1 —— git-lfs 拼错 repo 参数

git-lfs 3.x 对 `ssh://` remote 会发出：

```bash
ssh git@github.com 'git-lfs-authenticate /<owner>/<repo>.git upload'
#                                          ↑ 前导斜杠            ↑ .git
```

而 GitHub 期望：

```bash
ssh git@github.com 'git-lfs-authenticate <owner>/<repo> upload'
```

不匹配时 GitHub 返回：

```json
{"auth_status":"bad_permissions","body":"Repository not found."}
```

### 问题 2 —— `ssh://git@github.com` 会挑错 SSH 身份

一台机器上有多个 GitHub 账户的 key 时，直接写 `git@github.com` 会让 ssh 使用
默认 key（可能是另一个账户），于是私有仓返回 `Repository not found` ——
看起来像仓库不存在，其实是身份不对。

---

## 用法

```bash
# 1) clone（自动还原 LFS 对象）
GIT_SSH_COMMAND=./tools/ssh/git-ssh-lfs-fix \
  git clone ssh://git@github.com/openworldmap/CubitPlay_Res.git

# 2) 已 clone 的仓库：推 LFS 对象
cd CubitPlay_Res
GIT_SSH_COMMAND=./tools/ssh/git-ssh-lfs-fix git lfs push --all origin

# 3) 固化到仓库配置（推荐，一次设置长期有效）
git config core.sshCommand "$(pwd)/tools/ssh/git-ssh-lfs-fix"
git config lfs.url 'ssh://git@github.com/openworldmap/CubitPlay_Res.git'
```

---

## 它做了什么

| 调用形态 | 处理 |
|---|---|
| `git-upload-pack` / `git-receive-pack` | **原样透传**，只额外注入 `-i <key> -o IdentitiesOnly=yes` |
| `git-lfs-authenticate` | 剥掉前导 `/` 与 `.git` 后缀，再以正确形式调用 |

所有 ssh 调用都强制带上：

```
-i ~/.ssh/id_ed25519_openworldmap_github
-o IdentitiesOnly=yes
```

⚠️ **需要先把 key 路径改成你自己的**，或直接把脚本里的 `KEY=` 改掉。
本仓默认的 key 名对应 OpenWorldMap 账户。

---

## 环境变量替代方案（不想改脚本时）

```bash
export GIT_SSH_COMMAND="ssh -i ~/.ssh/id_ed25519_openworldmap_github -o IdentitiesOnly=yes"
```

但这样**只能解决问题 2**，问题 1（repo 参数）仍需 wrapper 处理。

---

## 排查

```bash
# 看 git-lfs 实际发出的认证请求
GIT_TRACE=1 GIT_SSH_COMMAND=./tools/ssh/git-ssh-lfs-fix git lfs push --all origin 2>&1 \
  | grep -i 'git-lfs-authenticate'

# 正常应看到：ssh ... git-lfs-authenticate openworldmap/CubitPlay_Res upload
# 异常会看到：{"auth_status":"bad_permissions","body":"Repository not found."}
```

如果 push 报 `Bad credentials`，说明 LFS endpoint 被配成了 HTTPS basic 模式：

```bash
git config --unset lfs.https://github.com/openworldmap/CubitPlay_Res.git/info/lfs.access
git config lfs.url 'ssh://git@github.com/openworldmap/CubitPlay_Res.git'
```
