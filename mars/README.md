# mars/ — 移植项目文件统一目录

本移植（torchcodec → Mars HTHPCC）新增的全部项目文件存放于此；上游源码树
（`src/`、`test/`、`benchmarks/`、`docs/`、`examples/`、`packaging/`）保持原始
结构不动（规范见 mars-hpcc-github 技能 §6A）。

## 子目录与文件职责

| 路径 | 职责 |
|---|---|
| [README.orig.md](README.orig.md) | 上游 README 备份（v0.6.0 原文） |
| [QUICK_START.md](QUICK_START.md) | 详细编译/验证/运行步骤（根 README 只留代码块） |
| [ENV.md](ENV.md) | 真机环境快照（SDK/venv/环境变量/依赖来源；无 IP/凭据） |
| [PERF.md](PERF.md) | 性能基准与优化台账（解码吞吐绝对值 + SDK 同口径基线） |
| [PROMPT.md](PROMPT.md) | 完整提示词（结构化任务文档） |
| [requirements.txt](requirements.txt) | 运行/测试依赖精确版本（单一事实源） |
| [docs/](docs/) | 项目文档：PORT-HISTORY / KNOWN-ISSUES / PORT-DIFF / UPSTREAM-TRACK / 索引 |
| [reports/](reports/) | 五类覆盖清单（四态）：ops-coverage / api-coverage |
| [tests/](tests/) | 功能测试代码（一键 runner + 功能 pytest + 双轨/golden/三方脚本） |
| [benchmarks/](benchmarks/) | 性能基准脚本与原始结果数据 |
| [samples/](samples/) | demo 案例（一案例一文件夹：入口+数据+结果+README） |
| [scripts/](scripts/) | install_deps.sh 等依赖/构建/发布脚本 |

## 与根目录 README / AGENTS.md 的分工

- **根 README.md**：仓库主入口（十节规范；main 中英双版）——能力、覆盖率结论、
  可复制代码块。
- **AGENTS.md**：约束、条件、过程描述（构建环境变量、已知坑、验证状态与测试
  覆盖明细、审计记录）——仓内 mars 版本标识/SDK 版本号的唯一载体。
- **mars/**：可复现资产（测试代码、清单、基准数据、demo、文档明细）。

## 维护技能（仅列技能名，不随仓推送）

- `mars-hpcc-github` — 目录规范/README/AGENTS/发布/审计总规范
- `mars-hpcc-offline-build` — 离线真卡编译验证底座 + 厂商 wheel 取证方法论
- `mars-hpcc-torchcodec` — 项目专属约定（移植经验/构建口径/已知缺口）