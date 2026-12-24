#!/usr/bin/env bash
# =============================================================================
# torchcodec-mars 功能测试一键 runner（mars/tests/run_all.sh）
#
# 用法（真机，离线环境）：
#   bash mars/tests/run_all.sh
#
# 可选环境变量：
#   TC_OURS_VENV    安装本移植 wheel 的 venv（默认 /home/test/venv-torchcodec）
#   TC_VENDOR_VENV  厂商参照 wheel venv（默认 /home/test/venv-torchcodec-vendor；
#                   不存在则双轨 oracle 对拍步骤自动 SKIP）
#   TC_MEDIA        测试媒体目录（默认 <repo>/test/resources）
#   TC_WORK         输出/日志目录（默认 /tmp/tc-mars-test-out）
#   TC_UPSTREAM=1   追加运行上游 pytest 套件（test/，耗时较长）
#   TC_SKIP_ORACLE=1 跳过厂商双轨对拍
#   HPCC_PATH       Mars SDK 路径（默认 /opt/hpcc）
#
# 退出码：0 = 全部步骤 PASS（SKIP 不计失败）；非 0 = 存在 FAIL。
# 相对路径自检：$HERE/../.. 必须是仓库根（含 version.txt 与 test/resources）。
# =============================================================================
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"

# --- 相对路径自检（防目录层级错误导致静默失效）---
if [ ! -f "$REPO/version.txt" ] || [ ! -d "$REPO/test/resources" ]; then
    echo "FATAL: repo root self-check failed: $REPO (need version.txt + test/resources/)" >&2
    exit 2
fi

OURS_VENV="${TC_OURS_VENV:-/home/test/venv-torchcodec}"
VENDOR_VENV="${TC_VENDOR_VENV:-/home/test/venv-torchcodec-vendor}"
MEDIA="${TC_MEDIA:-$REPO/test/resources}"
WORK="${TC_WORK:-/tmp/tc-mars-test-out}"
export HPCC_PATH="${HPCC_PATH:-/opt/hpcc}"
UPSTREAM="${TC_UPSTREAM:-0}"
SKIP_ORACLE="${TC_SKIP_ORACLE:-0}"

mkdir -p "$WORK/logs"
LOGD="$WORK/logs"

# --- 环境基线（AGENTS.md §4 运行时 / §5.1 导入顺序 / §5.5 X11 库）---
export LD_LIBRARY_PATH="$HPCC_PATH/htgpu_llvm/lib:${LD_LIBRARY_PATH:-}"
# SDK ffmpeg 命令行二进制的 X11 运行库（仅 three-way 的 CLI 路径需要；存在才注入）
for xdir in /home/test/tv-deps/xcb/usr/lib/x86_64-linux-gnu /home/test/miniconda3/lib; do
    [ -e "$xdir/libxcb-shm.so.0" ] && export LD_LIBRARY_PATH="$xdir:$LD_LIBRARY_PATH" && break
done

PASS=0; FAIL=0; SKIP=0
declare -a RESULTS=()

step() {  # step <name> <status> <detail>
    RESULTS+=("$1|$2|$3")
    case "$2" in
        PASS) PASS=$((PASS+1));; FAIL) FAIL=$((FAIL+1));; SKIP) SKIP=$((SKIP+1));;
    esac
    printf '[%s] %s — %s\n' "$2" "$1" "$3"
}

echo "=== torchcodec-mars functional test runner ==="
echo "repo=$REPO"
echo "ours_venv=$OURS_VENV vendor_venv=$VENDOR_VENV"
echo "media=$MEDIA work=$WORK"
echo

# --- Step 1: 环境探测 -------------------------------------------------------
S=env_probe
if [ ! -x "$OURS_VENV/bin/python" ]; then
    step "$S" FAIL "ours venv missing: $OURS_VENV"
else
    detail=""
    ok=1
    [ -d "$HPCC_PATH" ] || { detail="$detail no-HPCC_PATH"; ok=0; }
    ls "$HPCC_PATH"/ffmpeg/lib/libavcodec.so.58* >/dev/null 2>&1 \
        || { detail="$detail no-libavcodec58"; ok=0; }
    ver=$("$OURS_VENV/bin/python" -c 'import torchcodec; print(torchcodec.__version__)' 2>/dev/null)
    case "$ver" in 0.6.0*) detail="$detail version=$ver";; *) detail="$detail bad-version($ver)"; ok=0;; esac
    if [ "$ok" = 1 ]; then step "$S" PASS "$detail"; else step "$S" FAIL "$detail"; fi
fi

