# 安装与本地配置

## 先判断已有条件

这个技能复用带 `tools/portable_runtime.py` 的 Windows 便携版 [GPT-SoVITS](https://github.com/RVC-Boss/GPT-SoVITS) 和已有的个人 S1。准备好兼容 v5turbo 的权重与 CUDA 环境后再运行。普通源码安装、CPU 环境和其他架构未在此流程验证。技能不包含模型、训练步骤或真人样本。

在独立本地目录准备下列文件。目录名可自行选择，`engine` 以下的相对结构由便携版决定。

```text
voice-work/
├─ profile.local.json
├─ private/
│  ├─ your-speaker.ckpt
│  ├─ contrast.wav
│  ├─ emphasis.wav
│  ├─ warm.wav
│  └─ question.wav
├─ bin/ffmpeg.exe
└─ GPT-SoVITS/
   ├─ runtime/python.exe
   ├─ tools/portable_runtime.py
   ├─ tools/asr/models/speech_paraformer-large_asr_nat-zh-cn-16k-common-vocab8404-pytorch/
   └─ GPT_SoVITS/pretrained_models/
      ├─ chinese-roberta-wwm-ext-large/
      ├─ chinese-hubert-base/
      └─ gsv-v5-pretrained/
         ├─ s2Gv5turbo.pth
         └─ vocoder.pth
```

复制 [配置模板](../templates/profile.example.json) 到本地工作目录。已有文件可直接使用绝对路径，JSON 里的 Windows 路径建议用正斜杠。相对路径以配置文件所在目录为准。

| 字段 | 填写内容 |
|---|---|
| `engine` | 便携版根目录，包含运行时和离线模型 |
| `s1` | 本人或获授权的专属微调检查点。示例文件名仅展示格式，不能靠改名把通用权重变成专属模型 |
| `ffmpeg` | 支持 loudnorm、aresample、pan 和 alimiter 延迟补偿的 FFmpeg 可执行文件 |
| `prompts` | 同一位说话人的四条单人 PCM WAV，每条 3–10 秒，推荐 5–8 秒，逐条填写真实转写。示例文字必须按录音替换 |

运行时需要 torch、numpy、scipy、soundfile、funasr、cn2an、pypinyin 和便携版自带的推理依赖。先用运行时直接执行 [检查命令](../docs/WORKFLOW.md)，仅在确实缺依赖时修复原环境。不要全局升级整合包。

## 离线和隐私

脚本切换至引擎目录，设置 `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`，调用 `tools.portable_runtime.activate()` 后再导入模型。固定 `cuda:0` 和半精度，FunASR 使用本地模型在 CPU 复核。检查确认配置和滤镜可用，成功推理还取决于真实权重及可用显存。

输出目录可能含模型路径、逐段转写、音频和哈希。请放在仓库外，公开排障只提供脱敏错误和版本。
