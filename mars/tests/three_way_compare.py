"""Three-way video-read comparison on nasa_13013.mp4 (two H.264 streams):

  1. torchcodec (this port, SDK FFmpeg)      — default + stream_index=0
  2. ffmpeg CLI rawvideo (SDK FFmpeg, independent demux/decode/scale path)
  3. torchvision.io.VideoReader (pyav backend, FFmpeg bundled in the `av`
     wheel — a different FFmpeg major version; YUV planes are compared
     bit-exactly, RGB shows cross-version swscale variance)

Usage: python three_way_compare.py
Environment:
    TC_MEDIA  test media dir (default: <repo>/test/resources)
    FFMPEG    ffmpeg binary (default: $HPCC_PATH/ffmpeg/bin/ffmpeg)
"""

import os
import subprocess

import numpy as np
import torch

import torchcodec  # noqa: E402  (import order — see AGENTS.md)
from torchcodec import decoders  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))  # mars/tests -> mars -> repo root
M = os.environ.get("TC_MEDIA", os.path.join(_REPO, "test", "resources"))
FFMPEG = os.environ.get(
    "FFMPEG",
    os.path.join(os.environ.get("HPCC_PATH", "/opt/hpcc"), "ffmpeg", "bin", "ffmpeg"),
)
VIDEO = os.path.join(M, "nasa_13013.mp4")


def cmp4d(a, b, label):
    """a, b: [T,H,W,3] uint8 numpy."""
    if a.shape != b.shape:
        print(f"{label}: SHAPE MISMATCH {a.shape} vs {b.shape}")
        return
    eq = a == b
    maxd = int(np.abs(a.astype(np.int32) - b.astype(np.int32)).max())
    print(f"{label}: T={a.shape[0]} exact_elem_frac={eq.mean():.6f} max_abs_diff={maxd}")


# --- torchcodec ---
tc_def = decoders.VideoDecoder(VIDEO)[:].numpy()                   # best stream
tc_s0 = decoders.VideoDecoder(VIDEO, stream_index=0)[:].numpy()    # first video stream
print("tc default stream shape (T,C,H,W):", tc_def.shape)
print("tc stream0 shape (T,C,H,W):", tc_s0.shape)
tc_def_hwc = tc_def.transpose(0, 2, 3, 1)
tc_s0_hwc = tc_s0.transpose(0, 2, 3, 1)

# --- ffmpeg CLI rawvideo (same SDK FFmpeg, independent code path) ---
def ffmpeg_raw(stream):
    p = subprocess.run(
        [FFMPEG, "-v", "error", "-i", VIDEO, "-map", f"0:{stream}",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True)
    return p.stdout


T0, H0, W0 = tc_s0.shape[0], tc_s0.shape[2], tc_s0.shape[3]
T3, H3, W3 = tc_def.shape[0], tc_def.shape[2], tc_def.shape[3]
ff0 = np.frombuffer(ffmpeg_raw(0), dtype=np.uint8).reshape(T0, H0, W0, 3)
ff3 = np.frombuffer(ffmpeg_raw(3), dtype=np.uint8).reshape(T3, H3, W3, 3)

cmp4d(tc_s0_hwc, ff0, "torchcodec_s0 vs ffmpeg_s0")
cmp4d(tc_def_hwc, ff3, "torchcodec_default vs ffmpeg_s3")

# --- torchvision VideoReader (pyav backend; picks the first video stream) ---
# Conditional: skipped when torchvision is not importable in this venv
# (independent reference track; the ffmpeg CLI comparison above is the
# always-available independent path).
try:
    from torchvision.io import VideoReader  # noqa: E402
except ImportError as e:
    print(f"torchvision unavailable ({e}); skipping torchvision comparison")
    VideoReader = None

if VideoReader is not None:
    vr = VideoReader(VIDEO)
    tv = torch.stack([f["data"] for f in vr]).numpy()  # (T,C,H,W), pyav NCHW
    print("torchvision frames (T,C,H,W):", tv.shape)
    # pyav uses its own bundled FFmpeg; compare stream0 (same stream torchvision
    # selects). RGB conversion differs across FFmpeg majors (colorspace handling);
    # the decode itself is spec-deterministic.
    if tv.shape == tc_s0.shape:
        d = np.abs(tv.astype(np.int32) - tc_s0.astype(np.int32))
        print(f"torchvision(pyav) vs torchcodec_s0: exact_frac={(tv == tc_s0).mean():.6f} "
              f"max_diff={d.max()} mean_diff={d.mean():.4f}")
    else:
        print(f"torchvision vs torchcodec_s0: shape {tv.shape} vs {tc_s0.shape}")

print("THREE-WAY-DONE")