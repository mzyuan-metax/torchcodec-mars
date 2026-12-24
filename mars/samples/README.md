# samples — 可运行 demo 案例

一案例一文件夹：可运行入口 + 输入数据 + 运行结果 + 案例 README。

| 案例 | 说明 | 运行 |
|---|---|---|
| [audio_decode_demo](audio_decode_demo/) | AudioDecoder 音频解码（自带 440Hz 正弦 WAV）+ VideoDecoder 视频解码冒烟（仓库测试媒体） | `python mars/samples/audio_decode_demo/decode_demo.py` |

运行环境：安装了本移植 wheel 的真机 venv + `HPCC_PATH` 已设置；
详细环境口径见 [../ENV.md](../ENV.md)。