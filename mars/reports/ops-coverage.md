# ops-coverage — 算子类（解码管线）覆盖清单

**覆盖率：17/20 = 85.0%**（支持 17 + 转支持 0）/（支持 + 转支持 + 不支持）；
「初判不支持」1 项不计入分母（待深挖）。

- 覆盖类别：**算子（解码管线）**——VideoDecoder/AudioDecoder 解码路径、帧提取、
  音频采样、访问路径互证。
- 验证方式：真机实测（mars/tests/run_all.sh 一键复现；判据 = 内部一致性互证 +
  厂商 oracle 字节级对拍 + golden 舍入带 + SDK ffmpeg CLI 独立路径字节级）。
- 四态定义见 mars-hpcc-github §5A；不支持原因逐条具体。

## 支持清单（✅ 17 项，真机实测通过）

| # | 项 | 说明 | 验证方式/结果 |
|---|---|---|---|
| 1 | H.264 全帧解码（best 流） | nasa_13013.mp4 stream3，390 帧 480×270 | pytest + oracle 全帧 sha256 一致 |
| 2 | H.264 stream0（双流容器） | 325 帧 320×180，stream_index 显式选择 | pytest + oracle 一致 |
| 3 | HEVC 全帧解码 | h265_video.mp4，10 帧 | pytest + oracle + golden |
| 4 | AV1 全帧解码 | av1_video.mkv，125 帧 640×360 | pytest + oracle + golden |
| 5 | 切片解码 `dec[0:N]` | Tensor (N,C,H,W) uint8 | 与全帧子段逐位一致 |
| 6 | 区间解码 get_frames_in_range | FrameBatch .data/.pts/.duration | 与全帧子段逐位一致 |
| 7 | 索引批量 get_frames_at | 任意索引列表 | 与全帧对应帧逐位一致 |
| 8 | 时间戳 seek（单帧/批量/区间） | get_frame_played_at / get_frames_played_at / get_frames_played_in_range | pts 单调 + 与全帧互证 |
| 9 | seek 模式 exact/approximate | 同时间戳 @6.0s | 双模式同帧（pts=5.972633） |
| 10 | 关键帧索引 | _get_key_frame_indices | 首帧为关键帧、单调、范围内 |
| 11 | NHWC 输出布局 | dimension_order="NHWC" | 与 NCHW permute 逐位一致 |
| 12 | bytes 输入源 | VideoDecoder(bytes) | 与路径源逐位一致 |
| 13 | 多线程解码 | num_ffmpeg_threads 1 vs 4 | 输出逐位一致（max_diff=0） |
| 14 | 容器/流/JSON 元数据 | metadata/get_container_metadata/get_json_metadata | oracle 字段一致 + JSON 可解析 |
| 15 | 音频 AAC 解码（mp4 音轨） | 2×208896 float32 @16kHz | oracle sha256 一致 |
| 16 | 音频 PCM 解码（wav） | 1×64000 float32 @16kHz | oracle sha256 一致 |
| 17 | 音频区间采样 | get_samples_played_in_range(0, 0.5) | 形状/采样数在帧对齐容差内 |

## 不支持清单（❌ 3 项，原因具体）

| # | 项 | 不支持原因 |
|---|---|---|
| 1 | GPU 硬件解码（device="cuda"） | SDK FFmpeg 无 CUDA hwdevice；上游 NVDEC/NPP 路径编译保留、USE_HPCC 门控下运行时显式断言关闭；厂商参照 wheel 同状（干净 RuntimeError，行为一致）。KI-TC-04 |
| 2 | file-like 输入源 | 上游 0.6.0 缺口：core_pybind_ops 未导出 create_from_file_like；厂商参照 wheel 同状（双方同为该报错）。版本保真不回填。KI-TC-03 |
| 3 | PCM WAV（纯 16 字节 fmt，s16/s32）解码 | SDK FFmpeg 4.4.3 音频路径对纯 fmt PCM WAV 返回 0 通道帧（CLI 自制标准文件亦复现；WAVE_FORMAT_EXTENSIBLE s32 与容器音轨正常）；厂商参照 wheel 同状。规避：WAV 用 extensible 形态。KI-TC-08 |

## 初判不支持（⏳ 待深挖，不计入分母）

| # | 项 | 初判依据 | 后续调研方向 |
|---|---|---|---|
| 1 | VPU 硬件解码接入 | SDK FFmpeg 含 h264_htvid/hevc_htvid/av1_htvid 解码器与 ht hwdevice，但接入需 FFmpeg 层 hwdevice 管线工作；厂商参照 wheel 亦无 VPU 集成（范围对齐） | FFmpeg hwdevice 管线可行性评估（优先级低，KI-TC-04） |

## 关联

- 测试代码：`mars/tests/test_decode_pipeline.py`（一键：`mars/tests/run_all.sh`）
- 问题台账：`mars/docs/KNOWN-ISSUES.md`（KI-TC-03/04/05）
- 上游套件可跑面：KI-TC-01（版本串解析）/KI-TC-02（golden 舍入带）——本移植 vs
  厂商参照结果逐项一致（509 failed / 197 passed / 2 skipped，基线属性）