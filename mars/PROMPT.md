# PROMPT — torchcodec-mars 完整提示词

> 结构化任务文档（非"技能"）。供 agent/开发者复现本移植项目的完整工作流。
> 约束红线：推送内容禁厂商标识/GPU 型号/SDK 版本号进 README（规范见 mars-hpcc-github 技能）。

## 任务定义

将 pytorch/torchcodec（视频/音频解码库）v0.6.0 源码级移植到 Mars HTHPCC 软件栈：
native 层纯 C++ FFmpeg 绑定（g++ 直编，无 .cu、无 cu-bridge），链接 SDK FFmpeg
（libavcodec 58 → 库名后缀 4 三件套），USE_HPCC 门控 2 文件适配；完成功能测试
闭环、文档、发布。

## 工作流阶段

### 阶段 1：环境与取证
1. 真机既有 venv 核实（本移植 + 厂商参照 wheel）；SDK FFmpeg 链接三件套核验
   （objdump NEEDED + SONAME 后缀）。
2. 厂商参照 wheel 取证（范围对齐依据）：纯 CPU FFmpeg 软解 + NVDEC/NPP 路径编译
   保留但断言关闭、无 VPU 集成、显式链接 libruntime_cu/libhcruntime。

### 阶段 2：移植与构建
1. 源码适配仅 2 文件（USE_HPCC 门控）：CudaDeviceInterface.cpp（NPP 断言桩）、
   CMakeLists.txt（torch::cudart 守卫/FFmpeg 直解析/include 显式集/conda 探针/RPATH）。
2. 构建：`python setup.py bdist_wheel`（环境变量见 QUICK_START §1；共享机限核）。

### 阶段 3：功能测试（有什么测什么）
- 涉及类别：算子（解码管线）+ 函数 API（torchcodec 公开 API 面）；无 CLI/服务/Web。
- 双轨主门禁：厂商 oracle vs 本移植（validate + compare，字节级 sha256）。
- 独立参考轨：SDK ffmpeg CLI rawvideo（字节级）+ 上游 golden（≤3/255 舍入带）
  + torchvision（条件）+ 多线程/seek 互证。
- 上游套件可跑面定性：KI-TC-01（版本串解析）/KI-TC-02（golden 舍入带）——
  本移植 vs 厂商结果逐项一致为判据。
- 测试代码入 mars/tests/，runner 实跑门禁（写完/改动必实跑）。

### 阶段 4：文档与规范
- 四态清单（mars/reports/）、docs 四件套、QUICK_START/ENV/PERF/samples/PROMPT/
  requirements/scripts、README 十节（main 中英双版）、AGENTS.md 八节。

### 阶段 5：发布
- 审计门禁（audit.sh 全树 + --text）→ Conventional commits → GitHub 全分支
  （main + 0.6.0 + tag v0.6.0）→ Gitee 镜像 → Projects 回写。

## 关键约束（红线速查）

- 禁串：厂商与源栈标识（清单见 mars-hpcc-github §0.1，子串级、大小写不敏感）；
  GPU 一律 "Mars GPU"。
- README 禁 SDK 版本号（`HTHPCC SDK ≥ X.Y.Z` 最低约束与具体包名除外）。
- commit message 零版本号；release notes ≤3 句零版本号。
- 编译运行一律真机；本地只做编辑/git/文档。
- 导入顺序纪律：顶层 `import torchcodec` 置前 + `from torchcodec import decoders`。
- 共享机纪律：GPU 排队/ht-smi 复核/精确 PID kill/编译限核。

## 验证判据速查

| 项 | 判据 |
|---|---|
| 双轨 oracle | compare exit 0（除版本串外全字段一致） |
| golden | max_abs_diff ≤ 3/255（FFmpeg 4.3↔4.4.3 swscale 舍入带） |
| ffmpeg CLI | exact_elem_frac = 1.000000（字节级） |
| 上游套件 | 本移植 vs 厂商结果逐项一致（基线属性） |
| runner | run_all.sh exit 0（无 FAIL） |