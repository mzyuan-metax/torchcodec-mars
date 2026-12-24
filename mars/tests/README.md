# mars/tests — 功能测试代码（可复现）

一键运行（真机，离线环境；§5A runner 可复现门禁对象）：

```bash
export HPCC_PATH=/opt/hpcc
bash mars/tests/run_all.sh                    # 默认七步
TC_UPSTREAM=1 bash mars/tests/run_all.sh      # 追加：上游 pytest 套件对拍
```

## 步骤与判据

| 步骤 | 内容 | PASS 判据 |
|---|---|---|
| env_probe | venv/HPCC_PATH/SDK FFmpeg 库/版本串 | 全部在位且版本 = 0.6.0+... |
| import_probe(_vendor) | 双方 venv 导入 torchcodec（顺序安全形态） | OURS/VENDOR-IMPORT-OK |
| functional_pytest | `test_decode_pipeline.py`（算子类：解码管线）+ `test_api_surface.py`（函数 API 类） | pytest rc=0 |
| upstream_suite（可选） | 上游 `test/` 套件（排除 test_ops.py，KI-TC-01） | **本移植 vs 厂商参照结果逐项一致**（基线属性，KI-TC-01/02/03）；厂商 venv 缺失且无 TC_UPSTREAM_BASELINE 时 SKIP |
| oracle_dual_track | `validate_torchcodec.py` 双 venv 跑同一探针套件 → `compare_oracle_ours.py` | checks 全一致（failures=0）+ stderr 零 HCR |
| golden_compare | 解码输出 vs 上游 golden 参考帧 | 无 SHAPE MISMATCH 且 max_abs_diff ≤ 3/255（FFmpeg 4.3↔4.4.3 swscale 舍入带，KI-TC-02） |
| three_way | `three_way_compare.py`：vs SDK ffmpeg CLI rawvideo（torchvision 段条件化） | 两条流 exact_elem_frac=1.000000（字节级） |

退出码 0 = 无 FAIL（SKIP 不计失败）。日志落 `$TC_WORK/logs/`。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `TC_OURS_VENV` | /home/test/venv-torchcodec | 安装本移植 wheel 的 venv |
| `TC_VENDOR_VENV` | /home/test/venv-torchcodec-vendor | 厂商参照 wheel venv（缺失则双轨/上游对拍 SKIP） |
| `TC_MEDIA` | `<repo>/test/resources` | 测试媒体目录 |
| `TC_WORK` | /tmp/tc-mars-test-out | 输出/日志目录 |
| `TC_UPSTREAM` | 0 | =1 追加上游套件步骤 |
| `TC_SKIP_ORACLE` | 0 | =1 跳过厂商双轨 |
| `HPCC_PATH` | /opt/hpcc | Mars SDK 路径 |
| `TC_UPSTREAM_BASELINE` | 未设 | 厂商 venv 缺失时的上游套件基线串（如 `509 failed, 197 passed, 2 skipped`） |

## 单测文件

- `test_decode_pipeline.py` — 算子类：H.264（双流/NHWC/bytes/多线程/seek 双模式/
  关键帧/元数据）、HEVC、AV1、音频（AAC/PCM）、诚实缺口探针（cuda 干净报错/
  file-like 上游缺口）、编码器冒烟（wav/opus/aac；mp3 缺失如实记录）。
  判据 = 内部一致性（全帧 vs 各访问路径互证）+ 真机实测 shape/dtype/采样率口径。
- `test_api_surface.py` — 函数 API 类：顶层导出、decoders/samplers/encoders/
  _frame/_core 模块面、数据类契约、解码器/编码器方法契约、采样器集成、
  FFmpeg 版本面、容器元数据（含 from_header）、ops 直探（scan/pts 探针）。

## 独立脚本（双轨/独立参考轨）

- `validate_torchcodec.py <out_dir>` — 探针套件（元数据/全帧/各访问路径/音频/
  错误探针），输出 results.json + *.npy（sha256 字节级可比）。任一 venv 可跑。
- `compare_oracle_ours.py <oracle_out> <ours_out>` — 双轨比对（除版本串外全字段
  一致；exit 0 = 全一致）。
- `golden_compare.py [ours_out]` — vs 上游 golden 参考帧（exact_elem_frac +
  max_abs_diff；判读：≤3/255 为 swscale 舍入带）。
- `three_way_compare.py` — vs SDK ffmpeg CLI rawvideo（独立解复用/解码/缩放路径）
  + vs torchvision VideoReader（条件段，venv 无 torchvision 自动跳过）。

## 结果判读注意

- 导入顺序纪律：所有脚本顶层 `import torchcodec` 置前 + `from torchcodec import
  decoders`（Mars torch 环境导入顺序敏感，AGENTS.md §5.1 / KI-TC-06）。
- 0.6.0 语义：`decoder[int/slice]` 返回 **Tensor**；`get_frames_*` 系列返回
  **FrameBatch**（.data/.pts_seconds/.duration_seconds）。
- 厂商 venv 运行库闭包（双轨步骤需要）：torch/lib + xcb 库目录 +
  `$HPCC_PATH/htgpu_llvm/lib`（runner 已自动注入；手工跑 validate 时自行 export）。