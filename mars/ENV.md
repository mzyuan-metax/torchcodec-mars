# ENV — 真机环境快照（torchcodec-mars）

> 环境事实记录（无内网 IP/凭据）。约束与踩坑见 AGENTS.md；构建/验证步骤见
> [QUICK_START.md](QUICK_START.md)。

## 硬件与系统

| 项 | 值 |
|---|---|
| GPU | Mars GPU ×2（泛称口径；本移植 CPU 软解路径不占卡） |
| CPU | 16 核（共享机；编译/测试限核：`taskset -c 0-7 nice -n 10`） |
| OS | Linux x86_64（air-gapped 离线） |

## Mars 栈

| 项 | 值 |
|---|---|
| HTHPCC SDK | `/opt/hpcc`（`HPCC_PATH`；lib64 含 libruntime_cu.so / libhcruntime.so） |
| SDK FFmpeg | `$HPCC_PATH/ffmpeg`（include/lib；版本串 `n4.4.3-...`，libavcodec 58 系） |
| FFmpeg 链接面 | libavformat.so.58 / libavcodec.so.58 / libavutil.so.56 / libswresample.so.3 / libswscale.so.5 |
| 运行解析关键库 | `$HPCC_PATH/htgpu_llvm/lib/libhtomp.so`（非交互 shell 需入 `LD_LIBRARY_PATH`） |

## Python 环境（真机既有 venv）

| venv | 用途 | 关键口径 |
|---|---|---|
| `/home/test/venv-torchcodec` | 本移植 wheel 安装处 | Python 3.12；Mars 版 torch；`torchcodec.__version__` = `0.6.0+torchcodec0.6.0-hpcc3.10.2.6`；pytest 9.2.0（离线 wheelhouse 安装） |
| `/home/test/venv-torchcodec-vendor` | 厂商参照 wheel（oracle） | `torchcodec.__version__` = `0.6.0+f9d08ec`；.so 运行库闭包需 `torch/lib` + xcb 库目录 + `htgpu_llvm/lib` 三件注入 `LD_LIBRARY_PATH` |

## 环境变量集合（运行/验证）

```bash
export HPCC_PATH=/opt/hpcc
export LD_LIBRARY_PATH=$HPCC_PATH/htgpu_llvm/lib   # 本移植 venv（其余经 .so RPATH 自足）
# 厂商 venv 另加：<vendor-venv>/lib/python3.12/site-packages/torch/lib 与 xcb 库目录
```

## 测试媒体与依赖来源

- 测试媒体/golden：仓库内 `test/resources/`（上游随附，17MB；TC_MEDIA 可覆盖）。
- 离线依赖 wheelhouse（pytest 等测试工具）：真机既有 wheelhouse 目录
  （`--no-index --find-links` 安装；清单见 [requirements.txt](requirements.txt)）。
- 构建依赖（torch/cmake/ninja/pybind11 等）：venv 预装，口径见 AGENTS.md §4。

## 分支/版本对应

- 树等价：main == 0.6.0（同提交；`git diff --stat` 为空）。
- wheel 本地版本段：`+torchcodec0.6.0.hpcc3.10.2.6`（PEP 440 规范化 `-`→`.`）。