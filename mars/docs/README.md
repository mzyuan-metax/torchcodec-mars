# docs — torchcodec-mars 项目文档索引

| 文档 | 内容 |
|---|---|
| [PORT-HISTORY.md](PORT-HISTORY.md) | 版本移植记录（表格化）+ 转支持记录 + 反哺去向 |
| [KNOWN-ISSUES.md](KNOWN-ISSUES.md) | 已知问题与规避（现象→根因→规避→影响版本→状态） |
| [PORT-DIFF.md](PORT-DIFF.md) | 相对上游 v0.6.0 的差异清单（USE_HPCC 门控 2 文件 + 构建编排 + 文档） |
| [UPSTREAM-TRACK.md](UPSTREAM-TRACK.md) | 上游 main/tag 新版本追踪 |
| [../reports/ops-coverage.md](../reports/ops-coverage.md) | 算子类（解码管线）四态覆盖清单 |
| [../reports/api-coverage.md](../reports/api-coverage.md) | 函数 API 类四态覆盖清单 |
| [../tests/README.md](../tests/README.md) | 测试脚本用法与结果判读 |

## 测试脚本用法（速览）

一键运行（真机）：

```bash
export HPCC_PATH=/opt/hpcc
bash mars/tests/run_all.sh                    # 默认：环境/导入/功能 pytest/双轨 oracle/golden/三方
TC_UPSTREAM=1 bash mars/tests/run_all.sh      # 追加：上游 pytest 套件（test_ops.py 除外，见 KI-TC-01）
```

可选环境变量：`TC_OURS_VENV` / `TC_VENDOR_VENV` / `TC_MEDIA` / `TC_WORK` /
`TC_SKIP_ORACLE=1`。退出码 0 = 无 FAIL。详细口径见 [../tests/README.md](../tests/README.md)。