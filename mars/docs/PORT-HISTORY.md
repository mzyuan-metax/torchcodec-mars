# PORT-HISTORY — 版本移植记录

## 版本移植表

| 日期 | 上游版本/基线 | SDK 版本 | 适配改动 | 性能优化项 | 真卡验证结论 | 对应分支/tag |
|---|---|---|---|---|---|---|
| 2026-12（初版移植） | pytorch/torchcodec v0.6.0 | HTHPCC 3.10.2.6 | USE_HPCC 门控 2 文件（CudaDeviceInterface.cpp NPP 断言桩 + CMakeLists torch::cudart 守卫/FFmpeg 直解析/include 显式集/conda 探针修复/RPATH）；删 .github/ | 无（解码库 CPU 软解，无 GPU kernel 面） | 双轨 oracle 166 项一致（除版本串）；golden ≤3/255；ffmpeg CLI 字节级一致 | main + 0.6.0 / tag v0.6.0 |
| 2026-12-25（功能测试闭环） | 同上（树等价：main==0.6.0 同提交 6ba05ed） | 同上 | 无源码改动；测试代码入 mars/tests/（runner + 功能 pytest + 双轨/golden/三方）；文档/报告/基准/demo 入 mars/ | 解码吞吐基准入 mars/benchmarks/（绝对值 + SDK ffmpeg CLI 同口径基线） | runner 全绿（见 AGENTS.md §6）；上游套件可跑面定性（KI-TC-01/02） | main + 0.6.0 |

## 转支持记录

| 项名 | 初判日期/版本 | 转支持日期/版本 | 根因 | 适配方案 | 验证结果 | 提交 |
|---|---|---|---|---|---|---|
| （暂无） | — | — | — | — | — | — |

说明：本项目「初判不支持」项（GPU 硬件解码 VPU 接入，KI-TC-04）尚未经深度适配
验证，保持初判状态、不计入覆盖率分母。

## 反哺去向

| 日期 | 类别 | 目标技能 | 经验摘要 |
|---|---|---|---|
| 2026-12-25 | ① 项目技能 | mars-hpcc-torchcodec | 功能测试闭环（runner 七步）、上游套件可跑面定性（KI-TC-01 版本串解析/KI-TC-02 golden 舍入带）、__getitem__ 返回 Tensor 语义、音频采样实测口径（16kHz）、厂商 venv 运行库三件（torch/lib + xcb + htgpu_llvm/lib） |
| 2026-12-25 | ② 平台技能 | mars-hpcc-offline-build | SDK FFmpeg 版本串带构建前缀（nX.Y.Z-...）→ 上游测试工具 int() 解析必炸（跨项目候选：任何带版本解析的第三方测试套件）；厂商参照 venv 的 .so 运行库闭包取证法（ldd 逐项 + 环境注入） |
| 2026-12-25 | ③ 项目规范技能 | mars-hpcc-github | 仅记录建议：四态清单中「上游测试套件与目标基线不兼容」类失败（版本串/golden 基线）宜单独定性为「基线差异」而非「不支持」，避免污染覆盖率口径（待用户审批） |

技能稿落点：`/home/yuanmingzhuo/dsh-space/torchcodec-mars-work/skill-update-SKILL.md`
（双写由 lead 执行：先 mars-hpcc-agents/skills/ 权威源，再 ~/.dsh/skills/）。