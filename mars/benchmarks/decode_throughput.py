"""torchcodec-mars 解码吞吐基准（绝对值 + SDK 同口径基线）。

口径说明（§6A.15）：
  - 第一参照 = 同一 SDK FFmpeg 的命令行 rawvideo 解码（独立解复用/解码/缩放
    代码路径，同一套 libav* 库）——这是 Mars 平台上"同口径"的可对照基线；
  - torchcodec 路径 = 本移植 .so（FFmpeg 库级绑定，CPU 软解）。
  - 两者同为 CPU 软解、同一 SDK FFmpeg 构建，差异在调用层（库绑定 vs CLI 进程）。
  - 无 GPU 解码面（CPU 软解为唯一支持路径），故无 GPU 基线项。

运行（真机）：
    export HPCC_PATH=/opt/hpcc
    python mars/benchmarks/decode_throughput.py [--reps N] [--out results.json]

输出：每项 (对象, 路径) 的 fps 绝对值 + 测试条件（卡数 0/CPU、线程、重复次数）。
"""

import argparse
import json
import os
import subprocess
import time

import torchcodec  # noqa: F401  (import-order discipline, AGENTS.md §5.1)
from torchcodec import decoders  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(HERE))  # benchmarks -> mars -> repo root
MEDIA = os.environ.get("TC_MEDIA", os.path.join(_REPO, "test", "resources"))
FFMPEG = os.environ.get(
    "FFMPEG", os.path.join(os.environ.get("HPCC_PATH", "/opt/hpcc"), "ffmpeg", "bin", "ffmpeg")
)


def timeit(fn, reps):
    best = None
    for _ in range(reps):
        t0 = time.perf_counter()
        n = fn()
        dt = time.perf_counter() - t0
        fps = n / dt
        if best is None or fps > best:
            best = fps
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "decode_throughput.json"))
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    results = {
        "conditions": {
            "device": "CPU (GPU decode unsupported; CPU soft decode is the only path)",
            "ffmpeg": "SDK FFmpeg (libavcodec 58 series)",
            "reps": args.reps,
            "metric": "best-of-reps throughput (frames or samples per second)",
        },
        "items": [],
    }

    def rec(obj, path, fps, unit, note=""):
        results["items"].append(
            {"object": obj, "path": path, "fps": round(fps, 1), "unit": unit, "note": note}
        )
        print(f"{obj:28s} {path:14s} {fps:10.1f} {unit}  {note}")

    nasa = os.path.join(MEDIA, "nasa_13013.mp4")
    hevc = os.path.join(MEDIA, "h265_video.mp4")
    av1 = os.path.join(MEDIA, "av1_video.mkv")
    wav = os.path.join(MEDIA, "sine_mono_s32.wav")

    # --- 视频：torchcodec 全帧解码 ---
    for name, p, stream in (
        ("nasa_h264_best(480x270x390)", nasa, None),
        ("nasa_h264_s0(320x180x325)", nasa, 0),
        ("hevc(10f)", hevc, None),
        ("av1(640x360x125)", av1, None),
    ):
        if not os.path.exists(p):
            continue
        dec = decoders.VideoDecoder(p) if stream is None else decoders.VideoDecoder(p, stream_index=stream)
        n = len(dec)

        def full(dec=dec):
            dec[: ]
            return n

        rec(name, "torchcodec", timeit(full, args.reps), "frames/s")

    # --- 视频：SDK ffmpeg CLI rawvideo 基线（同 SDK FFmpeg，独立路径）---
    def cli_fps(p, stream_map):
        cmd = [FFMPEG, "-v", "error", "-i", p]
        for s in stream_map:
            cmd += ["-map", f"0:{s}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        p_ = subprocess.run(cmd, capture_output=True, check=True)
        return len(p_.stdout)  # bytes; fps computed per-frame below

    if os.path.exists(nasa):
        # best stream (3) 480x270x390; s0 320x180x325
        def cli3():
            b = cli_fps(nasa, ["3"])
            return b // (3 * 270 * 480)

        rec("nasa_h264_best(480x270x390)", "ffmpeg-cli", timeit(cli3, args.reps), "frames/s",
            "same SDK FFmpeg, independent path (baseline)")

        def cli0():
            b = cli_fps(nasa, ["0"])
            return b // (3 * 180 * 320)

        rec("nasa_h264_s0(320x180x325)", "ffmpeg-cli", timeit(cli0, args.reps), "frames/s",
            "same SDK FFmpeg, independent path (baseline)")

    # --- 音频：torchcodec vs CLI ---
    if os.path.exists(wav):
        dec = decoders.AudioDecoder(wav)
        total = dec.get_all_samples().data.shape[1]

        def audio_full():
            decoders.AudioDecoder(wav).get_all_samples()
            return total

        rec("wav_s32(1x64000)", "torchcodec", timeit(audio_full, args.reps), "samples/s")

        def cli_audio():
            p_ = subprocess.run(
                [FFMPEG, "-v", "error", "-i", wav, "-f", "s16le", "-acodec", "pcm_s16le", "-"],
                capture_output=True, check=True,
            )
            return len(p_.stdout) // 2

        rec("wav_s32(1x64000)", "ffmpeg-cli", timeit(cli_audio, args.reps), "samples/s",
            "same SDK FFmpeg, independent path (baseline)")

    with open(args.out, "w") as fh:
        json.dump(results, fh, indent=1)
    print(f"\nsaved: {args.out}")


if __name__ == "__main__":
    main()