# torchcodec-mars

[中文版](README_CN.md)

## 1. Overview

TorchCodec is PyTorch's video and audio decoding library: backed by FFmpeg, it
decodes video and audio streams into PyTorch tensors, offering per-frame,
range-based, and timestamp-based random access, batch decoding, samplers, and
stream/container metadata extraction.

This repository ports it to the Mars HTHPCC software stack at source level:

1. The native layer is a pure C++ FFmpeg binding (direct g++ compilation, no
   CUDA kernels) linking the SDK's bundled FFmpeg;
2. The CPU software-decode path is fully functional;
3. The upstream NVIDIA GPU decode paths (NVDEC/NPP) are kept compiled but
   explicitly asserted off at runtime on this stack (honest gap — CPU software
   decode is the only supported path).

> Upstream source: [pytorch/torchcodec](https://github.com/pytorch/torchcodec)
> (BSD 3-Clause License).

### Versions

| Branch | Version | Highlights |
|---|---|---|
| `main` | 0.6.0 | Source-level port baseline; CPU decode fully validated (dual-track oracle parity) |
| `0.6.0` | 0.6.0 | Same baseline as `main` (tree-identical); version branch carrier |

> Release identifiers (including SDK versions) live in [AGENTS.md](AGENTS.md)
> and tags; this section records upstream versions only.

## 2. Features

**Supported**:
- CPU video decode (FFmpeg software decode): H.264, HEVC, AV1 validated; other
  bitstreams depend on the SDK FFmpeg build
- Audio decode: AAC (in-container audio track) and PCM WAV validated
- Random access: by frame index / by timestamp (`get_frame_at` /
  `get_frame_played_at`), range and batch decode (`get_frames_at` /
  `get_frames_in_range` / `get_frames_played_*`), key-frame indices
- Output layouts: NCHW / NHWC; uint8 pixel tensors (YUV→RGB via libswscale)
- Input sources: file path, bytes (file-like sources limited by an upstream
  0.6.0 gap — see below)
- Samplers (`torchcodec.samplers`), stream/container/JSON metadata extraction
- Multi-threaded decode parameter (`num_ffmpeg_threads`; outputs bit-identical
  across 1/4 threads), exact and approximate seek modes
- Experimental audio encoding API (`AudioEncoder.to_file` / `to_tensor`):
  wav/opus/aac validated (depends on encoders present in the SDK FFmpeg build)

**Not supported / known limitations**:
- GPU hardware decode: `device="cuda"` raises a clean error (no CUDA hwdevice
  in the SDK FFmpeg); VPU hardware decode not integrated (out of scope; the
  vendor reference wheel likewise has no VPU integration). CPU software decode
  is the only supported path
- file-like input sources: upstream 0.6.0 gap (`create_from_file_like` not
  exported at the pybind layer); use path/bytes instead
- mp3 audio encoder: not present in the SDK FFmpeg build (opus/aac/wav work)
- Plain-fmt PCM WAV decode (s16/s32): SDK FFmpeg 4.4.3 audio-path defect
  (0-channel frames; vendor reference likewise). Use WAVE_FORMAT_EXTENSIBLE
  s32 WAV or container formats (KI-TC-08)
- Lazy metadata: stream-level fields (e.g. `pix_fmt`, `num_frames`) are None
  until a scan is performed (upstream behavior)

## 3. Functionality

- Decode videos/audios into PyTorch tensors for ML data pipelines
- Frame-exact and timestamp-based seeking for training/inference data loading
- Batch and sampled clip extraction via built-in samplers
- Metadata extraction (streams, containers, JSON) for pipeline planning
- Experimental audio encoding round-trips (wav/opus/aac)

**Test coverage** (categories this project involves; one-click reproducible
via `mars/tests/run_all.sh`):

| Coverage category | Coverage | List |
|---|---|---|
| Operators (decode pipeline) | 17/20 (85.0%) | [ops-coverage.md](mars/reports/ops-coverage.md) |
| Function API | 54/55 (98.2%) | [api-coverage.md](mars/reports/api-coverage.md) |

Cross-validation tracks:

1. Dual-track oracle parity (vendor reference wheel vs this port, same
   script and media): 165 checks identical except version strings;
2. Independent reference — SDK ffmpeg CLI rawvideo: byte-exact on both video
   streams; upstream golden frames: within ≤3/255 (FFmpeg 4.3↔4.4.3 swscale
   rounding band);
3. Upstream pytest suite is baseline-identical between this port and the
   vendor reference wheel (509 failed / 197 passed / 2 skipped — failures
   are SDK-baseline properties, not port gaps; see
   [KNOWN-ISSUES.md](mars/docs/KNOWN-ISSUES.md) KI-TC-01/02/03).

Unsupported items and reasons are listed per category in the coverage files.

## 4. Prompt

Copy the following prompt to an AI agent (full version and constraints in
[mars/PROMPT.md](mars/PROMPT.md)):

```text
Install and validate torchcodec-mars on a Mars HTHPCC real machine, executing
in order and reporting each step, stopping on failure:
1. Check the runtime environment: Mars GPU driver / HTHPCC SDK in place;
2. Get the sources: git clone https://github.com/mzyuan-metax/torchcodec-mars.git;
3. Build: set HPCC_PATH/ENABLE_CUDA/BUILD_VERSION per AGENTS.md §4, then
   python setup.py bdist_wheel;
4. Install: pip install --no-index --find-links <wheelhouse> dist/torchcodec-*.whl;
5. Run the demo and validate: export HPCC_PATH=<sdk>; python
   mars/samples/audio_decode_demo/decode_demo.py; then bash
   mars/tests/run_all.sh (expect exit 0).
```

## 5. Build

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

## 6. Validation

```bash
export HPCC_PATH=/opt/hpcc
bash mars/tests/run_all.sh                  # seven-step runner (exit 0 = no FAIL)
TC_UPSTREAM=1 bash mars/tests/run_all.sh    # + upstream pytest suite parity check
```

## 7. Run (Demo)

```bash
export HPCC_PATH=/opt/hpcc
python mars/samples/audio_decode_demo/decode_demo.py
```

Minimal usage (CPU software decode):

```python
import torchcodec  # import first (import-order discipline, AGENTS.md §5.1)
from torchcodec import decoders

dec = decoders.VideoDecoder("path/to/video.mp4")
frames = dec[0:10]                      # Tensor (10, C, H, W) uint8
batch = dec.get_frames_in_range(0, 10)  # FrameBatch: .data/.pts_seconds/.duration_seconds
```

Demo case list: [mars/samples/README.md](mars/samples/README.md).

## 8. Requirements

- **Hardware**: Mars GPU machine (runtime host for the Mars torch stack; the
  decode path itself is CPU software decode and does not occupy the GPU)
- **Software**: HTHPCC SDK ≥ 3.10.2 (validated baseline in AGENTS.md §1);
  Python 3.12; Mars build of torch (2.x series)
- **FFmpeg**: bundled with the SDK (FFmpeg 4.x series, libavcodec 58)

| Dependency | Version |
|---|---|
| torch (Mars build) | 2.x |
| numpy | ≥1.24 |
| pytest (tests only) | ≥8.0 |

Exact versions: [mars/requirements.txt](mars/requirements.txt); offline
installer: [mars/scripts/install_deps.sh](mars/scripts/install_deps.sh).

## 9. Release

- Tag `v0.6.0` with a prebuilt wheel attachment — see the
  [Releases page](https://github.com/mzyuan-metax/torchcodec-mars/releases).
- License: BSD 3-Clause (upstream); upstream attribution in the LICENSE file.

## Disclaimer / 免责声明

本仓库代码基于上游开源项目适配修改，仅供研究测试使用。运行产生的任何系统异常、GPU 硬件损坏、数据丢失等风险，均由使用者自行承担，仓库维护者不承担相关责任。使用即表示同意本声明。联系邮箱：labelnet@foxmail.com。

The code in this repository is adapted from upstream open-source projects for research and testing only. Users shall bear all risks including system exceptions, GPU hardware damage, data loss, etc. The maintainers are not liable for any damages. By using this code, you agree to this disclaimer. Contact: labelnet@foxmail.com.