# PERF — 性能基准与优化台账（torchcodec-mars）

## 口径说明（§6A.15）

- **本项目性能面**：CPU 软解吞吐（视频解码库；GPU 硬件解码不支持——KI-TC-04，
  故无 GPU kernel/卡数维度）。
- **第一参照（同口径基线）**：同一 SDK FFmpeg 的命令行 rawvideo 解码
  （`$HPCC_PATH/ffmpeg/bin/ffmpeg`，独立解复用/解码/缩放代码路径，同一套 libav*
  库）。适用性注明：CLI 基线与库绑定路径共享同一 FFmpeg 构建，差异在调用层
  （进程派生 + 管道 vs 进程内库调用）——**CLI 不是性能上限**，torchcodec 库路径
  免进程派生开销，预期且实测均高于 CLI。
- **测量条件**：真机 CPU（不占 GPU；共享机、负载态未钉核）；best-of-3 重复；
  媒体 = 仓库 `test/resources/`（nasa_13013.mp4 双流 / h265 / wav）；
  SDK FFmpeg n4.4.3（libavcodec 58 系）；脚本 = `mars/benchmarks/decode_throughput.py`；
  原始数据 = `mars/benchmarks/results/decode_throughput.json`。

## 实测绝对值（2026-12-25，真机）

| 对象 | 路径 | 吞吐 | 单位 |
|---|---|---|---|
| nasa H.264 best 流（480×270×390 帧） | torchcodec | **1975.5** | frames/s |
| nasa H.264 best 流（同口径基线） | ffmpeg CLI | 1492.1 | frames/s |
| nasa H.264 stream0（320×180×325 帧） | torchcodec | **4087.3** | frames/s |
| nasa H.264 stream0（同口径基线） | ffmpeg CLI | 2592.3 | frames/s |
| HEVC（10 帧） | torchcodec | 2586.5 | frames/s |
| AV1（640×360×125 帧） | torchcodec | 589.2 | frames/s |
| 音频 PCM wav（1×64000 采样） | torchcodec | 1.26×10⁸ | samples/s |
| 音频 PCM wav（同口径基线） | ffmpeg CLI | 3.46×10⁶ | samples/s |

**解读**：
- 视频：torchcodec 库路径 = 同 SDK FFmpeg CLI 基线的 **1.32×**（480×270）/
  **1.58×**（320×180）——免进程派生与管道开销，符合预期；解码本体同为
  FFmpeg 软解，无平台加速面亦无平台损耗面。
- 小分辨率/短视频（HEVC 10 帧）与 AV1（640×360）吞吐受固定开销与码流复杂度
  影响，绝对值如实记录。
- 音频：单次 get_all_samples 仅 64000 采样，数值由**每次调用固定开销**主导
  （torchcodec 进程内直读 vs CLI 进程派生），不代表持续吞吐——如实注明，
  不作跨路径吞吐结论。

## 优化空间评估（基线不是上限）

- 解码热点在 FFmpeg 软解内核（libavcodec/libswscale，SDK 预编译）；torchcodec
  绑定层（g++ 直编）非瓶颈——**无 torchcodec 侧优化空间**（无 GPU kernel 面、
  无 host dispatch 面）。
- 潜在方向（未实施，登记备查）：VPU hwdevice 管线接入（KI-TC-04，需 FFmpeg 层
  工作，厂商参照亦无）；多线程解码参数调优（实测 1/4 线程输出一致，吞吐差异
  未单独基准——码流规模小，收益面有限）。
- 回退条件：不适用（无优化项落地）。

## 平台特性性能优化台账

| 优化项 | 依托平台特性 | 优化前 | 优化后 | 收益 | 回退条件 | 技能/提交 |
|---|---|---|---|---|---|---|
| （无——CPU 软解库，无 GPU 优化面） | — | — | — | — | — | — |

## 复现

```bash
export HPCC_PATH=/opt/hpcc
export LD_LIBRARY_PATH=$HPCC_PATH/htgpu_llvm/lib:$LD_LIBRARY_PATH
# ffmpeg CLI 基线另需 xcb 运行库目录（AGENTS.md §5.5），见 ENV.md
python mars/benchmarks/decode_throughput.py --reps 3
```