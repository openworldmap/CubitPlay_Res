# DeepSeek-chan

> 以 DeepSeek 为原型的粉丝角色 **「DeepSeek-chan」** VRM 1.0 模型。
> 使用角色建模工具包 [Charakuru（きゃらくる）](https://github.com/nanocle/Charakuru) 制作。

![DeepSeek-chan 三视图](preview/preview-01.png)

---

## 概要

| 项 | 值 |
|---|---|
| **格式** | VRM 1.0（MToon 材质） |
| **文件大小** | 33.6 MB（`vrm1`） |
| **三角面** | 92,344 |
| **humanoid 骨骼** | 53 |
| **表情** | 41（18 预设 + 23 部件表情） |
| **springBone** | 4 组（40 条摇摆骨骼：发 / 裙 / 鲸尾 / 丝带） |
| **贴图** | 8 张 4K（按部件分别生成） |
| **动画 clip** | 0（静态 T-Pose，动画需自行制作） |
| **许可** | [CC BY-NC-SA 4.0](LICENSE) —— 免商用、需署名 |

---

## 包含文件

| 文件 | 说明 |
|---|---|
| `files/deepseek-chan-vrm1.vrm` | **主要消费目标** — 完成的 VRM 1.0 模型，可直接在支持 VRM 的应用中打开 |
| `files/deepseek-chan-blend1.blend` | Blender 5.2 源文件（贴图已内嵌），用于改造后重新导出 |
| `preview/preview-01.png` | 三视图预览 |
| `manifest.json` | 机器可读契约 |
| [LICENSE](LICENSE) | CC BY-NC-SA 4.0 全文 |
| [NOTICE.md](NOTICE.md) | **强制署名声明** —— 使用前必读 |

---

## 使用方式

### VRoid Studio（免费，推荐）

直接打开 `DeepSeek-chan.vrm`（VRM 1.0 原生支持）。

### Unity

安装 [UniVRM](https://github.com/vrm-c/UniVRM)，导入 `.vrm` 即可获得骨骼、表情、
springBone 的完整映射。

### Blender

安装 [VRM Add-on for Blender](https://github.com/vrm-c/vrm-addon-for-blender)
（上游作者使用的是 v4.10.2），导入 `.vrm` 或直接打开 `.blend` 源文件。

### Web（three.js）

```js
import * as THREE from 'three';
import { VRMLoader } from 'three/examples/jsm/loaders/VRMLoader.js';

const loader = new VRMLoader();
loader.load('/assets/deepseek-chan/files/deepseek-chan-vrm1.vrm', (gltf) => {
  const model = gltf.scene;
  model.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  scene.add(model);
});
```

---

## ⚠️ 改造注意事项（上游作者说明）

修改模型前请先了解以下差异，可避免大量返工：

- **网格是 AI 生成的三角面网格** —— 不是手工整理的四边面，**难以做依赖循环选择或细分的编辑**。
- **脸与后脑勺是分离网格** —— `Head` 只包含脸前侧，后脑由 `Hair` 覆盖；去掉头发后脑后是开口的。
- **贴图按部件分别生成（4K）** —— 头部、头发、上半身、配饰各有独立贴图，不是在一张手工排布的 UV 上绘制。
- **摇摆部件是独立网格** —— 发束、裙子、尾巴、丝带被拆成 `Spring_xx_...` 网格。
- **表情是脚本生成的形态键** —— `Head` 的形态键注册为部件表情（`detail_...`），预设表情由它们组合而成。

---

## 许可与署名

**CC BY-NC-SA 4.0** —— 免费、可改、可再分发；**不可商用**；**必须署名**；改作须同协议发布。

署名文本见 [NOTICE.md](NOTICE.md)。消费端可直接读 manifest 字段：

```json
{
  "license":    { "spdxId": "CC-BY-NC-SA-4.0", "commercialUse": false },
  "attribution": { "required": true, "attributionText": "Original character 溟月 ..." }
}
```

---

## ⚠️ 非官方声明

**这是非官方粉丝作品。** DeepSeek-chan 不是 DeepSeek 的官方角色，与 DeepSeek
无关联。「DeepSeek」名称与标志的权利归各自权利人所有。

角色原型是社区同人角色「溟月」；本 VRM 是其**女仆版**的 3D 化。

---

## 来源与完整性

| 项 | 值 |
|---|---|
| 上游仓库 | <https://github.com/tegnike/deepseek-chan-vrm> |
| 上游文件 | `DeepSeek-chan.vrm` |
| 获取日期 | 2026-11-28 |
| MD5 | `80d933647b0e134f1c8d5c7f861fc41b` |

**完整性校验**：分块 Range 下载 + 逐块长度校验 + 与上游 14 处抽样分段**逐字节比对**
（0 mismatch）+ glTF 结构与 VRMC_vrm meta 解析验证。详见 `manifest.json` 的
`integrity` 字段。

复现校验：

```bash
python3 -c "
import hashlib
h=hashlib.md5()
h.update(open('assets/deepseek-chan/files/deepseek-chan-vrm1.vrm','rb').read())
print(h.hexdigest())
"
# → 80d933647b0e134f1c8d5c7f861fc41b
```

---

## 相关

- 仓库总览：[../../README.md](../../README.md)
- 资产约定：[../../docs/ASSET_CONVENTION.md](../../docs/ASSET_CONVENTION.md)
- 许可政策：[../../docs/LICENSING.md](../../docs/LICENSING.md)
- 角色原型词条：[萌娘百科「DeepSeek娘」](https://zh.moegirl.org.cn/DeepSeek%E5%A8%98)
