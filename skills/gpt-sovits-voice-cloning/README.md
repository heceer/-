# GPT-SoVITS 中文原速情绪配音

从配置自己的 S1 开始，学习如何通过参考音、重读位置、标点和意群，让同一段中文口播听起来有反差、有过渡、有重点。

**[第一课　配置自己的 S1](references/s1.md)　·　[第二课　让一句话读出不同情绪](docs/EXAMPLE.md)　·　[第三课　意群与采样参数](references/phrasing.md)**

![四种表达目的与单参考选择](docs/timeline.svg)

本仓库仅提供教学图文、通用示例代码和虚构文本。原始录音、参考音、合成语音、训练集、微调后的权重与推理结果均应保存在仓库外。无需上传任何声音文件即可阅读和练习讲稿设计。

**适用环境**　Windows 便携版 GPT-SoVITS、v5turbo、已有的个人微调 S1、CUDA 显卡和本地 FunASR。请自备有权使用的模型及四段干声。仓库只提供流程、脚本和示例文本。没有显卡或模型也能用普通 Python 先检查讲稿。

[技能入口](SKILL.md) · [完整操作手册](docs/WORKFLOW.md) · [排错](references/troubleshooting.md)

## 快速开始

在 PowerShell 中下载仓库并进入技能目录。已经下载的用户从第二行开始。

```powershell
git clone https://github.com/heceer/-.git voice-skills
Set-Location .\voice-skills\skills\gpt-sovits-voice-cloning
python .\scripts\narrate.py plan --lesson .\templates\lesson.json
```

预期依次列出 contrast、warm、emphasis、question，读音稿分别为 36、42、41、41 个汉字。这一步只检查讲稿。

按照 [安装与配置](references/setup.md) 准备私人工作目录，按 [操作手册](docs/WORKFLOW.md) 执行 `check` 和 `run`。可在终端单独运行，也可将整个技能目录安装到 Codex 后这样调用。

> 用 $gpt-sovits-voice-cloning 教我配置自己的 S1，再用同一句话演示怎么读出反差和提问的区别。只给文字和配置示例。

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