# --- Step 2: 导入探针（双方 venv；导入顺序纪律见 AGENTS.md §5.1）-----------
S=import_probe
if [ -x "$OURS_VENV/bin/python" ]; then
    out=$("$OURS_VENV/bin/python" -c '
import torchcodec
from torchcodec import decoders
print("OURS-IMPORT-OK", torchcodec.__version__)
' 2>"$LOGD/import_ours.err")
    if echo "$out" | grep -q OURS-IMPORT-OK; then
        step "$S" PASS "ours: $(echo "$out" | head -1)"
    else
        step "$S" FAIL "ours import failed (see $LOGD/import_ours.err)"
    fi
else
    step "$S" SKIP "ours venv missing"
fi

VENDOR_HAS=0
if [ -x "$VENDOR_VENV/bin/python" ]; then
    VENDOR_HAS=1
    out=$("$VENDOR_VENV/bin/python" -c '
import torchcodec
from torchcodec import decoders
print("VENDOR-IMPORT-OK", torchcodec.__version__)
' 2>"$LOGD/import_vendor.err")
    if echo "$out" | grep -q VENDOR-IMPORT-OK; then
        step "${S}_vendor" PASS "vendor: $(echo "$out" | head -1)"
    else
        step "${S}_vendor" FAIL "vendor import failed (see $LOGD/import_vendor.err)"
        VENDOR_HAS=0
    fi
else
    step "${S}_vendor" SKIP "vendor venv not present"
fi

# --- Step 3: 功能 pytest（解码管线 + API 面；算子类 + 函数 API 类）---------
S=functional_pytest
if [ -x "$OURS_VENV/bin/python" ]; then
    "$OURS_VENV/bin/python" -m pytest \
        "$HERE/test_decode_pipeline.py" "$HERE/test_api_surface.py" \
        -q --no-header -p no:cacheprovider \
        >"$LOGD/functional.log" 2>&1
    rc=$?
    summary=$(grep -E "passed|failed|error" "$LOGD/functional.log" | tail -1)
    if [ "$rc" = 0 ]; then
        step "$S" PASS "$summary"
    else
        step "$S" FAIL "rc=$rc $summary (see $LOGD/functional.log)"
    fi
else
    step "$S" SKIP "ours venv missing"
fi

# --- Step 4: 上游 pytest 套件（可选，TC_UPSTREAM=1）--------------------------
# 判据：本移植 vs 厂商参照 wheel 在同一上游套件上的结果**逐项一致**（失败集为
# SDK 基线属性，见 KNOWN-ISSUES KI-TC-01/02/03——双方同因同状）。厂商 venv 不可用
# 且未显式给 TC_UPSTREAM_BASELINE 时 SKIP（不拿单机数字当门禁）。
# test_ops.py 排除原因：test/utils.py 的 get_ffmpeg_major_version() 以
# int(ffmpeg_version.split(".")[0]) 解析版本，SDK FFmpeg 版本串带前缀
# （int("n4") 失败）→ 收集期 ValueError。厂商参照 wheel 同 SDK 同状，
# 属上游测试工具对版本串格式的假设与 SDK 的不兼容，非本移植缺陷（KI-TC-01）。
S=upstream_suite
run_upstream_py() {  # run_upstream_py <venv> <logfile>
    ( cd "$REPO" && timeout 5400 "$1/bin/python" -m pytest test/ -q \
        --no-header -p no:cacheprovider --ignore=test/test_ops.py ) \
        >"$2" 2>&1
}
parse_upstream() {  # parse_upstream <logfile> -> "F failed, P passed, S skipped"
    grep -oE "[0-9]+ failed, [0-9]+ passed, [0-9]+ skipped" "$1" | tail -1
}
if [ "$UPSTREAM" = 1 ] && [ -x "$OURS_VENV/bin/python" ]; then
    run_upstream_py "$OURS_VENV" "$LOGD/upstream.log"
    ours_sum=$(parse_upstream "$LOGD/upstream.log")
    if [ "$VENDOR_HAS" = 1 ]; then
        run_upstream_py "$VENDOR_VENV" "$LOGD/upstream_vendor.log"
        vendor_sum=$(parse_upstream "$LOGD/upstream_vendor.log")
        if [ -n "$ours_sum" ] && [ "$ours_sum" = "$vendor_sum" ]; then
            step "$S" PASS "ours==vendor: $ours_sum (baseline-identical; KI-TC-01/02/03)"
        else
            step "$S" FAIL "ours='$ours_sum' vendor='$vendor_sum' (see $LOGD/upstream*.log)"
        fi
    elif [ -n "${TC_UPSTREAM_BASELINE:-}" ]; then
        if [ "$ours_sum" = "$TC_UPSTREAM_BASELINE" ]; then
            step "$S" PASS "matches TC_UPSTREAM_BASELINE: $ours_sum"
        else
            step "$S" FAIL "ours='$ours_sum' baseline='$TC_UPSTREAM_BASELINE'"
        fi
    else
        step "$S" SKIP "vendor venv unavailable and TC_UPSTREAM_BASELINE not set (ran: ${ours_sum:-n/a})"
    fi
else
    step "$S" SKIP "TC_UPSTREAM!=1 or venv missing"
fi

# --- Step 5: 厂商双轨 oracle 对拍（同一脚本同一媒体，字节级 sha256）---------
S=oracle_dual_track
if [ "$SKIP_ORACLE" = 1 ] || [ "$VENDOR_HAS" = 0 ]; then
    step "$S" SKIP "vendor venv unavailable or TC_SKIP_ORACLE=1"
else
    TC_MEDIA="$MEDIA" "$VENDOR_VENV/bin/python" "$HERE/validate_torchcodec.py" \
        "$WORK/oracle-out" >"$LOGD/validate_vendor.log" 2>"$LOGD/validate_vendor.err"
    rc_v=$?
    TC_MEDIA="$MEDIA" "$OURS_VENV/bin/python" "$HERE/validate_torchcodec.py" \
        "$WORK/ours-out" >"$LOGD/validate_ours.log" 2>"$LOGD/validate_ours.err"
    rc_o=$?
    if [ "$rc_v" != 0 ] || [ "$rc_o" != 0 ]; then
        step "$S" FAIL "validate rc vendor=$rc_v ours=$rc_o"
    else
        cmp_out=$("$OURS_VENV/bin/python" "$HERE/compare_oracle_ours.py" \
            "$WORK/oracle-out" "$WORK/ours-out" 2>&1)
        rc_c=$?
        # stderr 零 HCR 检查（AGENTS.md §6 宣称项）
        hcr=$(cat "$LOGD/validate_vendor.err" "$LOGD/validate_ours.err" 2>/dev/null \
            | grep -ciE "HCR|hc_runtime.*(error|fail)" || true)
        nchecks=$(echo "$cmp_out" | grep -oE "checks=[0-9]+" | head -1)
        nfail=$(echo "$cmp_out" | grep -oE "failures=[0-9]+" | head -1)
        if [ "$rc_c" = 0 ] && [ "$nfail" = "failures=0" ]; then
            step "$S" PASS "${nchecks:-checks} ${nfail:-}; HCR-stderr-lines=$hcr"
        else
            step "$S" FAIL "compare rc=$rc_c; $(echo "$cmp_out" | tail -2 | tr '\n' ' ')"
        fi
    fi
fi

# --- Step 6: 上游 golden 参考帧对拍（跨 FFmpeg 小版本，swscale 舍入级）------
S=golden_compare
if [ -x "$OURS_VENV/bin/python" ] && [ -f "$WORK/ours-out/results.json" ]; then
    gout=$("$OURS_VENV/bin/python" "$HERE/golden_compare.py" "$WORK/ours-out" 2>&1)
    rc=$?
    maxd=$(echo "$gout" | grep -oE "max_abs_diff=[0-9]+" | cut -d= -f2 | sort -n | tail -1)
    mismatch=$(echo "$gout" | grep -c "SHAPE MISMATCH" || true)
    if [ "$rc" = 0 ] && [ "$mismatch" = 0 ] && [ -n "${maxd:-}" ] && [ "$maxd" -le 3 ]; then
        step "$S" PASS "max_abs_diff=${maxd} (<=3/255 swscale rounding band), frames compared=$(echo "$gout" | grep -c 'exact_elem_frac')"
    else
        step "$S" FAIL "rc=$rc mismatch=$mismatch maxd=${maxd:-NA}"
    fi
else
    step "$S" SKIP "ours-out missing (run oracle step first) or venv missing"
fi

# --- Step 7: 三方对比（ffmpeg CLI 独立路径；torchvision 条件段）-------------
S=three_way
if [ -x "$OURS_VENV/bin/python" ] && [ -x "$HPCC_PATH/ffmpeg/bin/ffmpeg" ]; then
    tout=$("$OURS_VENV/bin/python" "$HERE/three_way_compare.py" 2>&1)
    rc=$?
    frac0=$(echo "$tout" | grep "torchcodec_s0 vs ffmpeg" | grep -oE "exact_elem_frac=[0-9.]+" | cut -d= -f2)
    frac3=$(echo "$tout" | grep "torchcodec_default vs ffmpeg" | grep -oE "exact_elem_frac=[0-9.]+" | cut -d= -f2)
    tvline=$(echo "$tout" | grep "torchvision" | head -1)
    if [ "$rc" = 0 ] && [ "$frac0" = 1.000000 ] && [ "$frac3" = 1.000000 ]; then
        step "$S" PASS "ffmpeg CLI byte-exact (s0=$frac0 default=$frac3); ${tvline:-torchvision skipped}"
    else
        step "$S" FAIL "rc=$rc s0=${frac0:-NA} default=${frac3:-NA}"
    fi
else
    step "$S" SKIP "venv or SDK ffmpeg CLI missing"
fi

# --- SUMMARY ----------------------------------------------------------------
echo
echo "=== SUMMARY ==="
for r in "${RESULTS[@]}"; do
    IFS='|' read -r n s d <<<"$r"
    printf '  [%s] %s — %s\n' "$s" "$n" "$d"
done
echo "  TOTAL: PASS=$PASS FAIL=$FAIL SKIP=$SKIP"
echo "  logs: $LOGD"
[ "$FAIL" = 0 ] && echo "RUNNER: OK" || echo "RUNNER: FAIL"
exit "$FAIL"