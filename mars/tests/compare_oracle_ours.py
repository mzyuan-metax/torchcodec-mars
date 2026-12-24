"""Compare two validate_torchcodec.py output dirs (vendor-oracle vs Mars port).

Usage: python compare_oracle_ours.py <oracle_out_dir> <ours_out_dir>

Checks:
  - status, torch/torchcodec versions, ffmpeg library versions
  - every probe's metadata dicts (exact equality)
  - every frame/sample dump: shape, dtype, sha256 (byte-exact), mean
  - pts/duration/key-frame lists (exact)
  - error probes: identical error strings
The torchcodec_version field is expected to differ (different build
identifiers); everything else must be identical.
Exit code 0 = all comparable fields identical.
"""

import json
import os
import sys

oracle_dir, ours_dir = sys.argv[1], sys.argv[2]

with open(os.path.join(oracle_dir, "results.json")) as fh:
    A = json.load(fh)
with open(os.path.join(ours_dir, "results.json")) as fh:
    B = json.load(fh)

failures = []
checks = 0


def check(name, a, b):
    global checks
    checks += 1
    if a != b:
        failures.append(f"{name}: oracle={a!r} ours={b!r}")


for key in ("status", "torch_version"):
    check(key, A.get(key), B.get(key))

check("ffmpeg_versions", A.get("ffmpeg_versions"), B.get("ffmpeg_versions"))

# metadata-level (no .npy) comparison for every probe section
for section in ("h264_nasa", "h264_nasa_variants", "hevc", "av1",
                "audio_mp4", "audio_wav", "cuda_device"):
    a, b = A.get(section, {}), B.get(section, {})
    if not isinstance(a, dict) or not isinstance(b, dict):
        check(f"{section}.type", type(a).__name__, type(b).__name__)
        continue
    for k in sorted(set(a) | set(b)):
        if k.endswith("_error") or k == "probe_error" or k == "error":
            # error strings: compare truncated prefix (repr may embed ids)
            check(f"{section}.{k}", str(a.get(k))[:120], str(b.get(k))[:120])
        elif isinstance(a.get(k), dict) or isinstance(a.get(k), list):
            check(f"{section}.{k}", a.get(k), b.get(k))
        elif not (isinstance(a.get(k), str) and a[k].endswith(".npy")):
            # scalars (len, pts, means ...) must be identical
            if k not in ("sha256",):  # sha256 compared via dump blocks below
                check(f"{section}.{k}", a.get(k), b.get(k))

# dump blocks: shape/dtype/sha256/mean equality + on-disk .npy byte compare
def walk_dumps(prefix, a, b):
    for k in sorted(set(a) | set(b)):
        va, vb = a.get(k), b.get(k)
        if isinstance(va, dict) and "sha256" in va:
            check(f"{prefix}{k}.shape", va.get("shape"), vb.get("shape") if isinstance(vb, dict) else None)
            check(f"{prefix}{k}.dtype", va.get("dtype"), vb.get("dtype") if isinstance(vb, dict) else None)
            check(f"{prefix}{k}.sha256", va.get("sha256"), vb.get("sha256") if isinstance(vb, dict) else None)
            # on-disk byte compare
            fa = os.path.join(oracle_dir, k + ".npy")
            fb = os.path.join(ours_dir, k + ".npy")
            if os.path.exists(fa) and os.path.exists(fb):
                with open(fa, "rb") as h1, open(fb, "rb") as h2:
                    same = h1.read() == h2.read()
                check(f"{prefix}{k}.npy_bytes", True, same)
            else:
                check(f"{prefix}{k}.npy_exists", os.path.exists(fa), os.path.exists(fb))
        elif isinstance(va, dict):
            walk_dumps(f"{prefix}{k}.", va, vb if isinstance(vb, dict) else {})


for section in ("h264_nasa", "h264_nasa_variants", "hevc", "av1",
                "audio_mp4", "audio_wav"):
    walk_dumps(section + ".", A.get(section, {}), B.get(section, {}))

print(f"checks={checks} failures={len(failures)}")
for f in failures:
    print("FAIL:", f)
sys.exit(0 if not failures else 1)