# api-coverage — 函数 API 类覆盖清单（torchcodec 0.6.0 公开 API 面）

**覆盖率：54/55 = 98.2%**（支持 54 + 转支持 0）/（支持 + 转支持 + 不支持）；
无「初判不支持」项。

- 覆盖类别：**函数 API**——torchcodec 公开 API 面（顶层导出、decoders/samplers/
  encoders/_frame/_core 模块、解码器/编码器方法契约）。
- 验证方式：真机实测（mars/tests/test_api_surface.py + test_decode_pipeline.py，
  一键：mars/tests/run_all.sh）。验证强度分三档并在逐条注明：
  **功能调用**（测试中实际调用并断言结果）/ **契约**（实例化+属性契约）/
  **存在+签名**（模块面/签名检查）。
- CLI / 服务 API / Web 界面：本项目不涉及（整类不测，README 不留占位）。

## A. Python 公开 API（✅ 32 项）

| # | API | 状态 | 验证方式 |
|---|---|---|---|
| 1 | `torchcodec.__version__` | 支持 | 功能调用（版本串断言） |
| 2 | `torchcodec.decoders` | 支持 | 契约（模块导入安全形态） |
| 3 | `torchcodec.samplers` | 支持 | 契约（模块导入） |
| 4 | `torchcodec.Frame` | 支持 | 契约（类型判定） |
| 5 | `torchcodec.FrameBatch` | 支持 | 契约（.data/.pts_seconds/.duration_seconds） |
| 6 | `torchcodec.AudioSamples` | 支持 | 契约（.data/.sample_rate） |
| 7 | `decoders.VideoDecoder` | 支持 | 功能调用（全解码/各访问路径） |
| 8 | `decoders.AudioDecoder` | 支持 | 功能调用（get_all_samples 等） |
| 9 | `VideoDecoder.__len__` | 支持 | 功能调用 |
| 10 | `VideoDecoder.__getitem__`（int/slice） | 支持 | 功能调用（Tensor 语义，0.6.0） |
| 11 | `VideoDecoder.metadata` | 支持 | 功能调用（字段断言） |
| 12 | `VideoDecoder.get_frame_at` | 支持 | 功能调用 |
| 13 | `VideoDecoder.get_frames_at` | 支持 | 功能调用 |
| 14 | `VideoDecoder.get_frames_in_range` | 支持 | 功能调用 |
| 15 | `VideoDecoder.get_frame_played_at` | 支持 | 功能调用 |
| 16 | `VideoDecoder.get_frames_played_at` | 支持 | 功能调用 |
| 17 | `VideoDecoder.get_frames_played_in_range` | 支持 | 功能调用 |
| 18 | `AudioDecoder.metadata` | 支持 | 功能调用（oracle 探针 mdump 一致） |
| 19 | `AudioDecoder.get_all_samples` | 支持 | 功能调用 |
| 20 | `AudioDecoder.get_samples_played_in_range` | 支持 | 功能调用 |
| 21 | `samplers.clips_at_regular_indices` | 支持 | 功能调用（集成断言） |
| 22 | `samplers.clips_at_regular_timestamps` | 支持 | 功能调用（集成断言） |
| 23 | `samplers.clips_at_random_indices` | 支持 | 功能调用（定种子） |
| 24 | `samplers.clips_at_random_timestamps` | 支持 | 功能调用（定种子） |
| 25 | `encoders.AudioEncoder` | 支持 | 功能调用（构造+签名） |
| 26 | `AudioEncoder.to_file` | 支持 | 功能调用（wav/opus/aac 冒烟；mp3 缺失=KI-TC-05） |
| 27 | `AudioEncoder.to_tensor` | 支持 | 功能调用（wav，1D uint8 字节） |
| 28 | `_core.get_container_metadata` | 支持 | 功能调用 |
| 29 | `_core.get_container_metadata_from_header` | 支持 | 功能调用 |
| 30 | `_core.ContainerMetadata / VideoStreamMetadata / AudioStreamMetadata` | 支持 | 契约（dataclass 判定）+ 功能使用 |
| 31 | `_frame` 模块导出（Frame/FrameBatch/AudioSamples） | 支持 | 存在+签名 |
| 32 | `decoders` 模块导出（VideoDecoder/AudioDecoder） | 支持 | 存在+签名 |

## B. `_core.ops` 符号（23 项：✅ 22 / ❌ 1）

| # | 符号 | 状态 | 验证方式 |
|---|---|---|---|
| 1 | `get_ffmpeg_library_versions` | 支持 | 功能调用（五库版本+版本串） |
| 2 | `get_json_metadata` | 支持 | 功能调用（JSON 可解析+oracle 一致） |
| 3 | `scan_all_streams_to_update_metadata` | 支持 | 功能调用（不抛错） |
| 4 | `_test_frame_pts_equality` | 支持 | 功能调用（探针返回 bool） |
| 5 | `create_from_file` | 支持 | 间接（路径源解码全路径） |
| 6 | `create_from_bytes` | 支持 | 间接（bytes 源解码） |
| 7 | `_get_key_frame_indices` | 支持 | 间接（关键帧索引探针） |
| 8 | `get_frame_at_index` | 支持 | 间接（get_frame_at 底层） |
| 9 | `get_frames_at_indices` | 支持 | 间接（get_frames_at 底层） |
| 10 | `get_frames_in_range` | 支持 | 间接（get_frames_in_range 底层） |
| 11 | `get_frames_by_pts` | 支持 | 间接（get_frames_played_at 底层） |
| 12 | `get_frames_by_pts_in_range` | 支持 | 间接（get_frames_played_in_range 底层） |
| 13 | `get_frames_by_pts_in_range_audio` | 支持 | 间接（音频区间采样底层） |
| 14 | `seek_to_pts` | 支持 | 间接（seek 路径底层） |
| 15 | `get_next_frame` | 支持 | 间接（解码迭代底层） |
| 16 | `get_frame_at_pts` | 支持 | 存在+签名 |
| 17 | `add_video_stream` | 支持 | 存在+签名 |
| 18 | `add_audio_stream` | 支持 | 存在+签名 |
| 19 | `create_from_tensor` | 支持 | 存在+签名 |
| 20 | `encode_audio_to_file` | 支持 | 间接（AudioEncoder.to_file 底层） |
| 21 | `encode_audio_to_tensor` | 支持 | 间接（AudioEncoder.to_tensor 底层） |
| 22 | `_add_video_stream` | 支持 | 存在+签名 |
| 23 | `create_from_file_like` | **不支持** | 上游 0.6.0 缺口：pybind 未导出该符号，调用即报错；厂商参照 wheel 同状（KI-TC-03） |

## 关联

- 测试代码：`mars/tests/test_api_surface.py`（一键：`mars/tests/run_all.sh`）
- 问题台账：`mars/docs/KNOWN-ISSUES.md`（KI-TC-03）