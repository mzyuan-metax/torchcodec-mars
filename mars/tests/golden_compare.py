"""Compare decoded frames against upstream golden reference .pt files.

The golden references under test/resources were generated on upstream CI
with FFmpeg 4.3 (lossless BMP intermediate). This port decodes with the
SDK FFmpeg (4.4.x). Codec decode is spec-deterministic, so frames must
align exactly; swscale YUV->RGB may differ by a few levels across FFmpeg
versions. Reports exact-match fraction + max abs diff per frame.

Usage: python golden_compare.py [validate_out_dir]
       (default: <repo>/tc-out — run validate_torchcodec.py first)
Environment:
    TC_MEDIA  test media dir (default: <repo>/test/resources)
"""

import os
import sys

import torch
import numpy as np

import torchcodec  # noqa: E402  (import order — see AGENTS.md)
from torchcodec import decoders  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))  # mars/tests -> mars -> repo root
M = os.environ.get("TC_MEDIA", os.path.join(_REPO, "test", "resources"))
O = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_REPO, "tc-out")

FRAMES = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 15, 20, 25, 30, 35, 386, 387, 388, 389]


def load_npy(name):
    return np.load(os.path.join(O, name + ".npy"))


def compare(ours_chw, golden_hwc, label):
    # ours: [C,H,W] uint8 -> [H,W,C]
    a = torch.from_numpy(ours_chw).permute(1, 2, 0).numpy()
    b = golden_hwc.numpy()
    if a.shape != b.shape:
        print(f"{label}: SHAPE MISMATCH {a.shape} vs {b.shape}")
        return
    eq = a == b
    frac = float(eq.mean())
    maxd = int(np.abs(a.astype(np.int32) - b.astype(np.int32)).max())
    print(f"{label}: shape={list(a.shape)} exact_elem_frac={frac:.6f} max_abs_diff={maxd}")


# HEVC: all-frames dump vs golden frame 5
hevc_all = load_npy("hevc_all")
g = torch.load(os.path.join(M, "h265_video.mp4.stream0.frame000005.pt"),
               map_location="cpu", weights_only=True)
compare(hevc_all[5], g, "hevc_frame5")

# AV1: all-frames dump vs golden frame 10
av1_all = load_npy("av1_all")
g = torch.load(os.path.join(M, "av1_video.mkv.stream0.frame000010.pt"),
               map_location="cpu", weights_only=True)
compare(av1_all[10], g, "av1_frame10")

# NASA default (best) stream vs stream3 goldens
nasa_all = load_npy("nasa_all")
for f in FRAMES:
    gp = os.path.join(M, f"nasa_13013.mp4.stream3.frame{f:06d}.pt")
    if not os.path.exists(gp):
        continue
    g = torch.load(gp, map_location="cpu", weights_only=True)
    compare(nasa_all[f], g, f"nasa_s3_frame{f}")

# NASA stream0 (explicit stream_index) vs stream0 goldens
dec0 = decoders.VideoDecoder(os.path.join(M, "nasa_13013.mp4"), stream_index=0)
n0 = len(dec0)
print(f"nasa stream0: len={n0}")
for f in FRAMES:
    if f >= n0:
        continue
    gp = os.path.join(M, f"nasa_13013.mp4.stream0.frame{f:06d}.pt")
    if not os.path.exists(gp):
        continue
    g = torch.load(gp, map_location="cpu", weights_only=True)
    fr = dec0.get_frame_at(f)
    compare(fr.data.numpy(), g, f"nasa_s0_frame{f}")

print("GOLDEN-COMPARE-DONE")