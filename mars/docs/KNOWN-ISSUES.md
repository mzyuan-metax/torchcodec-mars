# KNOWN-ISSUES — torchcodec-mars 已知问题与规避

格式：现象 → 根因 → 规避 → 影响版本 → 是否上游缺陷 → 状态。
环境级问题（Mars torch 环境，非本仓缺陷）同样在此登记，与 AGENTS.md §5 互相引用。

## KI-TC-01 上游测试套件版本串解析不兼容 SDK FFmpeg（收集/运行期 ValueError）

- **现象**：`pytest test/` 中任何调用 `test/utils.py::get_ffmpeg_major_version()` 的
  用例报 `ValueError: invalid literal for int() with base 10: 'n4'`（test_ops.py 为
  收集期错误，test_encoders.py 等大量用例运行期失败）。
- **根因**：上游测试工具以 `int(ffmpeg_version.split(".")[0])` 解析版本主版本号；
  SDK FFmpeg 版本串带构建前缀（实测 `n4.4.3-59-g703ecb03cc-VERSION--build_data:...`），
  `int("n4")` 失败。**厂商参照 wheel 同 SDK 同状**（真机实测 vendor venv 同样 ValueError）
  → 属上游测试工具对版本串格式的假设与 SDK FFmpeg 构建的不兼容，非本移植缺陷。
- **规避**：runner 上游套件步骤排除 `test/test_ops.py`（收集期失败面）；其余用例的
  该 ValueError 失败按本条归因，不计为移植缺口。
- **影响版本**：0.6.0（SDK FFmpeg n4.4.3 环境）。
- **是否上游缺陷**：非上游代码缺陷——是上游 CI 假设（版本串 `X.Y.Z` 裸格式）与
  SDK FFmpeg 构建差异；上游若放宽解析可兼容。
- **状态**：已定性（待深挖：无——取证闭环）。

## KI-TC-02 上游套件像素级断言与 SDK FFmpeg 4.4.3 基线差异（swscale 舍入 ≤3/255）

- **现象**：上游套件 Linux CPU 路径 `assert_frames_equal` 要求与 golden 参考帧
  **逐位一致**（atol=0, rtol=0）；实测 ~43.7% 元素差、最大差 3/255 → 大量
  test_decoders/test_samplers 用例断言失败。
- **根因**：golden 参考帧由上游 CI 以 **FFmpeg 4.3** 生成（无损 BMP 中转）；本移植
  解码用 **SDK FFmpeg 4.4.3**——YUV→RGB swscale 颜色空间处理的版本间舍入差异。
  解码本体（YUV 平面）为规范确定性、位精确（vs torchvision/pyav 跨大版本实证，
  见 AGENTS.md §6）；差异全部在 swscale 阶段。**厂商参照 wheel 同 SDK 必同状**。
- **规避**：像素级比对以「同 SDK FFmpeg oracle 对拍（字节级一致）+ golden ≤3/255
  舍入带」为判据（runner 的 oracle_dual_track + golden_compare 两步即此口径）；
  上游套件的逐位断言失败按本条归因。
- **影响版本**：0.6.0（SDK FFmpeg 4.4.3 vs 上游 golden 生成基线 FFmpeg 4.3）。
- **是否上游缺陷**：非缺陷——跨 FFmpeg 构建的已知行为（上游文档亦声明不保证跨系统
  逐位一致）；基线不同所致。
- **状态**：已定性（取证闭环：oracle 字节级一致 + golden ≤3 带 + 跨版本归因三方互证）。

## KI-TC-03 file-like 输入源缺口（上游 0.6.0）

- **现象**：`VideoDecoder(file_object)` 报错（上游套件 file_like_* 参数化用例失败）。
- **根因**：上游 0.6.0 `core_pybind_ops` 未导出 `create_from_file_like`（Python 层
  `ops.create_from_file_like` 存在但底层符号缺失）。**厂商参照 wheel 同状**（oracle
  对拍中双方同为该报错，行为一致）。
- **规避**：用文件路径或 bytes 源替代。
- **影响版本**：0.6.0。
- **是否上游缺陷**：是上游 0.6.0 功能缺口（后续上游版本已补齐；本移植保持版本保真不回填）。
- **状态**：已定性（上游缺口，版本保真）。

## KI-TC-04 GPU 硬件解码不支持（诚实缺口，范围对齐）

- **现象**：`device="cuda"` 干净 RuntimeError（"Failed to create specified HW device"）；
  上游套件 cpu_and_cuda() 参数化中 cuda 侧用例失败。
