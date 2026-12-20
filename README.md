# torchcodec-mars

## 概述

TorchCodec 是 PyTorch 的视频（与音频）解码库：以 FFmpeg 为后端，把视频流解码为
PyTorch 张量，提供逐帧/按区间/按时间戳的随机访问、批量解码、采样器与流/容器元数据
提取，是 PyTorch 生态中推荐的视频输入方案。本仓库将其移植到 Mars HTHPCC 软件栈：
native 层为纯 C++ FFmpeg 绑定（g++ 直编，无 CUDA 内核），链接 SDK 自带 FFmpeg，
CPU 软解路径完整可用；上游的 NVIDIA GPU 解码路径（NVDEC/NPP）在本栈无对应硬件
接口，编译保留但运行时以显式断言关闭（诚实缺口，详见 AGENTS.md）。

> 上游源：[pytorch/torchcodec](https://github.com/pytorch/torchcodec)（BSD 3-Clause License）。
> **Mars 版本**：`torchcodec0.6.0-hpcc3.10.2.6`——本仓发布版本标识；其余版本线信息见
> tags 与 [AGENTS.md](AGENTS.md)。

## 特性

**支持**：
- CPU 视频解码（FFmpeg 软解）：H.264、HEVC、AV1 已实测；其余码流取决于 SDK FFmpeg 构建
- 音频解码：AAC（容器内音轨）、PCM WAV 已实测
- 随机访问：按帧索引 / 按时间戳（`get_frame_at` / `get_frame_played_at`）、区间与批量解码
  （`get_frames_at` / `get_frames_in_range` / `get_frames_played_*`）、关键帧索引
- 输出布局：NCHW / NHWC；uint8 像素张量（YUV→RGB 经 libswscale）
- 输入源：文件路径、bytes（file-like 源受上游 0.6.0 缺口限制，见下）
- 采样器（`torchcodec.samplers`）、流/容器/JSON 元数据提取
- 多线程解码参数（`num_ffmpeg_threads`，实测 1/4 线程输出逐位一致）、精确/近似两种 seek 模式
- 实验性音频编码 API（`AudioEncoder.to_file` / `to_tensor`）：opus/aac/wav 已实测可用
  （取决于 SDK FFmpeg 所含编码器；mp3 编码器缺失）

**不支持 / 已知限制**：
- GPU 硬件解码：上游 NVDEC/CUDA 路径编译保留、运行时显式断言关闭（`device="cuda"` 干净报错）；
  VPU 硬件解码未接入（厂商参照 wheel 亦无 VPU 集成，范围对齐）——CPU 软解为唯一支持路径
- file-like 输入源：上游 0.6.0 缺口（pybind 模块未导出 `create_from_file_like`），
  与厂商参照 wheel 行为一致；请用路径或 bytes
- 视频解码域无数值量化面（N/A）；像素格式如实记录：解码输出 YUV420P → libswscale → RGB24

**分支与版本特性**：

| 分支 | 版本 | 特性要点 |
|---|---|---|
| `main` | 0.6.0 | 当前版本线：CPU FFmpeg 解码全功能 + USE_HPCC 门控适配 |
| `0.6.0` | 0.6.0 | 与 main 同内容（版本分支） |

## 编译

前置条件：HTHPCC SDK（`/opt/hpcc`，含 SDK FFmpeg）+ 一个装有 Mars 版 torch 与
cmake/ninja/pybind11 的 Python 3.12 venv（完整环境与适配说明在 AGENTS.md）。

```bash
export HPCC_PATH=/opt/hpcc
export ENABLE_CUDA=1
export TORCHCODEC_DISABLE_COMPILE_WARNING_AS_ERROR=ON
export I_CONFIRM_THIS_IS_NOT_A_LICENSE_VIOLATION=1
export BUILD_VERSION="0.6.0+torchcodec0.6.0-hpcc3.10.2.6"
python setup.py bdist_wheel
```

产物：`dist/torchcodec-0.6.0+torchcodec0.6.0.hpcc3.10.2.6-cp312-cp312-linux_x86_64.whl`
（setuptools 对本地版本段做 PEP 440 规范化：`-` → `.`）。

完整构建环境、依赖与实机注意事项见 [AGENTS.md](AGENTS.md)。

## 验证

```bash
python verification/validate_torchcodec.py <out_dir>          # 探针 + 帧转储
python verification/compare_oracle_ours.py <oracle_out> <ours_out>  # 双轨对比
python verification/golden_compare.py <validate_out_dir>      # vs 上游 golden 参考帧
python verification/three_way_compare.py                      # vs ffmpeg CLI / torchvision
```

测试条件：Mars GPU 机器；运行需 `HPCC_PATH` 环境变量（Mars torch 要求）；测试数据为
上游 `test/resources`（H.264/HEVC/AV1 视频 + AAC/PCM 音频 + golden 参考帧）。
逐项验证数据在 AGENTS.md「验证状态」。

## 运行

```bash
pip install torchcodec-0.6.0+torchcodec0.6.0.hpcc3.10.2.6-cp312-cp312-linux_x86_64.whl
```

```python
import torchcodec  # 先导入顶层包（导入顺序注意见 AGENTS.md）
from torchcodec import decoders

dec = decoders.VideoDecoder("video.mp4")
frames = dec[0:10]              # [N, C, H, W] uint8，NCHW
frame = dec.get_frame_at(3)     # 单帧（.data / .pts_seconds）
meta = dec.metadata             # 流级元数据
```

- Demo 案例：`verification/` 下四个脚本（解码探针、双轨对比、golden 对比、三方对比）
- 模型：无模型依赖（纯解码库）；常与训练/推理管线的数据加载环节配合
- 算子性能：解码吞吐属 FFmpeg 软解性能范畴，非本移植的量化面

## Release 情况

各版本以 tag 发布（`v0.6.0`），预编译 wheel 见附件；见 [Releases](../../releases) 页。
许可与引用：见 [LICENSE](LICENSE)（BSD 3-Clause License，Copyright Meta）；
若对您的研究有帮助，请引用原始工作（上游仓库 bibtex 见其官网文档）。

## Disclaimer / 免责声明

本仓库代码基于上游开源项目适配修改，仅供研究测试使用。运行产生的任何系统异常、GPU 硬件损坏、数据丢失等风险，均由使用者自行承担，仓库维护者不承担相关责任。使用即表示同意本声明。联系邮箱：labelnet@foxmail.com。

The code in this repository is adapted from upstream open-source projects for research and testing only. Users shall bear all risks including system exceptions, GPU hardware damage, data loss, etc. The maintainers are not liable for any damages. By using this code, you agree to this disclaimer. Contact: labelnet@foxmail.com.