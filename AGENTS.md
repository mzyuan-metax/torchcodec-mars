# AGENTS.md — torchcodec-mars

> 面向 AI agent 与开发者：本仓库是什么、如何编译与测试、迁移概要，以及实机关键坑。
> 本文件不含厂商源码细节与运维凭据。

## 1. 仓库概述

- **项目**：pytorch/torchcodec（视频/音频解码库），内部版本 **0.6.0**（见 `version.txt`）。
- **Mars 版本**：`torchcodec0.6.0-hpcc3.10.2.6`。wheel 文件名/元数据经 setuptools PEP 440
  规范化为 `0.6.0+torchcodec0.6.0.hpcc3.10.2.6`（本地版本段 `-`→`.`）；模块
  `torchcodec.__version__` 保留 BUILD_VERSION 原样（连字符形态）——与上游
  version.py(sha) vs 元数据(版本) 的既有不一致模式一致。
- **目标栈**：Mars HTHPCC（hpcc），GPU 架构 `htcore1000`（Mars GPU）。
- **迁移概要**：上游 v0.6.0 源码级移植，非重写。native 层为纯 C++ FFmpeg 绑定
  （g++ 直编，无 .cu 源码、无需 cu-bridge 编译），链接 SDK FFmpeg（n4.4.3，
  libavcodec 58 → 库名后缀 `4`：`libtorchcodec_core4.so` 等三件套，与上游命名机制一致）。
  适配集中在 2 个文件（`USE_HPCC` 门控），详见 §4。厂商参照 wheel 的 native 层取证
  结论：纯 CPU FFmpeg 软解 + NVDEC/NPP 路径编译保留但断言关闭、无 VPU 集成、
  显式链接 libruntime_cu/libhcruntime——本移植与之一一对应（范围对齐）。
- **分支**：`main`（基线）+ `0.6.0`（版本分支）。

## 2. 迁移规则与工具（固化在技能，本文件不赘列）

- **方法论**：`mars-hpcc-offline-build` 技能（§7.2 厂商 wheel 取证四件套 + 路线决策树）。
- **发布规范**：`mars-hpcc-github` 技能（命名/README/AGENTS/Release/审计）。
- **本包无符号级转换**（上游源码即目标栈口径，无需命名迁移）：适配为手写 `USE_HPCC` 门控，无 rules.json 条目。

## 3. 目录结构

- `src/torchcodec/` — Python 包（decoders/samplers/encoders/_frame 等）+ 随包分发的 C++ 源码（上游行为）
- `src/torchcodec/_core/` — C++/FFmpeg 绑定与 CMake（**本移植的适配点**：CMakeLists.txt、CudaDeviceInterface.cpp）
- `test/` — 上游测试套件 + `test/resources/`（测试媒体与 golden 参考帧）
- `mars/` — 移植项目文件统一目录：tests/（一键 runner + 功能 pytest + 双轨/golden/三方
  脚本）、reports/（四态覆盖清单）、docs/（PORT-HISTORY/KNOWN-ISSUES/PORT-DIFF/
  UPSTREAM-TRACK）、benchmarks/（吞吐基准与原始数据）、samples/（解码 demo）、
  QUICK_START/ENV/PERF/PROMPT/requirements/scripts（见 mars/README.md）
- `benchmarks/`、`docs/`、`examples/`、`packaging/` — 上游原样
- `version.txt` — 版本（含 mars 本地版本段）

## 4. 构建指南

**环境**（Python 3.12 venv）：

```bash
# venv 依赖（离线 wheelhouse）：Mars 版 torch、cmake、ninja、pybind11、
# setuptools、wheel、packaging、numpy
export PATH=<venv>/bin:$PATH
export HPCC_PATH=/opt/hpcc
export ENABLE_CUDA=1                                # 编译 CudaDeviceInterface（USE_HPCC 门控下为断言桩）
export TORCHCODEC_DISABLE_COMPILE_WARNING_AS_ERROR=ON
export I_CONFIRM_THIS_IS_NOT_A_LICENSE_VIOLATION=1  # 上游 setup.py 的 bdist_wheel 门禁
export BUILD_VERSION="0.6.0+torchcodec0.6.0-hpcc3.10.2.6"
export MAX_JOBS=16
export CMAKE_PREFIX_PATH="$(python -c 'import pybind11; print(pybind11.get_cmake_dir())')"
python setup.py bdist_wheel
```