- **根因**：SDK FFmpeg 无 CUDA hwdevice；上游 NVDEC/NPP 路径编译保留、运行时显式断言
  关闭（USE_HPCC 门控）。SDK FFmpeg 虽有 `h264_htvid`/`hevc_htvid`/`av1_htvid` VPU
  解码器与 `ht` hwdevice，但接入需 FFmpeg 层 hwdevice 管线工作，超出本移植范围；
  **厂商参照 wheel 亦无 VPU 集成**（范围对齐）。
- **规避**：CPU 软解为唯一支持路径。
- **影响版本**：0.6.0。
- **是否上游缺陷**：非——平台能力边界 + 移植范围决策。
- **状态**：初判不支持（待深挖：VPU hwdevice 管线接入可行性，需 FFmpeg 层工作；
  厂商参照亦未含，优先级低）。

## KI-TC-05 mp3 编码器缺失（SDK FFmpeg 构建限制）

- **现象**：`AudioEncoder(codec="mp3")` 报 Codec not found。
- **根因**：SDK FFmpeg 构建未含 mp3 编码器（opus/aac/wav 可用，实测）。
- **规避**：使用 opus/aac/wav。
- **影响版本**：0.6.0（SDK FFmpeg 构建相关）。
- **是否上游缺陷**：非——SDK 构建配置。
- **状态**：已定性。

## KI-TC-06 导入顺序敏感（Mars torch 环境，非本仓缺陷）

- **现象/根因/规避**：见 AGENTS.md §5.1（预导入 json/traceback 等后
  `from torchcodec.decoders import X` 失败；规避=顶层 `import torchcodec` 置前 +
  `from torchcodec import decoders`）。厂商 wheel 与本仓 wheel 均复现。
- **状态**：已规避（本仓全部测试/验证脚本采用安全形态；上游套件在 pytest 下
  实测收集与运行不受影响）。

## KI-TC-08 纯 PCM fmt WAV 解码缺陷（SDK FFmpeg 4.4.3 音频路径）

- **现象**：`AudioDecoder(*.wav)` 对 **16 字节纯 PCM fmt**（WAVE_FORMAT_PCM tag=1，
  含 s16 与 s32、含 SDK ffmpeg CLI 自制的标准文件）报 `RuntimeError: The frame has
  0 channels, expected 1. ... FFmpeg4 is known to fail here in some valid scenarios`；
  **40 字节 WAVE_FORMAT_EXTENSIBLE fmt（cbSize=22）的 s32 WAV 正常**（真机实测：
  仓库 sine_mono_s32.wav、CLI 自制 extensible s32 均解码成功）；容器内音轨
  （mp4/aac）正常。
- **根因**：SDK FFmpeg 4.4.3 的 wav 解复用/解码路径对纯 fmt PCM 返回 0 通道帧
  （错误信息自证"FFmpeg4 is known to fail here"）。**厂商参照 wheel 同 SDK 同状**
  （真机实测 vendor venv 同样报错）→ SDK/上游行为，非本移植缺陷。
- **规避**：WAV 用 WAVE_FORMAT_EXTENSIBLE 形态（s32）或容器格式（mp4/aac）；
  纯 fmt PCM WAV（s16/s32）暂不支持解码。注意：Python 标准库 `wave` 模块产出
  纯 fmt 头——本项目演示数据用手工构造的 extensible 头（生成代码见
  `mars/samples/audio_decode_demo/`，与已验证仓库文件字节布局一致）。
- **影响版本**：0.6.0（SDK FFmpeg 4.4.3）。
- **是否上游缺陷**：非上游 torchcodec 代码缺陷——SDK FFmpeg 4 构建行为；上游
  错误信息已提示升级 FFmpeg（本栈 SDK FFmpeg 版本固定）。
- **状态**：已定性（取证闭环：纯 fmt s16/s32 与 extensible s32 对照 + CLI 自制
  文件对照 + 厂商 venv 对照 + 容器音频对照）。演示数据相应改用 extensible s32
  （`mars/samples/audio_decode_demo/`）。

## KI-TC-07 元数据惰性字段（上游行为）

- **现象**：流级 `decoder`/`pix_fmt`/`num_frames` 等字段在未 scan 前为 None。
- **根因**：上游 0.6.0 行为（双方一致，oracle 对拍中元数据字典逐项相等）。
- **状态**：已定性（非缺陷，行为一致）。