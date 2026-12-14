# GPT-SoVITS 中文原速情绪配音

把一份中文讲稿变成能直接交给剪辑的口播母带和字幕。模型按整段连读，字幕按短句显示。每段都要通过发音和关键词两项检查，最后再用成品音频校准字幕时间。

![示例口播的四段情绪与十二条字幕。段间按同镜或跨镜留白。](docs/timeline.svg)

**适用环境**　Windows 便携版 GPT-SoVITS、v5turbo、已有的个人微调 S1、CUDA 显卡和本地 FunASR。请自备有权使用的模型及四段干声。仓库只提供流程、脚本和示例文本。没有显卡或模型也能用普通 Python 先检查讲稿。

[技能入口](SKILL.md) · [完整操作手册](docs/WORKFLOW.md) · [图解和实测](docs/EXAMPLE.md) · [排错](references/troubleshooting.md)

## 快速开始

在 PowerShell 中下载仓库并进入技能目录。已经下载的用户从第二行开始。

```powershell
git clone https://github.com/heceer/-.git voice-skills
Set-Location .\voice-skills\skills\gpt-sovits-voice-cloning
python .\scripts\narrate.py plan --lesson .\templates\lesson.json
```

预期依次列出 contrast、warm、emphasis、question，读音稿分别为 36、42、41、41 个汉字。这一步只检查讲稿。

按照 [安装与配置](references/setup.md) 准备私人工作目录，按 [操作手册](docs/WORKFLOW.md) 执行 `check` 和 `run`。可在终端单独运行，也可将整个技能目录安装到 Codex 后这样调用。

> 用 $gpt-sovits-voice-cloning 处理这篇中文口播稿。用我提供的本地配置，开头突出反差，方法部分自然过渡，数值单独强调。保持原速，核对专有名词，输出母带、字幕和质检报告。

## 工作流

```mermaid
flowchart LR
    A[读音稿与显示稿] --> B[按意群选择单条参考]
    B --> C[原速合成]
    C --> D{拼音与关键词均通过}
    D -->|换种子| C
    D -->|次数用尽| E[停止并定位问题段]
    D -->|通过| F[处理静音与拼接]
    F --> G[复测双声道响度]
    G --> H[反推字幕并交付]
```

| 任务 | 从这里开始 | 产物 |
|---|---|---|
| 首次接入 | [配置模板](templates/profile.example.json) · [环境说明](references/setup.md) | 本地专用配置 |
| 准备口播 | [四段讲稿](templates/lesson.json) · [意群和情绪](references/phrasing.md) | 分镜、读音和显示两列 |
| 批量推理 | [命令入口](scripts/narrate.py) · [模型参数](scripts/voice_profile.py) | 分段 WAV、每次识别记录 |
| 合成与验收 | [母带与对齐](scripts/master.py) · [质检规则](references/quality.md) | `voice.wav`、`voice.srt`、`report.json` |
| 回归测试 | [七项离线测试](tests/test_voice.py) | 检测漏词、变速、切点和错误拼接 |

## 接入视频制作

沿用[中文考研视频流水线](../chinese-study-video-pipeline/README.md)时，在配音阶段使用本技能。把 `voice.wav` 作为正片口播，`voice.srt` 作为正片字幕，按 `report.json` 中的采样位置决定分镜时间。旧版流水线的语速、模型和 HTTP 批处理参数不适用于这里。两个包的清单字段不同，不能直接互换。