**构建形态**：纯 g++（C++17），无 CUDA 编译。FFmpeg 取 `$HPCC_PATH/ffmpeg`
（include/lib + pkgconfig 版本元数据）。产物三件套 SONAME：
`libtorchcodec_core4.so` / `libtorchcodec_custom_ops4.so` / `libtorchcodec_pybind_ops4.so`
（后缀 4 = libavcodec major 58 → FFmpeg 4.x 映射，上游机制）。

**源码适配（仅 2 文件 + 版本文档）**：

1. `src/torchcodec/_core/CudaDeviceInterface.cpp`：
   - `#ifndef USE_HPCC` 包裹 `#include <npp.h>`（NPP 头不可用）；
   - `convertAVFrameToFrameOutput` 的 NPP 转换块在 `USE_HPCC` 下替换为
     `TORCH_INTERNAL_ASSERT(false, "NPP lib not support in HPCC, please use cpu backend !")`。
2. `src/torchcodec/_core/CMakeLists.txt`（全部带 `USE_HPCC` 注释标记）：
   - 顶部 Mars 块：`HPCC_PATH` 环境变量 → `USE_HPCC=ON`；**预建 `torch::cudart`
     imported target**（指向 `$HPCC_PATH/lib64/libruntime_cu.so` + `libhcruntime.so`）——
     torch 的 `public/cuda.cmake` 以 `if(TARGET torch::cudart) return()` 短路，从而绕过
     CMake CUDA 工具链探测/`enable_language(CUDA)`（cu-bridge 无法满足 CMake 4.x 的
     CUDA 语言识别），同时补全 libtorch_cuda 链接闭包（已知 mars-torch dlopen 问题的
     显式链接规避）；SDK include 集（cu-bridge include + include 根/common/hcr +
     conf.json 子系统集，**显式列举**——勿 GLOB 全目录，见 §5.4）；
   - FindPython3 conda 修复（见 §5.3）；
   - `make_torchcodec_sublibrary`：`USE_HPCC` 编译定义 + Linux DT_RPATH
     （`--disable-new-dtags`）；
   - NPP 库链接门控：`if(ENABLE_CUDA AND NOT HPCC_PATH)`；
   - FFmpeg 探测：`HPCC_PATH` 模式直接解析 `libavcodec.pc` 的 Version 字段
     （SDK 为 tar 解包形态、.pc 前缀路径无效，且**无需 pkg-config**）+ 手工
     include/link 接线；否则走上游 pkg-config 路径。
3. `version.txt`、README.md、AGENTS.md、mars/；删 `.github/`。

**运行时**：仅需 `HPCC_PATH` 环境变量（Mars torch 的 `USE_HPCC` 检测依赖它）。
产物 .so 内嵌 RPATH（ffmpeg/lib、torch/lib、hpcc/lib64）+ 显式 NEEDED
libruntime_cu/libhcruntime → **无需 LD_LIBRARY_PATH、无需 LD_PRELOAD**。

## 5. 已知问题与规避

1. **导入顺序敏感（Mars torch 环境，非本仓缺陷）**：现象——预导入
   `json`/`traceback`（及 numpy/torch）后，`import torchcodec` 再
   `from torchcodec.decoders import X` 报
   `ModuleNotFoundError: No module named 'torchcodec.decoders'`（torchcodec 已进
   sys.modules 但子模块解析失败；strace 显示完整导入序列已执行）。厂商 wheel（CRLF 源码）
   与本仓 wheel（LF 源码）均复现 → 与源码行尾无关，属 Mars torch 环境问题（与
   `torch._dynamo` 导入链的 polyfills 交互相关；无后台线程；按导入模式确定性复现）。
   **规避**：顶层 `import torchcodec` 置于最前，随后用
   `from torchcodec import decoders`（或属性访问 `torchcodec.decoders.X`）。
   本仓 mars/tests/ 脚本均已采用安全形态。
