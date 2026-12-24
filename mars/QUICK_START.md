# QUICK_START — 编译 / 验证 / 运行（详细步骤）

根目录 README 的「编译/验证/运行」三节只保留可复制代码块；完整步骤、环境
参数、排错见本文件。环境快照（SDK/驱动/toolchain/venv）见 [ENV.md](ENV.md)。

## 1. 编译（真机，离线）

**前置**：Python 3.12 venv（含 Mars 版 torch、cmake、ninja、pybind11、setuptools、
wheel、packaging、numpy）；Mars SDK（`/opt/hpcc`，含 FFmpeg）。

```bash
export HPCC_PATH=/opt/hpcc
export ENABLE_CUDA=1                                # 编译 CudaDeviceInterface（USE_HPCC 门控下为断言桩）
export TORCHCODEC_DISABLE_COMPILE_WARNING_AS_ERROR=ON
export I_CONFIRM_THIS_IS_NOT_A_LICENSE_VIOLATION=1  # 上游 setup.py 的 bdist_wheel 门禁
export BUILD_VERSION="0.6.0+torchcodec0.6.0-hpcc3.10.2.6"
export MAX_JOBS=16                                  # 16 核机建议 ≤8（共享机限核口径）
export CMAKE_PREFIX_PATH="$(python -c 'import pybind11; print(pybind11.get_cmake_dir())')"
python setup.py bdist_wheel
```

产物（`dist/`）：`torchcodec-0.6.0+torchcodec0.6.0.hpcc3.10.2.6-cp312-cp312-linux_x86_64.whl`
（文件名经 PEP 440 规范化，本地段 `-`→`.`）。native 三件套 SONAME：
`libtorchcodec_core4.so` / `libtorchcodec_custom_ops4.so` / `libtorchcodec_pybind_ops4.so`
（后缀 4 = libavcodec major 58 → FFmpeg 4.x 映射，上游机制）。

**构建形态**：纯 g++（C++17），无 CUDA 编译、无 cu-bridge。FFmpeg 取
`$HPCC_PATH/ffmpeg`（include/lib + pkgconfig 版本元数据）。

注意事项（详见 AGENTS.md §4/§5）：
- `torch::cudart` imported target 守卫勿删（绕过 CMake CUDA 探测 + 补全链接闭包）；
- SDK include 集显式列举（勿 GLOB——thrust/limits.h 劫持问题）；
- 共享机编译限核：`taskset -c 0-7 nice -n 10` + 调低 MAX_JOBS。

## 2. 安装

```bash
pip install --no-index --find-links <wheelhouse> dist/torchcodec-0.6.0+torchcodec0.6.0.hpcc3.10.2.6-cp312-cp312-linux_x86_64.whl
```

## 3. 验证（功能测试）

```bash
export HPCC_PATH=/opt/hpcc
bash mars/tests/run_all.sh                 # 七步 runner（详见 mars/tests/README.md）
TC_UPSTREAM=1 bash mars/tests/run_all.sh   # 追加上游 pytest 套件对拍
```

退出码 0 = 无 FAIL。日志落 `$TC_WORK/logs/`（默认 /tmp/tc-mars-test-out）。

**手工双轨对拍**（厂商参照 wheel oracle vs 本移植）：

```bash
# 厂商 venv（运行库闭包：torch/lib + xcb + htgpu_llvm/lib）
export LD_LIBRARY_PATH=<vendor-venv>/lib/python3.12/site-packages/torch/lib:<xcb-dir>:$HPCC_PATH/htgpu_llvm/lib
python mars/tests/validate_torchcodec.py /tmp/oracle-out
# 本移植 venv
export LD_LIBRARY_PATH=$HPCC_PATH/htgpu_llvm/lib
python mars/tests/validate_torchcodec.py /tmp/ours-out
python mars/tests/compare_oracle_ours.py /tmp/oracle-out /tmp/ours-out   # exit 0 = 全一致
```

## 4. 运行（Demo）

```bash
export HPCC_PATH=/opt/hpcc
python mars/samples/audio_decode_demo/decode_demo.py
```

Python 用法最小示例（CPU 软解）：

```python
import torchcodec  # 必须先导入（导入顺序纪律，AGENTS.md §5.1）
from torchcodec import decoders

dec = decoders.VideoDecoder("path/to/video.mp4")
frames = dec[0:10]          # Tensor (10, C, H, W) uint8
batch = dec.get_frames_in_range(0, 10)   # FrameBatch: .data/.pts_seconds/.duration_seconds
```

## 5. 排错速查

| 症状 | 处置 |
|---|---|
| `import torchcodec` 报 `libhtomp.so` 找不到 | `LD_LIBRARY_PATH` 加 `$HPCC_PATH/htgpu_llvm/lib` |
| 厂商 venv .so 加载失败（libtorch/xcb） | 同上 + venv torch/lib + xcb 库目录（ENV.md 有口径） |
| `from torchcodec.decoders import X` ModuleNotFoundError | 导入顺序敏感（KI-TC-06）：顶层 `import torchcodec` 置前 + `from torchcodec import decoders` |
| `import torchvision` 等报 `cannot import name 'hpcc' from 'torch._inductor.config'` | Mars torch inductor hpcc 导出补丁（venv 局部；见 mars-hpcc-offline-build 技能） |
| `device="cuda"` 报错 | 预期行为（KI-TC-04）：CPU 软解为唯一支持路径 |
| ffmpeg CLI 报 xcb 库缺失 | 仅影响命令行工具（AGENTS.md §5.5）；库级 .so 不受影响 |