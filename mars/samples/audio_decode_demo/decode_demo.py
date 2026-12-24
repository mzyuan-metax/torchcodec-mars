"""torchcodec-mars 解码 demo：音频解码（AudioDecoder）+ 视频解码（VideoDecoder）冒烟。

案例内容：
  1. 音频：解码随案例自带的 440Hz 正弦 WAV（data/sine_440_16k.wav，16kHz 单声道
     1 秒），输出采样统计（形状/dtype/采样率/峰值/均值）。
  2. 视频（可选）：解码 test/resources/nasa_13013.mp4 前 10 帧，输出帧统计；
     媒体不存在时自动跳过（如实记录，不报错）。

运行（真机，安装了本移植 wheel 的 venv）：
    export HPCC_PATH=/opt/hpcc
    python mars/samples/audio_decode_demo/decode_demo.py [输出结果目录]

导入顺序纪律见 AGENTS.md §5.1：顶层 import torchcodec 置于最前。
"""

import os
import sys

import numpy as np
import torch

import torchcodec  # noqa: F401  (must be imported first — import-order discipline)
from torchcodec import decoders  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
# samples/<case> -> samples -> mars -> repo root
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
MEDIA = os.environ.get("TC_MEDIA", os.path.join(_REPO, "test", "resources"))
OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    lines = []

    # --- 音频解码 demo（自带数据；s32 PCM——s16 WAV 在 SDK FFmpeg 4.4.3
    #     音频路径有已知解码缺陷，见 KI-TC-08，故演示数据用 s32）---
    wav = os.path.join(HERE, "data", "sine_440_16k_s32.wav")
    samples = decoders.AudioDecoder(wav).get_all_samples()
    arr = samples.data.numpy()
    lines.append("== audio decode demo ==")
    lines.append(f"file: {os.path.basename(wav)}")
    lines.append(f"shape: {tuple(arr.shape)} dtype: {arr.dtype} sample_rate: {samples.sample_rate}")
    lines.append(f"peak: {np.abs(arr).max():.1f} mean: {arr.mean():.4f}")
    np.save(os.path.join(OUT_DIR, "audio_samples.npy"), arr)
    lines.append(f"dump: results/audio_samples.npy")

    # --- 视频解码 demo（仓库测试媒体；缺失则跳过）---
    video = os.path.join(MEDIA, "nasa_13013.mp4")
    lines.append("== video decode demo ==")
    if os.path.exists(video):
        dec = decoders.VideoDecoder(video)
        frames = dec[0:10].data.numpy()
        lines.append(f"file: nasa_13013.mp4 (first 10 frames)")
        lines.append(f"shape: {frames.shape} dtype: {frames.dtype}")
        lines.append(f"mean pixel: {frames.mean():.2f}")
        np.save(os.path.join(OUT_DIR, "video_first10.npy"), frames)
        lines.append("dump: results/video_first10.npy")
    else:
        lines.append(f"SKIPPED: media not found under {MEDIA}")

    text = "\n".join(lines)
    print(text)
    with open(os.path.join(OUT_DIR, "decode_demo_output.txt"), "w") as fh:
        fh.write(text + "\n")


if __name__ == "__main__":
    main()