2. **torch Caffe2Config 的 CUDA 探测 vs cu-bridge**：现象——`find_package(Torch)` 经
   Caffe2Config 要求 CUDA 工具链；cu-bridge nvcc 不输出 CMake 可识别的版本标记、
   无 `nvvm/libdevice`，CMake 4.x `enable_language(CUDA)` 必败。规避——§4 的
   `torch::cudart` 守卫（勿删；torch 升级后若 cuda.cmake 守卫语义变化需复核）。
3. **conda python 的 FindPython3 Development 失败**：现象——conda python 报
   `Py_ENABLE_SHARED=0`/`LDLIBRARY=libpython3.12.a` 但仅分发 `.so` →
   `_Python3_INCLUDE_DIR`/`Python3_LIBRARY` NOTFOUND。规避——CMake 内探针注入缓存
   （§4 适配 2；对非 conda python 无副作用）。
4. **SDK include 集勿 GLOB 全目录**：现象——把 `$HPCC_PATH/include/*` 全部加入 include
   路径后，`include/thrust/limits.h` 会劫持 FFmpeg 头所 include 的标准 `<limits.h>`
   （extern "C" 内模板报错 "template with C linkage"）。规避——按 conf.json 的子系统集
   显式列举（§4）。
5. **SDK ffmpeg 命令行二进制的 X11 依赖**：`ffmpeg`/`ffprobe` 二进制缺
   libxcb-shm/shape/xfixes 运行库（系统 deb 解包补入 LD_LIBRARY_PATH 即可）——
   **仅影响命令行工具，不影响本库 .so 与 SDK FFmpeg 共享库**。
6. **libtorch_cuda 链接闭包缺 libruntime_cu（已知 mars-torch 问题）**：第三方 .so
   dlopen 失败的经典根因。本移植经 `torch::cudart` 守卫显式链接 libruntime_cu +
   libhcruntime（NEEDED 实证），**无需 LD_PRELOAD 三件套**。

## 6. 验证状态（真机实测，Mars GPU ×2 环境）

### 6.1 功能测试闭环（2026-12-25，runner 可复现门禁对象）

**一键入口**：`bash mars/tests/run_all.sh`（七步；`TC_UPSTREAM=1` 追加上游套件对拍）。
**最终实跑（2026-12-25，真机）**：**8/8 步骤 PASS，退出码 0**——

| 步骤 | 结果 |
|---|---|
| env_probe / import_probe（双方 venv） | PASS（版本 0.6.0+torchcodec0.6.0-hpcc3.10.2.6 / 厂商 0.6.0+f9d08ec） |
| functional_pytest（算子+函数 API 两类） | **33 passed**（test_decode_pipeline + test_api_surface） |
| upstream_suite（上游 test/ 套件，排除 test_ops.py） | **本移植 vs 厂商参照逐项一致：509 failed / 197 passed / 2 skipped**——失败为 SDK 基线属性（KI-TC-01 版本串解析 / KI-TC-02 golden 舍入带 / KI-TC-03 file-like），非移植缺口 |
| oracle_dual_track | **165 项检查 failures=0**（除版本串外全字段一致）+ stderr 零 HCR |
| golden_compare | max_abs_diff=3（≤3/255 swscale 舍入带），36 帧比对 |
| three_way | ffmpeg CLI 双流字节级一致（exact_elem_frac=1.000000）；torchvision 段条件化（venv 无 torchvision 自动跳过） |

