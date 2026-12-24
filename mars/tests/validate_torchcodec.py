"""Dual-track torchcodec validation script (vendor-oracle vs Mars port).

Runs the same probe suite against whichever torchcodec is installed in the
active venv, dumping byte-comparable artifacts:

  - results.json : metadata / shapes / dtypes / sha256 per probe
  - <tag>.npy    : raw frame/sample tensors (uint8 NCHW or float audio)

Usage:
    python validate_torchcodec.py <output_dir>

Environment:
    TC_MEDIA  directory with test media (default: <repo>/test/resources)

Import-order note (Mars torch env): import the top-level ``torchcodec``
package FIRST and use ``from torchcodec import decoders``; the
``from torchcodec.decoders import ...`` form is order-sensitive in this
environment (see AGENTS.md "Known issues").
"""

import os
import sys
import json
import hashlib
import dataclasses

import numpy as np
import torch

import torchcodec  # noqa: E402  (must be imported first — see docstring)
from torchcodec import decoders  # noqa: E402

VideoDecoder = decoders.VideoDecoder
AudioDecoder = decoders.AudioDecoder

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))  # mars/tests -> mars -> repo root
MEDIA = os.environ.get("TC_MEDIA", os.path.join(_REPO, "test", "resources"))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_REPO, "tc-out")
os.makedirs(OUT, exist_ok=True)


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def dump(tag, tensor):
    arr = tensor.detach().cpu().numpy()
    np.save(os.path.join(OUT, tag + ".npy"), arr)
    return {
        "shape": list(arr.shape),
        "dtype": str(arr.dtype),
        "sha256": sha(arr),
        "mean": round(float(arr.mean()), 6),
    }


def mdump(obj):
    if dataclasses.is_dataclass(obj):
        try:
            return dataclasses.asdict(obj)
        except Exception:
            pass
    try:
        return {k: str(v) for k, v in vars(obj).items()}
    except Exception:
        return str(obj)


results = {
    "torch_version": torch.__version__,
    "torchcodec_version": torchcodec.__version__,
    "ffmpeg_versions": {
        k: str(v)
        for k, v in torchcodec._core.ops.get_ffmpeg_library_versions().items()
    },
}


def probe_video(fname, tag):
    path = os.path.join(MEDIA, fname)
    r = {}
    dec = VideoDecoder(path)
    r["metadata"] = mdump(dec.metadata)
    r["container_metadata"] = mdump(
        torchcodec._core.get_container_metadata(dec._decoder)
    )
    r["len"] = len(dec)
    r["key_frame_indices"] = dec._get_key_frame_indices()
    r["slice0_10"] = dump(tag + "_slice0_10", dec[0:10])
    fb = dec.get_frames_in_range(0, 10)
    r["fbrange0_10"] = dump(tag + "_fbrange0_10", fb.data)
    r["fbrange_pts"] = [float(x) for x in fb.pts_seconds]
    r["fbrange_dur"] = [float(x) for x in fb.duration_seconds]
    f3 = dec.get_frame_at(3)
    r["frame3"] = dump(tag + "_frame3", f3.data)
    r["frame3_pts"] = float(f3.pts_seconds)
    f7 = dec.get_frame_at(7)
    r["frame7"] = dump(tag + "_frame7", f7.data)
    r["frame7_pts"] = float(f7.pts_seconds)
    try:
        fp = dec.get_frame_played_at(1.0)
        r["played1"] = dump(tag + "_played1", fp.data)
        r["played1_pts"] = float(fp.pts_seconds)
    except Exception as e1:
        r["played1_error"] = repr(e1)[:200]
        try:
            fp = dec.get_frame_played_at(0.0)
            r["played0"] = dump(tag + "_played0", fp.data)
            r["played0_pts"] = float(fp.pts_seconds)
        except Exception as e2:
            r["played0_error"] = repr(e2)[:200]
    r["at0_5_9"] = dump(tag + "_at0_5_9", dec.get_frames_at([0, 5, 9]).data)
    r["all"] = dump(tag + "_all", dec[:])
    jm = torchcodec._core.ops.get_json_metadata(dec._decoder)
    r["json_metadata_sha"] = hashlib.sha256(jm.encode()).hexdigest()
    return r


def probe_video_variants(fname, tag):
    path = os.path.join(MEDIA, fname)
    r = {}
    try:
        dec = VideoDecoder(path, dimension_order="NHWC")
        r["nhwc0_3"] = dump(tag + "_nhwc", dec[0:3])
    except Exception as e:
        r["nhwc_error"] = repr(e)[:300]
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        r["bytes0_3"] = dump(tag + "_bytes", VideoDecoder(raw)[0:3])
    except Exception as e:
        r["bytes_error"] = repr(e)[:300]
    try:
        with open(path, "rb") as fh:
            r["filelike0_3"] = dump(tag + "_filelike", VideoDecoder(fh)[0:3])
    except Exception as e:
        r["filelike_error"] = repr(e)[:300]
    return r


def probe_audio(fname, tag):
    path = os.path.join(MEDIA, fname)
    r = {}
    dec = AudioDecoder(path)
    r["metadata"] = mdump(dec.metadata)
    s = dec.get_all_samples()
    r["all_samples"] = dump(tag + "_all_audio", s.data)
    r["sample_rate"] = getattr(s, "sample_rate", None)
    return r


def probe_cuda_device():
    try:
        dec = VideoDecoder(os.path.join(MEDIA, "nasa_13013.mp4"), device="cuda")
        return {"result": "unexpected_success", "shape": list(dec[0:2].shape)}
    except Exception as e:
        return {"error": repr(e)[:500]}


def safe(name, fn, *a):
    try:
        results[name] = fn(*a)
    except Exception as e:
        results[name] = {"probe_error": repr(e)[:400]}


try:
    safe("h264_nasa", probe_video, "nasa_13013.mp4", "nasa")
    safe("h264_nasa_variants", probe_video_variants, "nasa_13013.mp4", "nasa")
    safe("hevc", probe_video, "h265_video.mp4", "hevc")
    safe("av1", probe_video, "av1_video.mkv", "av1")
    safe("audio_mp4", probe_audio, "nasa_13013.mp4", "mp4aud")
    safe("audio_wav", probe_audio, "sine_mono_s32.wav", "wav")
    results["cuda_device"] = probe_cuda_device()
    results["status"] = "OK"
except Exception as e:
    import traceback

    results["status"] = "FATAL"
    results["fatal"] = repr(e)
    results["fatal_tb"] = traceback.format_exc()[-1500:]

with open(os.path.join(OUT, "results.json"), "w") as fh:
    json.dump(results, fh, indent=1, default=str, sort_keys=True)
print("VALIDATE-DONE status=" + results["status"])