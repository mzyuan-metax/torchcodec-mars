# torchcodec-mars

[English](README.md)

## 1. 概述

TorchCodec 是 PyTorch 的视频与音频解码库：以 FFmpeg 为后端，把视频流/音频流解码为
PyTorch 张量，提供逐帧/按区间/按时间戳的随机访问、批量解码、采样器与流/容器元数据
提取。

本仓库将其源码级移植到 Mars HTHPCC 软件栈：

1. native 层为纯 C++ FFmpeg 绑定（g++ 直编，无 CUDA 内核），链接 SDK 自带 FFmpeg；
2. CPU 软解路径完整可用；
3. 上游的 NVIDIA GPU 解码路径（NVDEC/NPP）在本栈编译保留但运行时以显式断言关闭
   （诚实缺口——CPU 软解为唯一支持路径）。

> 上游源：[pytorch/torchcodec](https://github.com/pytorch/torchcodec)
> （BSD 3-Clause License）。

### 版本

| 分支 | 版本 | 特性要点 |
|---|---|---|
| `main` | 0.6.0 | 源码级移植基线；CPU 解码完整验证（双轨 oracle 对拍一致） |
| `0.6.0` | 0.6.0 | 与 `main` 同基线（树等价）；版本分支承载 |

> 发布标识（含 SDK 版本）见 [AGENTS.md](AGENTS.md) 与 tags；本节只记上游版本。

## 2. 特性

**支持**：
- CPU 视频解码（FFmpeg 软解）：H.264、HEVC、AV1 已实测；其余码流取决于 SDK FFmpeg 构建
- 音频解码：AAC（容器内音轨）、PCM WAV 已实测
- 随机访问：按帧索引 / 按时间戳（`get_frame_at` / `get_frame_played_at`）、区间与批量
  解码（`get_frames_at` / `get_frames_in_range` / `get_frames_played_*`）、关键帧索引
- 输出布局：NCHW / NHWC；uint8 像素张量（YUV→RGB 经 libswscale）
- 输入源：文件路径、bytes（file-like 源受上游 0.6.0 缺口限制，见下）
- 采样器（`torchcodec.samplers`）、流/容器/JSON 元数据提取
- 多线程解码参数（`num_ffmpeg_threads`，实测 1/4 线程输出逐位一致）、精确/近似两种
  seek 模式
- 实验性音频编码 API（`AudioEncoder.to_file` / `to_tensor`）：wav/opus/aac 已实测
  （取决于 SDK FFmpeg 所含编码器）

**不支持 / 已知限制**：
- GPU 硬件解码：`device="cuda"` 干净报错（SDK FFmpeg 无 CUDA hwdevice）；VPU 硬件
  解码未接入（超出移植范围；厂商参照 wheel 亦无 VPU 集成）。CPU 软解为唯一支持路径
- file-like 输入源：上游 0.6.0 缺口（pybind 层未导出 `create_from_file_like`）；
  用路径/bytes 替代
- mp3 音频编码器：SDK FFmpeg 构建未含（opus/aac/wav 可用）
- 纯 fmt PCM WAV 解码（s16/s32）：SDK FFmpeg 4.4.3 音频路径缺陷（0 通道帧；
  厂商参照同状）。用 WAVE_FORMAT_EXTENSIBLE s32 WAV 或容器格式替代（KI-TC-08）
- 元数据惰性：流级字段（如 `pix_fmt`、`num_frames`）未 scan 前为 None（上游行为）

## 3. 功能

- 视频/音频解码为 PyTorch 张量，服务 ML 数据管线
- 帧精确与基于时间戳的 seek，用于训练/推理数据加载
- 批量与采样 clip 提取（内置采样器）
- 元数据提取（流/容器/JSON），用于管线规划
- 实验性音频编码往返（wav/opus/aac）

**测试覆盖**（项目涉及的类别；`mars/tests/run_all.sh` 一键复现）：

| 覆盖类别 | 覆盖率 | 清单 |
|---|---|---|
| 算子（解码管线） | 17/20（85.0%） | [ops-coverage.md](mars/reports/ops-coverage.md) |
| 函数 API | 54/55（98.2%） | [api-coverage.md](mars/reports/api-coverage.md) |

交叉验证轨：

1. 双轨 oracle 对拍（厂商参照 wheel vs 本移植，同一脚本同一媒体）：165 项检查
   除版本字符串外全部一致；
2. 独立参考轨——SDK ffmpeg CLI rawvideo：两条视频流字节级一致；上游 golden
   参考帧：≤3/255（FFmpeg 4.3↔4.4.3 swscale 舍入带）；
3. 上游 pytest 套件在本移植与厂商参照 wheel 间结果逐项一致（509 failed /
   197 passed / 2 skipped——失败为 SDK 基线属性、非移植缺口，见
   [KNOWN-ISSUES.md](mars/docs/KNOWN-ISSUES.md) KI-TC-01/02/03）。

不支持项与原因逐条见各清单文件。

## 4. 提示词

复制以下提示词给 AI agent（完整版与约束见 [mars/PROMPT.md](mars/PROMPT.md)）：

```text
在 Mars HTHPCC 真机环境安装并验证 torchcodec-mars，按序执行、每步报告结果、失败即止：
1. 检测运行环境：Mars GPU 驱动 / HTHPCC SDK 在位检查；
2. 获取源码：git clone https://github.com/mzyuan-metax/torchcodec-mars.git；
3. 编译：按 AGENTS.md §4 设置 HPCC_PATH/ENABLE_CUDA/BUILD_VERSION 后
   python setup.py bdist_wheel；
4. 安装：pip install --no-index --find-links <wheelhouse> dist/torchcodec-*.whl；
5. 运行 Demo 并验证：export HPCC_PATH=<sdk>; python
   mars/samples/audio_decode_demo/decode_demo.py；随后 bash
   mars/tests/run_all.sh（预期退出码 0）。
```

## 5. 编译

```bash
export HPCC_PATH=/opt/hpcc
export ENABLE_CUDA=1
export TORCHCODEC_DISABLE_COMPILE_WARNING_AS_ERROR=ON
export I_CONFIRM_THIS_IS_NOT_A_LICENSE_VIOLATION=1
export BUILD_VERSION="$(cat version.txt)"
export MAX_JOBS=8
export CMAKE_PREFIX_PATH="$(python -c 'import pybind11; print(pybind11.get_cmake_dir())')"
python setup.py bdist_wheel
```

## 6. 验证

```bash
export HPCC_PATH=/opt/hpcc
bash mars/tests/run_all.sh                  # 七步 runner（退出码 0 = 无 FAIL）
TC_UPSTREAM=1 bash mars/tests/run_all.sh    # 追加上游 pytest 套件对拍
```

## 7. 运行（Demo）

```bash
export HPCC_PATH=/opt/hpcc
python mars/samples/audio_decode_demo/decode_demo.py
```

最小用法（CPU 软解）：

```python
import torchcodec  # 必须先导入（导入顺序纪律，AGENTS.md §5.1）
from torchcodec import decoders

dec = decoders.VideoDecoder("path/to/video.mp4")
frames = dec[0:10]                      # Tensor (10, C, H, W) uint8
batch = dec.get_frames_in_range(0, 10)  # FrameBatch: .data/.pts_seconds/.duration_seconds
```

Demo 案例清单：[mars/samples/README.md](mars/samples/README.md)。

## 8. Requirements

- **硬件**：Mars GPU 机器（Mars torch 栈的运行宿主；解码路径本身为 CPU 软解、
  不占卡）
- **软件**：HTHPCC SDK ≥ 3.10.2（验证实测基线见 AGENTS.md §1）；Python 3.12；
  Mars 版 torch（2.x 系）
- **FFmpeg**：SDK 自带（FFmpeg 4.x 系，libavcodec 58）

| 依赖 | 版本 |
|---|---|
| torch（Mars 版） | 2.x |
| numpy | ≥1.24 |
| pytest（仅测试） | ≥8.0 |

精确版本：[mars/requirements.txt](mars/requirements.txt)；离线安装脚本：
[mars/scripts/install_deps.sh](mars/scripts/install_deps.sh)。

## 9. Release

- tag `v0.6.0` + 预编译 wheel 附件——见
  [Releases 页](https://github.com/mzyuan-metax/torchcodec-mars/releases)。
- 许可：BSD 3-Clause（上游）；上游署名见 LICENSE 文件。

## Disclaimer / 免责声明

本仓库代码基于上游开源项目适配修改，仅供研究测试使用。运行产生的任何系统异常、GPU 硬件损坏、数据丢失等风险，均由使用者自行承担，仓库维护者不承担相关责任。使用即表示同意本声明。联系邮箱：labelnet@foxmail.com。

The code in this repository is adapted from upstream open-source projects for research and testing only. Users shall bear all risks including system exceptions, GPU hardware damage, data loss, etc. The maintainers are not liable for any damages. By using this code, you agree to this disclaimer. Contact: labelnet@foxmail.com.