**测试覆盖明细**（四态清单与逐项验证方式）：
- 算子（解码管线）：**17/20 = 85.0%** → 清单 `mars/reports/ops-coverage.md`
  （不支持 3：GPU 硬件解码 KI-TC-04 / file-like KI-TC-03 / 纯 fmt PCM WAV KI-TC-08；
  初判不支持 1：VPU 接入，不计分母）。
- 函数 API：**54/55 = 98.2%** → 清单 `mars/reports/api-coverage.md`
  （不支持 1：`create_from_file_like` KI-TC-03）。
- CLI / 服务 API / Web：本项目不涉及（不测、README 不留行）。
- 复现入口：`mars/tests/run_all.sh`（相对路径自检 `$HERE/../..`；退出码 0 = 无 FAIL）；
  单测/脚本用法见 `mars/tests/README.md`。

**解码吞吐基准**（绝对值 + SDK 同口径基线，2026-12-25 真机）：见 `mars/PERF.md`
与 `mars/benchmarks/results/decode_throughput.json`（nasa best 流 1975.5 frames/s
= 同 SDK ffmpeg CLI 基线 1492.1 的 1.32×；stream0 4087.3 vs 2592.3 = 1.58×）。

**双轨 oracle 探针明细（历史首跑 + 2026-12-25 复跑一致）**：
`compare_oracle_ours.py` **165 项检查，除版本字符串外全部一致**：

| 探针 | 内容 | 结果 |
|---|---|---|
| H.264（nasa_13013.mp4，双流容器） | 元数据/容器元数据/JSON 元数据、全 390 帧、批量/区间/索引/时间戳 seek、关键帧索引、NHWC、bytes 源 | sha256 + 字节级一致 |
| HEVC（h265_video.mp4） | 全 10 帧 + 各探针 | 一致 |
| AV1（av1_video.mkv，640×360×125 帧） | 全探针 | 一致 |
| 音频 AAC（mp4 内音轨，2×208896 float32） | get_all_samples | 一致 |
| 音频 PCM（sine_mono_s32.wav，1×64000） | get_all_samples | 一致 |
| file-like 源 | 双方同为上游 0.6.0 缺口报错（pybind 未导出 create_from_file_like） | 行为一致 |
| `device="cuda"` | 双方同为干净 RuntimeError（SDK FFmpeg 无 CUDA hwdevice） | 行为一致 |
| FFmpeg 版本面 | 双方均报 SDK n4.4.3（libavcodec 58.134.100 等） | 一致 |

**独立参考轨**：
- **vs ffmpeg CLI rawvideo**（同一 SDK FFmpeg 4.4.3，独立解复用/解码/缩放代码路径）：
  两条视频流均**字节级完全一致**（exact_frac=1.000000，max_diff=0；
  325×180×320 与 390×270×480）。
- **vs 上游 golden 参考帧**（test/resources，上游 CI 以 FFmpeg 4.3 生成、无损 BMP 中转）：
  H.264 双流（stream0 320×180 / stream3 480×270 各 16 帧）、HEVC、AV1 —— 
  **max_abs_diff ≤ 3/255**（帧索引精确对齐；差异为 FFmpeg 4.3↔4.4.3 swscale
  YUV→RGB 舍入级差别）。
- **vs torchvision 0.25 VideoReader**（pyav 14.2 后端 = av wheel 自带 FFmpeg 7.1，
  真跨大版本）：**YUV 平面位精确一致**（解码规范确定性成立）；RGB 输出
  exact_frac=0.425、max_diff=21、mean_diff=0.88 —— 差异全部来自 FFmpeg 7.x
  swscale 颜色空间处理与 4.4.x 的不同（YUV→RGB 阶段），非解码差异、非本移植缺陷。
- **多线程解码**：`num_ffmpeg_threads` 1 vs 4 → 输出完全一致（max_diff=0）。
- **seek 模式**：approximate vs exact @6.0s → 同一帧（pts 5.972633）。
- **stderr 零 HCR**：全部验证运行 stderr 无 HCR/hc_runtime 错误。
- **编码器冒烟**：AudioEncoder to_tensor/to_file（opus/aac/wav）可用；mp3 编码器
  SDK FFmpeg 未含（Codec not found，SDK 构建限制）。
