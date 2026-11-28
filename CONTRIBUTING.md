# 贡献指南（CONTRIBUTING）

> 加一个资产到 CubitPlay_Res。照做即可，全程约 10 分钟。

---

## 快速清单

```
assets/<slug>/
├── manifest.json     ✅ 契约
├── LICENSE           ✅ 上游许可全文
├── NOTICE.md         ✅ 署名声明
├── README.md         ✅ 说明
├── preview/          ✅ 至少一张图
└── files/            ✅ 至少一个文件
```

跑通两条命令就绪：

```bash
python3 tools/validate.py          # 必须 exit 0
python3 tools/build_catalog.py     # 重新生成索引
```

---

## 步骤 1：准备目录

```bash
SLUG=my-asset
mkdir -p assets/$SLUG/files assets/$SLUG/preview
cp /path/to/upstream/LICENSE assets/$SLUG/LICENSE
```

**slug 规则**：小写 kebab-case，`^[a-z0-9]+(-[a-z0-9]+)*$`，2–64 字符。
slug 一旦发布就是公开 API，改名会断掉所有下游引用。

---

## 步骤 2：放文件

```bash
cp /path/to/model.vrm assets/$SLUG/files/$SLUG-vrm1.vrm
cp /path/to/preview.png assets/$SLUG/preview/preview-01.png
```

**大文件（≥8MB）必须走 Git LFS。** 本仓 `.gitattributes` 已配好规则：

```
*.vrm   *.blend  *.glb  *.gltf  *.fbx  *.obj   → LFS
*.wav   *.mp3    *.ogg  *.flac  *.png  *.jpg   → LFS
*.md    *.json   *.yml  *.txt   *.py   *.sh     → 普通 git
```

若新格式没被覆盖，在 `.gitattributes` 的 LFS 段加一行。

---

## 步骤 3：算校验和

```bash
cd assets/$SLUG
for f in files/*; do
  echo "$(md5sum "$f")"
done
```

同时记下 `size`：

```bash
stat -c'%n %s' files/*
```

---

## 步骤 4：写 manifest.json

照着 schema 写。**最快的方式是复制现有资产改**：

```bash
cp assets/deepseek-chan/manifest.json /tmp/my-manifest.json
```

字段语义见 [`docs/ASSET_CONVENTION.md`](docs/ASSET_CONVENTION.md)。

最容易出错的三处：

### 4.1 `slug` 必须等于目录名

```json
{ "slug": "my-asset" }   // ← 必须与 assets/my-asset/ 一致
```

### 4.2 `path` 必须落在 `files/` 或 `preview/` 下

```json
{ "path": "files/my-asset-vrm1.vrm" }   // ✅ 相对资产根
{ "path": "assets/my-asset/files/x.vrm" }  // ❌ 校验器拒绝
```

### 4.3 许可字段必须与 SPDX 语义一致

```json
{
  "license": {
    "spdxId": "CC-BY-NC-SA-4.0",
    "commercialUse": false,        // NC 系列必须是 false
    "attributionRequired": true,
    "shareAlike": true,
    "url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    "licenseFile": "LICENSE"
  }
}
```

**`UNKNOWN` / `NOASSERTION` 会被校验器直接拒绝。**

---

## 步骤 5：写 NOTICE.md

必须包含：

1. **署名文本**（可直接复制的代码块）—— 与 manifest 的 `attributionText` 一致
2. **署名明细表** —— 角色 / 姓名 / 出处链接
3. **许可要点速查** —— 免费？商用？署名？改作？
4. **非官方声明**（若涉及第三方 IP）
5. 消费端字段用法提示

---

## 步骤 6：写 README.md

建议包含：

- 概览表（格式、面数、骨骼、表情、体积）
- 使用方式（VRoid / Unity / Blender / Web，按需）
- **改造注意事项** —— 上游作者的坑，值得原样保留
- 许可与署名摘要
- 来源与完整性（上游 URL、获取日期、校验和、校验方法）

---

## 步骤 7：校验

```bash
python3 tools/validate.py
```

期望输出：

```
── 分组汇总 ──
  ✅ my-asset/A         通过  1  失败  0  警告  0
  ✅ my-asset/B         通过  3  失败  0  警告  0
  ...
  合计：通过 15 / 失败 0 / 警告 0
```

有任何 error 就按提示改。**不要绕过校验器** —— CI 也会跑同样的检查。

---

## 步骤 8：生成索引 + 提交

```bash
python3 tools/build_catalog.py
git add assets/ catalog/index.json .gitattributes
git commit -m "feat(assets): add my-asset"
git push
```

CI 会再跑一遍 `--strict` 和 `--check`。

---

## 常见问题

### Q：校验器报 `checksum 不符`

文件在你写 manifest 之后被改过（常见于 LFS 未还原时误编辑）。
重新算：

```bash
md5sum assets/my-asset/files/*
```

### Q：报 `仍是 LFS 指针（未 checkout 还原）`

```bash
git lfs pull
```

### Q：报 `文件超过 GitHub 单文件硬阻塞`

>50MB 不能直接入 GitHub。方案：拆分成多个文件，或改用 release 附件 / 外部 CDN，
> 并在 manifest 里改用 `role: "variant"` + 外部 URL。

### Q：上游没给许可

**不入库。** 联系作者，或找替代素材。

### Q：想改已有资产

改 `version`（semver）+ `updated`，保留原 `checksum` 用于溯源历史版本。
`slug` **不要改**。

---

## 代码贡献

`tools/` 的改动请遵守：

- **零第三方依赖** —— 只用 Python 标准库，保证裸 Python 环境可跑
- Python 3.8+ 兼容
- 新增校验规则时，**同时在 `tools/validate.py` 加对应的变异测试用例**
  （见下）

### 校验器改动的自检

新增/修改断言后，务必做变异测试证明断言有效：

```bash
# 注入故障 → 校验器必须报错；修复 → 必须恢复全绿
python3 /tmp/verify_validator.py
```

**一个不会失败的断言等于没有断言。** 变异测试是本仓校验质量的保障手段。

---

## 相关

- [资产目录约定](docs/ASSET_CONVENTION.md)
- [许可政策](docs/LICENSING.md)
- [架构设计](docs/ARCHITECTURE.md)
