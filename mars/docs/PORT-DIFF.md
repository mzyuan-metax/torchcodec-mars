# PORT-DIFF — 相对上游 v0.6.0 的差异清单

人可读的移植差异清单，便于复盘与向上游回馈。原则：**上游源码原始结构不动**，
移植新增全部入 `mars/`；源码适配最小化（2 文件，USE_HPCC 门控）。

## 1. 源码适配（仅 2 文件，均带 USE_HPCC 门控/注释标记）

### 1.1 `src/torchcodec/_core/CudaDeviceInterface.cpp`

- `#ifndef USE_HPCC` 包裹 `#include <npp.h>`（本栈无 NPP 头）。
- `convertAVFrameToFrameOutput` 的 NPP 转换块在 `USE_HPCC` 下替换为
  `TORCH_INTERNAL_ASSERT(false, "NPP lib not support in HPCC, please use cpu backend !")`
  （诚实断言：GPU 解码路径运行时显式关闭，与厂商参照 wheel 取证结论一致）。

### 1.2 `src/torchcodec/_core/CMakeLists.txt`（全部带 USE_HPCC 注释标记）

- **顶部 Mars 块**：`HPCC_PATH` 环境变量 → `USE_HPCC=ON`；预建 `torch::cudart`
  imported target（`$HPCC_PATH/lib64/libruntime_cu.so` + `libhcruntime.so`）——
  借 torch `public/cuda.cmake` 的 `if(TARGET torch::cudart) return()` 短路绕过
  CMake CUDA 工具链探测（cu-bridge 无法满足 CMake 4.x CUDA 语言识别），同时补全
  libtorch_cuda 链接闭包（显式链接规避已知 mars-torch dlopen 问题）。
- **SDK include 集显式列举**（conf.json 子系统集；勿 GLOB 全目录——thrust/limits.h
  会劫持 FFmpeg 头的标准 `<limits.h>`）。
- **FindPython3 conda 修复**（conda python `Py_ENABLE_SHARED=0` 探针注入缓存）。
- **`make_torchcodec_sublibrary`**：`USE_HPCC` 编译定义 + Linux DT_RPATH
  （`--disable-new-dtags`）。
- **NPP 库链接门控**：`if(ENABLE_CUDA AND NOT HPCC_PATH)`。
- **FFmpeg 探测**：`HPCC_PATH` 模式直接解析 `libavcodec.pc` 的 Version 字段
  （SDK tar 解包形态、无需 pkg-config）+ 手工 include/link 接线；否则走上游
  pkg-config 路径（上游行为不变）。

**FFmpeg 链接三件套（SDK 口径核验项）**：产物 SONAME/文件名后缀 = `4`
（libavcodec major 58 → FFmpeg 4.x 映射，上游机制）：
`libtorchcodec_core4.so`（NEEDED libavformat.so.58 / libavcodec.so.58 /
libavutil.so.56 / libswresample.so.3 / libswscale.so.5 / libruntime_cu.so）、
`libtorchcodec_custom_ops4.so`（FFmpeg 五件套 + libhcruntime.so）、
`libtorchcodec_pybind_ops4.so`（libhcruntime.so）。真机 objdump/readelf 实证。

## 2. 构建编排层（非源码语义）

- 构建环境变量：`ENABLE_CUDA=1`、
  `TORCHCODEC_DISABLE_COMPILE_WARNING_AS_ERROR=ON`、
  `I_CONFIRM_THIS_IS_NOT_A_LICENSE_VIOLATION=1`（上游 setup.py bdist_wheel 门禁）、
  `BUILD_VERSION="0.6.0+torchcodec0.6.0-hpcc3.10.2.6"`、
  `CMAKE_PREFIX_PATH=$(python -c 'import pybind11; ...')`。详见 AGENTS.md §4 /
  mars/QUICK_START.md。

## 3. 版本与文档

- `version.txt`：`0.6.0+torchcodec0.6.0-hpcc3.10.2.6`（mars 本地版本段，PEP 440
  元数据规范化 `-`→`.`）。
- 删除 `.github/`（零 CI 规范）；上游 `README.md` 备份为 `mars/README.orig.md`，
  根 README 重写为十节规范版（main 中英双版）。
- 新增 `mars/`（测试/文档/报告/基准/demo/脚本）、`AGENTS.md`。

## 4. 明确不做的事（范围决策）

- 不做符号级转换（上游源码即目标栈口径，无 rules.json 条目）。
- 不接 VPU hwdevice 管线（KI-TC-04；厂商参照亦无）。
- 不回填上游 0.6.0 之后的 API（file-like 等保持版本保真，KI-TC-03）。
- 不改上游测试套件（上游套件与 SDK 基线的差异如实记录，KI-TC-01/02）。