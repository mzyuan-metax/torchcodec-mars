# UPSTREAM-TRACK — 上游同步追踪

| 日期 | 上游 commit/tag | 本次同步/取舍 | 对拍结论 | 对应分支 |
|---|---|---|---|---|
| 2026-12（初版） | pytorch/torchcodec tag `v0.6.0` | 源码级移植基线（非重写）；上游树原样 + USE_HPCC 门控 2 文件 | 双轨 oracle 166 项一致 | main + 0.6.0 |
| 2026-12-25 | 同上（无新版本同步动作） | 功能测试闭环会话；main 与 0.6.0 树等价（同提交 6ba05ed，`git diff --stat` 为空） | runner 全绿 | main + 0.6.0 |

## 追踪说明

- 本仓当前仅承载上游 `v0.6.0` tag 基线（main 与版本分支同树）。上游 main 已向前
  演进（0.7+ 线）；**tag 分支不自动移植**规范（mars-hpcc-github §1A）下，是否移植
  更新的上游版本待用户指明目标 tag 后再启动。
- 若同步新版本：重点复核 FFmpeg 库名后缀机制（libavcodec major → 产物后缀）、
  `__getitem__` 返回类型演进（0.6.0 为 Tensor；上游后续版本语义有变化）、
  file-like 源缺口是否补齐（KI-TC-03）。