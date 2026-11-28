# NOTICE — DeepSeek-chan 署名声明

> **本文件是强制署名要求的一部分。**
> 任何使用、分发或改作本资产的项目，都必须展示下方「署名文本」中的全部内容。
> 若你修改了模型并重新导出，**不得删除或替换本声明中的署名条目**。

---

## 署名文本（可直接复制使用）

```
Original character 溟月 (Mingyue) by 上善无形
Maid design by ZipZipPipe
3D model by ニケ
Licensed under CC BY-NC-SA 4.0
```

单行版本（适用于 UI 空间受限处）：

```
Original character 溟月 (Mingyue) by 上善无形 / Maid design by ZipZipPipe / 3D model by ニケ / Licensed under CC BY-NC-SA 4.0
```

---

## 署名明细

| 角色 | 姓名 | 出处 |
|---|---|---|
| 原作角色「溟月」(Mingyue) | 上善无形 | <https://www.bilibili.com/opus/1231977657712771073> |
| 女仆版设计 | ZipZipPipe | <https://t.bilibili.com/1231980045693616162> |
| 3D 模型制作 | ニケ (Nike) | 使用 Charakuru（きゃらくる）工具包制作 |

三方的原始作品同样以 CC BY-NC-SA 4.0 发布，因此本 VRM 模型沿用同一许可。

---

## 许可要点

| 项 | 状态 |
|---|:---|
| 免费下载与使用 | ✅ 允许 |
| 修改 | ✅ 允许 |
| 再分发 | ✅ 允许（须同协议） |
| 署名 | ⚠️ **必须** —— 需展示上方署名文本 |
| 商业使用 | ❌ **不允许**（`commercialUse: false`） |
| 改作后发布 | ⚠️ 须以 CC BY-NC-SA 4.0 发布 |

完整许可文本见同目录 [LICENSE](LICENSE)（CC BY-NC-SA 4.0 全文）。

---

## ⚠️ 关于「DeepSeek」名称

**本资产是非官方粉丝作品，与 DeepSeek 无任何关联。**
「DeepSeek」名称与标志的权利归各自权利人所有。本仓库仅收录社区二创的 VRM 模型，
不代表任何官方授权或背书。

---

## 消费端接入提示

消费端实现「商用 gate」时，直接读取 manifest 的字段即可，无需解析本文件：

```json
{
  "license": { "spdxId": "CC-BY-NC-SA-4.0", "commercialUse": false },
  "attribution": { "required": true, "attributionText": "Original character 溟月 ..." }
}
```

- `license.commercialUse === false` → 商用构建**必须排除**本资产
- `attribution.attributionText` → 直接渲染到 UI 的署名位
