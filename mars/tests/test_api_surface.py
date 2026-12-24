"""torchcodec-mars 公开 API 面测试（函数 API 类：torchcodec 0.6.0 公开接口）。

运行环境（真机，离线）：
  - 安装了本移植 wheel 的 venv（torchcodec 0.6.0+torchcodec0.6.0-hpcc3.10.2.6）
  - HPCC_PATH 已设置；测试媒体默认 <repo>/test/resources（TC_MEDIA 可覆盖）
  - 一键运行见同目录 run_all.sh

检查面 = torchcodec 0.6.0 的公开 API 契约：顶层导出、decoders/samplers/
encoders/_frame/_core 各模块的类与函数存在性 + 可调用性 + 关键数据类属性。
导入顺序纪律（AGENTS.md §5.1）：顶层 ``import torchcodec`` 置于最前。
"""

import dataclasses
import inspect
import os

import pytest
import torch

import torchcodec  # noqa: F401  (must be imported first — import-order discipline)
from torchcodec import decoders, samplers  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))  # mars/tests -> mars -> repo root
MEDIA = os.environ.get("TC_MEDIA", os.path.join(_REPO, "test", "resources"))
NASA = os.path.join(MEDIA, "nasa_13013.mp4")
WAV_S32 = os.path.join(MEDIA, "sine_mono_s32.wav")

need_media = pytest.mark.skipif(
    not os.path.isdir(MEDIA) or not os.path.exists(NASA),
    reason=f"test media not found under {MEDIA}",
)


# ---------------------------------------------------------------------------
# 版本与顶层导出
# ---------------------------------------------------------------------------


def test_version():
    assert isinstance(torchcodec.__version__, str)
    assert torchcodec.__version__.startswith("0.6.0")


def test_top_level_exports():
    for name in ("AudioSamples", "Frame", "FrameBatch", "decoders", "samplers"):
        assert hasattr(torchcodec, name), f"missing top-level export: {name}"


def test_frame_module_exports():
    from torchcodec import _frame

    for name in ("Frame", "FrameBatch", "AudioSamples"):
        assert hasattr(_frame, name), f"missing _frame export: {name}"


# ---------------------------------------------------------------------------
# decoders / samplers / encoders 模块面
# ---------------------------------------------------------------------------


def test_decoders_module_surface():
    for name in ("VideoDecoder", "AudioDecoder"):
        assert hasattr(decoders, name), f"missing decoders export: {name}"
        assert inspect.isclass(getattr(decoders, name))


def test_samplers_module_surface():
    expected = (
        "clips_at_random_indices",
        "clips_at_regular_indices",
        "clips_at_random_timestamps",
        "clips_at_regular_timestamps",
    )
    for name in expected:
        assert hasattr(samplers, name), f"missing samplers export: {name}"
        assert callable(getattr(samplers, name))


def test_encoders_module_surface():
    from torchcodec import encoders

    assert hasattr(encoders, "AudioEncoder")
    assert inspect.isclass(encoders.AudioEncoder)
    sig = inspect.signature(encoders.AudioEncoder.__init__)
    for p in ("samples", "sample_rate"):
        assert p in sig.parameters, f"AudioEncoder.__init__ missing param: {p}"
    # 格式选择：to_file 由文件扩展名决定；to_tensor 由 format 参数决定
    assert "dest" in inspect.signature(encoders.AudioEncoder.to_file).parameters
    assert "format" in inspect.signature(encoders.AudioEncoder.to_tensor).parameters
    for m in ("to_file", "to_tensor"):
        assert callable(getattr(encoders.AudioEncoder, m))


def test_core_module_surface():
    from torchcodec import _core

    for name in (
        "get_container_metadata",
        "get_container_metadata_from_header",
        "AudioStreamMetadata",
        "ContainerMetadata",
        "VideoStreamMetadata",
    ):
        assert hasattr(_core, name), f"missing _core export: {name}"
    from torchcodec._core import ops

    for name in (
        "get_ffmpeg_library_versions",
        "get_json_metadata",
        "get_frame_at_index",
        "get_frames_at_indices",
        "get_frames_in_range",
        "get_frames_by_pts",
        "get_next_frame",
        "seek_to_pts",
        "scan_all_streams_to_update_metadata",
        "add_video_stream",
        "add_audio_stream",
        "create_from_file",
        "create_from_bytes",
        "create_from_tensor",
        "create_from_file_like",
        "encode_audio_to_file",
        "encode_audio_to_tensor",
    ):
        assert hasattr(ops, name), f"missing _core.ops export: {name}"


def test_ffmpeg_library_versions():
    from torchcodec._core import ops

    v = ops.get_ffmpeg_library_versions()
    assert isinstance(v, dict)
    # SDK FFmpeg 链接面：核心库版本可见（值为 [major, minor, micro] 列表）
    for lib in ("libavcodec", "libavformat", "libavutil"):
        assert lib in v, f"missing ffmpeg lib version: {lib}"
        assert isinstance(v[lib], list) and len(v[lib]) == 3
    # ffmpeg_version 版本串（SDK 形态带构建前缀，如 nX.Y.Z-...）
    assert "ffmpeg_version" in v and isinstance(v["ffmpeg_version"], str)


