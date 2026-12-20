# YUI VRMA Emote Pack (Mate Engine)

> yw0nam/YUI 项目 `public/motions/` 中来源于 **Mate Engine**（shinyflvre）的 51 个 VRM 1.0 表情/坐姿/工具动作片段（idle_01–14 / dance_01–13 / sit_01–05 / tool_* / laugh / peek / suwari1 / suwari3 等），合计 10,272,356 B。每个片段为合法 GLB 容器，带 `VRMC_vrm_animation` 扩展，驱动 51 根 humanoid 目标骨骼、52 条动画通道，时长 1.2–27.3 秒。**本包仅登记元数据，文件未入库**：Mate Engine 的 README 只声明了应用许可（AGPL v3 + MateProv2）与默认角色授权（All Rights Reserved by Yorshka Shop），未公开其动作文件的独立条款；上游 YUI 声明这些片段适用「非商业免费使用、需署名 Shiny、商用需单独授权」，但再分发范围未明确，因此按 metadata-only 处理。全部 51 个文件已完成字节级校验，并与上游 Git blob SHA-1 逐一比对一致。

## 技术规格

| 项 | 值 |
|---|---|
| 格式 | VRM vrma-1.0（GLB / glTF 2.0 容器） |
| 导出器 | UniGLTF-2.64.3 |
| humanoid 骨骼 | 51 根 |
| 表情 | 0 个 |
| springBone | 0 条 / 0 碰撞器 |
| mesh / 材质 | 0 / 0 |
| 体积 | 0.1 MB |
| SHA-256 | `5c4105e4a096a621ad85346590c9a2c8f5b5c7564d5c0d4d012978d7becd253c` |

## 授权与再分发

⚠️ 上游元数据限制再分发（mate-engine-terms — 上游仅声明非商业使用+需署名，再分发范围未明确），**文件本体未随本仓分发**，仅保留元数据索引；请自行从上游获取：<https://github.com/yw0nam/YUI>

## 使用

适用于 VRoid Studio / Unity (UniVRM) / Blender (VRM Add-on) / three.js (three-vrm) 等。

## 归属

- **Motion assets**：Mate Engine by Shiny — <https://github.com/shinyflvre/Mate-Engine>

---

<sub>本目录由 `tools/ingest_asset.py` 自动生成；请勿手改 `manifest.json`。</sub>
