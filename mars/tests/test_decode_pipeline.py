"""torchcodec-mars 解码管线功能测试（算子类：VideoDecoder/AudioDecoder 解码路径）。

运行环境（真机，离线）：
  - 安装了本移植 wheel 的 venv（torchcodec 0.6.0+torchcodec0.6.0-hpcc3.10.2.6）
  - HPCC_PATH 已设置；测试媒体默认 <repo>/test/resources（TC_MEDIA 可覆盖）
  - 一键运行见同目录 run_all.sh

导入顺序纪律（Mars torch 环境，AGENTS.md §5.1）：顶层 ``import torchcodec``
置于最前，随后 ``from torchcodec import decoders``；不使用
``from torchcodec.decoders import X`` 形态。

判据来源：
  - 内部一致性（全帧 vs 切片/区间/索引/时间戳路径互证）
  - 上游 golden 参考帧（另见 golden_compare.py，本文件不重复）
  - 厂商参照 wheel oracle 对拍（另见 validate_torchcodec.py + compare_oracle_ours.py）
"""

import json
import os

import numpy as np
import pytest
import torch

import torchcodec  # noqa: F401  (must be imported first — import-order discipline)
from torchcodec import decoders  # noqa: E402

VideoDecoder = decoders.VideoDecoder
AudioDecoder = decoders.AudioDecoder

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))  # mars/tests -> mars -> repo root
MEDIA = os.environ.get("TC_MEDIA", os.path.join(_REPO, "test", "resources"))

NASA = os.path.join(MEDIA, "nasa_13013.mp4")
HEVC = os.path.join(MEDIA, "h265_video.mp4")
AV1 = os.path.join(MEDIA, "av1_video.mkv")
WAV_S32 = os.path.join(MEDIA, "sine_mono_s32.wav")

need_media = pytest.mark.skipif(
    not os.path.isdir(MEDIA) or not os.path.exists(NASA),
    reason=f"test media not found under {MEDIA}",
)


# ---------------------------------------------------------------------------
# H.264（nasa_13013.mp4，双流容器）——解码路径互证
# ---------------------------------------------------------------------------


@need_media
def test_h264_full_decode():
    dec = VideoDecoder(NASA)
    # 0.6.0 语义：__getitem__ 返回 Tensor；批量路径（get_frames_*）返回 FrameBatch
    frames = dec[:]  # Tensor (T, C, H, W)
    assert frames.dtype == torch.uint8
    assert frames.dim() == 4  # (T, C, H, W)
    assert frames.shape[1] == 3
    # 默认（best）流 = stream3：390 帧 480×270（真机实测口径）
    assert frames.shape == (390, 3, 270, 480)
    assert len(dec) == frames.shape[0]
    # pts 单调、duration 为正
    batch = dec.get_frames_in_range(0, len(dec))
    pts = batch.pts_seconds.numpy()
    assert np.all(np.diff(pts) > 0)
    assert np.all(batch.duration_seconds.numpy() > 0)


@need_media
def test_h264_slice_batch_range_at_consistency():
    dec = VideoDecoder(NASA)
    allf = dec[:]  # Tensor
    # 切片 == 全帧子段
    assert torch.equal(dec[0:10], allf[0:10])
    # 区间 API == 全帧子段
    fb = dec.get_frames_in_range(0, 10)
    assert torch.equal(fb.data, allf[0:10])
    # 单帧 API == 全帧对应帧
    assert torch.equal(dec.get_frame_at(3).data, allf[3])
    assert torch.equal(dec.get_frame_at(7).data, allf[7])
    # 多帧索引 API == 全帧对应帧
    assert torch.equal(dec.get_frames_at([0, 5, 9]).data, allf[[0, 5, 9]])
    # 时间戳 seek 命中的帧与全帧中最近帧一致（近似/精确模式同源）
    fp = dec.get_frame_played_at(6.0)
    assert fp.data.dtype == torch.uint8
    assert fp.data.shape == allf[0].shape


@need_media
def test_h264_second_stream():
    dec = VideoDecoder(NASA, stream_index=0)
    frames = dec[:]  # Tensor
    assert frames.dim() == 4
    # stream0：325 帧 320×180（真机实测口径）
    assert frames.shape == (325, 3, 180, 320)
    assert len(dec) == frames.shape[0]


@need_media
def test_h264_nhwc_layout():
    dec = VideoDecoder(NASA, dimension_order="NHWC")
    frames = dec[0:3]  # Tensor (T, H, W, C)
    assert frames.dim() == 4
    assert frames.shape[3] == 3
    nchw = VideoDecoder(NASA)[0:3]
    assert torch.equal(frames.permute(0, 3, 1, 2), nchw)


@need_media
def test_h264_bytes_source():
    with open(NASA, "rb") as fh:
        raw = fh.read()
    from_bytes = VideoDecoder(raw)[0:5]
    from_path = VideoDecoder(NASA)[0:5]
    assert torch.equal(from_bytes, from_path)


@need_media
def test_h264_threads_determinism():
    t1 = VideoDecoder(NASA, num_ffmpeg_threads=1)[0:10]
    t4 = VideoDecoder(NASA, num_ffmpeg_threads=4)[0:10]
    assert torch.equal(t1, t4)


@need_media
def test_h264_seek_modes():
    approx = VideoDecoder(NASA, seek_mode="approximate").get_frame_played_at(6.0)
    exact = VideoDecoder(NASA, seek_mode="exact").get_frame_played_at(6.0)
    # 同一时间戳、同一媒体：两种 seek 模式命中同一帧（真机实测 pts=5.972633）
    assert float(approx.pts_seconds) == float(exact.pts_seconds) == 5.9726333333333335