def test_metadata_dataclasses():
    from torchcodec._core import _metadata

    for cls in ("StreamMetadata", "VideoStreamMetadata", "AudioStreamMetadata", "ContainerMetadata"):
        assert dataclasses.is_dataclass(getattr(_metadata, cls))


# ---------------------------------------------------------------------------
# 数据类与解码器实例方法契约（需媒体）
# ---------------------------------------------------------------------------


@need_media
def test_frame_batch_contract():
    dec = decoders.VideoDecoder(NASA)
    # 0.6.0 语义：__getitem__ 返回 Tensor；get_frames_* 返回 FrameBatch
    assert isinstance(dec[0], torch.Tensor)
    assert isinstance(dec[0:3], torch.Tensor)
    fb = dec.get_frames_in_range(0, 3)
    assert isinstance(fb, torchcodec.FrameBatch)
    for attr in ("data", "pts_seconds", "duration_seconds"):
        assert hasattr(fb, attr), f"FrameBatch missing attribute: {attr}"
    fr = dec.get_frame_at(0)
    assert isinstance(fr, torchcodec.Frame)
    for attr in ("data", "pts_seconds", "duration_seconds"):
        assert hasattr(fr, attr), f"Frame missing attribute: {attr}"


@need_media
def test_video_decoder_methods():
    dec = decoders.VideoDecoder(NASA)
    for m in (
        "get_frame_at",
        "get_frames_at",
        "get_frames_in_range",
        "get_frame_played_at",
        "get_frames_played_at",
        "get_frames_played_in_range",
    ):
        assert callable(getattr(dec, m, None)), f"VideoDecoder missing method: {m}"
    assert dec.metadata is not None
    assert callable(dec.__len__) and len(dec) > 0


@need_media
def test_audio_decoder_methods():
    dec = decoders.AudioDecoder(WAV_S32)
    assert callable(dec.get_all_samples)
    assert callable(dec.get_samples_played_in_range)
    s = dec.get_all_samples()
    assert isinstance(s, torchcodec.AudioSamples)
    assert hasattr(s, "sample_rate")
    # 区间采样（功能调用）：[0, 0.5)s @16kHz → ~8000 采样
    s2 = dec.get_samples_played_in_range(0.0, 0.5)
    assert isinstance(s2, torchcodec.AudioSamples)
    assert s2.data.dim() == 2
    assert 0 < s2.data.shape[1] <= 8000 + 1024  # 帧对齐容差


@need_media
def test_container_metadata_from_header():
    from torchcodec import _core

    cm = _core.get_container_metadata_from_header(NASA)
    assert isinstance(cm, _core.ContainerMetadata)
    assert len(cm.streams) >= 1


@need_media
def test_scan_and_pts_probe_ops():
    # _core ops 直探：scan（元数据刷新）与 pts 等值探针
    from torchcodec._core import ops

    dec = decoders.VideoDecoder(NASA)
    ops.scan_all_streams_to_update_metadata(dec._decoder)  # 不抛错即可
    ok = ops._test_frame_pts_equality(
        dec._decoder, frame_index=0, pts_seconds_to_test=0.0
    )
    assert ok in (True, False)  # 探针语义：返回 bool（不崩即可判定链路通）


@need_media
def test_sampler_integration():
    dec = decoders.VideoDecoder(NASA)
    fb = samplers.clips_at_regular_indices(
        dec, num_clips=2, num_frames_per_clip=3, num_indices_between_frames=1
    )
    assert isinstance(fb, torchcodec.FrameBatch)
    # clip 批量语义：(num_clips, num_frames_per_clip, C, H, W)
    assert fb.data.dim() == 5
    assert fb.data.shape[0] == 2 and fb.data.shape[1] == 3
    fb2 = samplers.clips_at_regular_timestamps(
        dec, seconds_between_clip_starts=1.0, num_frames_per_clip=2
    )
    assert isinstance(fb2, torchcodec.FrameBatch)
    # 时间戳采样：~13s 媒体 @1.0s 间隔 → clip 数由媒体时长决定（>=1）
    assert fb2.data.dim() == 5
    assert fb2.data.shape[0] >= 1 and fb2.data.shape[1] == 2
    # 随机采样（定种子可复现）
    torch.manual_seed(0)
    fb3 = samplers.clips_at_random_indices(
        dec, num_clips=2, num_frames_per_clip=2, num_indices_between_frames=1
    )
    assert isinstance(fb3, torchcodec.FrameBatch)
    assert fb3.data.dim() == 5 and fb3.data.shape[0] == 2
    torch.manual_seed(0)
    fb4 = samplers.clips_at_random_timestamps(
        dec, num_clips=1, num_frames_per_clip=2
    )
    assert isinstance(fb4, torchcodec.FrameBatch)
    assert fb4.data.dim() == 5 and fb4.data.shape[1] == 2


@need_media
def test_get_frames_played_variants():
    dec = decoders.VideoDecoder(NASA)
    fb = dec.get_frames_played_at([1.0, 2.0])
    assert fb.data.shape[0] == 2
    fb2 = dec.get_frames_played_in_range(1.0, 3.0)
    assert fb2.data.shape[0] >= 1
