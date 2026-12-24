# 案例：音频/视频解码 demo（audio_decode_demo）

torchcodec-mars 解码管线冒烟案例：

1. **音频解码**：`AudioDecoder` 解码随案例自带的 440Hz 正弦 WAV
   （`data/sine_440_16k_s32.wav`，16kHz 单声道 1 秒，PCM s32），输出形状/dtype/
   采样率/峰值统计，并落盘 `results/audio_samples.npy`。
   注：演示数据用 WAVE_FORMAT_EXTENSIBLE s32 头（手工构造，与已验证仓库文件
   字节布局一致）——SDK FFmpeg 4.4.3 音频路径对纯 fmt PCM WAV（s16/s32）有已知
   解码缺陷（KI-TC-08，厂商参照同状）；Python 标准库 wave 模块产出纯 fmt 头，
   故不能直接用于本案例数据。
2. **视频解码**（可选）：`VideoDecoder` 解码 `test/resources/nasa_13013.mp4`
   前 10 帧（H.264，480×270），输出统计并落盘 `results/video_first10.npy`；
   媒体缺失时如实跳过。

## 运行

```bash
export HPCC_PATH=/opt/hpcc
# 在安装了本移植 wheel 的 venv 中：
python mars/samples/audio_decode_demo/decode_demo.py
```

## 预期输出

```
== audio decode demo ==
file: sine_440_16k.wav
shape: (1, 16000) dtype: float32 sample_rate: 16000
peak: ... mean: ...
dump: results/audio_samples.npy
== video decode demo ==
file: nasa_13013.mp4 (first 10 frames)
shape: (10, 3, 270, 480) dtype: uint8
...
```

结果文件 `results/decode_demo_output.txt` 为一次真机运行的真实输出留档。