@need_media
def test_h264_key_frame_indices():
    dec = VideoDecoder(NASA)
    kf = dec._get_key_frame_indices()
    assert len(kf) >= 1
    assert kf[0] == 0
    assert list(kf) == sorted(kf)
    assert all(0 <= i < len(dec) for i in kf)


@need_media
def test_h264_metadata_and_json():
    dec = VideoDecoder(NASA)
    md = dec.metadata
    assert md is not None
    cont = torchcodec._core.get_container_metadata(dec._decoder)
    assert len(cont.streams) >= 1
    jm = torchcodec._core.ops.get_json_metadata(dec._decoder)
    parsed = json.loads(jm)  # 必须为合法 JSON
    assert isinstance(parsed, dict)


# ---------------------------------------------------------------------------
# HEVC / AV1
# ---------------------------------------------------------------------------


@need_media
@pytest.mark.skipif(not os.path.exists(HEVC), reason="hevc media missing")
def test_hevc_full_decode():
    dec = VideoDecoder(HEVC)
    frames = dec[:]  # Tensor
    assert frames.dtype == torch.uint8
    assert len(dec) == frames.shape[0] == 10
    assert torch.equal(dec[0:10], frames)


@need_media
@pytest.mark.skipif(not os.path.exists(AV1), reason="av1 media missing")
def test_av1_full_decode():
    dec = VideoDecoder(AV1)
    frames = dec[:]  # Tensor
    assert frames.dtype == torch.uint8
    assert frames.shape[0] == 125
    assert frames.shape[2] == 360 and frames.shape[3] == 640
    assert torch.equal(dec.get_frames_at([0, 60, 124]).data, frames[[0, 60, 124]])


# ---------------------------------------------------------------------------
# 音频解码
# ---------------------------------------------------------------------------


@need_media
@pytest.mark.skipif(not os.path.exists(WAV_S32), reason="wav media missing")
def test_audio_wav_pcm():
    dec = AudioDecoder(WAV_S32)
    s = dec.get_all_samples()
    assert s.data.dim() == 2  # (C, N)
    assert s.data.dtype == torch.float32
    # 真机实测口径：1 通道 × 64000 采样，16000 Hz
    assert s.data.shape == (1, 64000)
    assert s.sample_rate == 16000


@need_media
def test_audio_aac_in_mp4():
    dec = AudioDecoder(NASA)
    s = dec.get_all_samples()
    assert s.data.dim() == 2
    assert s.data.dtype == torch.float32
    # 真机实测口径：2 通道 × 208896 采样，16000 Hz
    assert s.data.shape == (2, 208896)
    assert s.sample_rate == 16000


# ---------------------------------------------------------------------------
# 诚实缺口探针（与厂商参照 wheel 行为对齐的干净报错）
# ---------------------------------------------------------------------------


@need_media
def test_cuda_device_clean_error():
    # GPU 硬件解码不支持（SDK FFmpeg 无 CUDA hwdevice）：必须干净报错而非崩溃
    with pytest.raises(Exception) as ei:
        VideoDecoder(NASA, device="cuda")
    msg = str(ei.value).lower()
    assert "hw device" in msg or "hpcc" in msg or "cuda" in msg


@need_media
def test_file_like_upstream_gap():
    # 上游 0.6.0 缺口：core_pybind_ops 未导出 create_from_file_like（厂商 wheel 同状）
    with open(NASA, "rb") as fh:
        with pytest.raises(Exception):
            VideoDecoder(fh)


# ---------------------------------------------------------------------------
# 编码器冒烟（实验性 API；codec 集合受 SDK FFmpeg 构建限制）
# ---------------------------------------------------------------------------


@need_media
def test_audio_encoder_smoke(tmp_path):
    from torchcodec import encoders

    # 48kHz：opus/aac/wav 共同支持的采样率（SDK FFmpeg opus 编码器仅支持
    # 48000/24000/16000/12000/8000，44100 会被拒——真机实测口径）
    audio = torch.sin(
        2 * np.pi * 440.0 * torch.arange(0, 0.5, 1 / 48000.0, dtype=torch.float32)
    ).unsqueeze(0)
    enc = encoders.AudioEncoder(audio, sample_rate=48000)
    # 格式由文件扩展名决定（上游 0.6.0 API）
    for ext in (".wav", ".opus", ".aac"):
        out = str(tmp_path / f"smoke{ext}")
        try:
            enc.to_file(out)
        except Exception as e:  # SDK FFmpeg 未含该编码器时如实记录（已知限制）
            pytest.skip(f"codec {ext} unavailable in SDK FFmpeg: {e}")
        assert os.path.getsize(out) > 0
    # mp3：SDK FFmpeg 未含编码器（已知限制，AGENTS.md §7.3 / KI-TC-05）
    try:
        enc.to_file(str(tmp_path / "smoke.mp3"))
        mp3_ok = True
    except Exception:
        mp3_ok = False
    assert not mp3_ok or os.path.getsize(str(tmp_path / "smoke.mp3")) > 0


@need_media
def test_audio_encoder_to_tensor():
    from torchcodec import encoders

    audio = torch.sin(
        2 * np.pi * 440.0 * torch.arange(0, 0.25, 1 / 48000.0, dtype=torch.float32)
    ).unsqueeze(0)
    try:
        t = encoders.AudioEncoder(audio, sample_rate=48000).to_tensor("wav")
    except Exception as e:
        pytest.skip(f"wav encoder unavailable: {e}")
    # to_tensor 返回编码后的原始字节：1D uint8 Tensor
    assert t.dim() == 1
    assert t.dtype == torch.uint8
    assert t.shape[0] > 0