- **wheel 安装**：`pip install` 规范化版本段解析/安装正常。

像素格式如实记录：解码输出 YUV420P（源格式）→ libswscale → RGB24（uint8 NCHW/NHWC）。
视频解码域无数值量化面（量化门控口径 N/A）。

### 6.2 审计记录

| 日期 | 场景 | 对象 | 结论 | 命中/误报定性 | 处理 |
|---|---|---|---|---|---|
| 2026-12-25 | 全树红线（推送前） | torchcodec-mars 工作树（main + 新增 mars/ 树） | **AUDIT PASS** | 首扫 1 条真命中：mars/PROMPT.md:45 字面罗列禁串词 → 改引用式表述（指向 mars-hpcc-github §0.1）；复扫零命中、无自然词误报放行项 | 修复后推送 |
| 2027-01-01 | 全树红线审计（README 规范化推送前） | docs/readme-standardize 分支树（README.md/README_CN.md 段落序号化 + 双语免责声明对齐） | **AUDIT PASS** | 六检查项零命中（禁串仅自然词误报已过滤） | 审计后提交推送 |

## 7. 已知限制/边界

1. **GPU 硬件解码不支持**：上游 NVDEC/CUDA 路径编译保留、运行时显式断言关闭；
   `device="cuda"` 干净报错（"Failed to create specified HW device"——SDK FFmpeg
   无 CUDA hwdevice；更深层为 NPP 断言）。VPU 硬件解码未接入：SDK FFmpeg 虽有
   `h264_htvid`/`hevc_htvid`/`av1_htvid` 等 VPU 解码器与 `ht` hwdevice，但接入需要
   FFmpeg 层 hwdevice 管线工作，超出本移植范围（厂商参照 wheel 亦无 VPU 集成，
   范围对齐）。CPU 软解为唯一支持路径。
2. **file-like 输入源**：上游 0.6.0 缺口（`core_pybind_ops` 未导出
   `create_from_file_like`），厂商 wheel 同状；用路径/bytes 替代。
3. **音频编码器codec 集合**受 SDK FFmpeg 构建限制（opus/aac/wav 可用；mp3 缺失）。
4. **元数据惰性**：流级 `decoder`/`pix_fmt`/`num_frames` 等字段在未 scan 前为 None
   （上游行为，双方一致）。
5. **跨 FFmpeg 大版本的 RGB 输出差异**：同一码流经不同 FFmpeg 大版本解码，YUV 位精确、
   RGB 可有 ≤21/255 级差异（颜色空间处理演进）；对像素级比对请固定 FFmpeg 构建
   （本移植 oracle 对齐即基于此：同 SDK FFmpeg → 字节级一致）。
6. **纯 fmt PCM WAV 解码**：SDK FFmpeg 4.4.3 音频路径对 16 字节纯 PCM fmt WAV
   （s16/s32 均含，CLI 自制标准文件亦复现）返回 0 通道帧报错；
   WAVE_FORMAT_EXTENSIBLE s32 与容器音轨正常；厂商参照同状（KI-TC-08）。
   规避：WAV 用 extensible 形态或容器格式。
7. 导入顺序敏感问题见 §5.1（环境级，非本仓缺陷）。

## 8. 相关技能

- `mars-hpcc-offline-build` —— 离线真卡编译底座 + 厂商 wheel 取证方法论（§7.2）
- `mars-hpcc-github` —— 仓库命名/README/AGENTS/Release 规范与推送审计
- `mars-hpcc-torchcodec` —— 项目专属约定（移植经验/构建口径/已知缺口）
- `mars-hpcc-dev-apps` —— VPU 视频编解码 API 与 FFmpeg 集成背景（§4/§5）
- `mars-hpcc-torchvision` —— 视频解码域背景（video_reader/FFmpeg 开关、hcjpeg 链）
