# 从一句试稿到一条完整口播

以下命令均从技能根目录启动。工作目录使用示例名 `voice-work`，可按自己的机器调整。

## 1　可选安装到 Codex

只想跑脚本可以跳过。安装前确认目标目录不存在，避免覆盖本地改动。

```powershell
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$skills = Join-Path $homeDir 'skills'
New-Item -ItemType Directory -Force -Path $skills | Out-Null
$dest = Join-Path $skills 'gpt-sovits-voice-cloning'
if (Test-Path -LiteralPath $dest) { throw '已有同名技能，请先核对版本' }
Copy-Item -LiteralPath (Get-Location).Path -Destination $dest -Recurse
```

重新打开 Codex 会话后可通过 `$gpt-sovits-voice-cloning` 调用。私人配置保存在技能目录外。

## 2　准备引擎和参考音

阅读 [本地环境](../references/setup.md)。在已经放好引擎的工作目录首次创建配置。

```powershell
$work = Join-Path $HOME 'voice-work'
New-Item -ItemType Directory -Force -Path $work | Out-Null
$profileFile = Join-Path $work 'profile.local.json'
$lessonFile = Join-Path $work 'lesson.json'
if (!(Test-Path $profileFile)) { Copy-Item .\templates\profile.example.json $profileFile }
if (!(Test-Path $lessonFile)) { Copy-Item .\templates\lesson.json $lessonFile }
$py = Join-Path $work 'GPT-SoVITS\runtime\python.exe'
```

打开 `profile.local.json`，将路径、四段录音和逐字稿换成自己的。若引擎在别处，`$py` 和 `engine` 需指向同一个安装目录。不要将模型路径写进公共模板。

## 3　检查讲稿和环境

```powershell
& $py -B .\scripts\narrate.py plan --lesson $lessonFile
& $py -B .\scripts\narrate.py check --profile $profileFile
& $py -B .\tests\test_voice.py
```

看到 `v5turbo cuda:0 FP16 4 prompts OK` 表明配置、参考音长度、依赖和滤镜检查通过。最后一条在内存中生成测试信号，不加载权重。首次制作先试一份短稿，实际推理才能验证模型兼容性。

## 4　运行

```powershell
$out = Join-Path $work ('runs\' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
& $py -B .\scripts\narrate.py run --profile $profileFile --lesson $lessonFile --out $out --retries 5
if ($LASTEXITCODE -ne 0) { throw "检查日志和 $out 中的分段记录" }
Get-Content (Join-Path $out 'report.json') -Raw -Encoding utf8 | ConvertFrom-Json |
  Select-Object integrated_lufs,true_peak_dbtp,rate,channels,cues
```

`--out` 必须是新目录。默认一次初试，失败后最多再试五次，`--retries` 可设 0–8。`--seed` 指定基础种子，每段和每次重试都会变化，实际种子在记录中。任何一段失败都停止合并。修正后重新指定输出目录，历史结果仍可追溯。

## 5　验收和交付

| 文件 | 用途 |
|---|---|
| `clip-001.wav` 等 | 通过质检的分段，可回听某个词 |
| `checks.jsonl` | 每次尝试一行，记录文本、得分、缺词和种子 |
| `dry.wav` / `stereo.wav` | 拼接干声和校准前的双声道中间文件 |
| `voice.wav` | 最终原速 48 kHz 双声道 PCM 24 位口播 |
| `voice.srt` | 正片起点为零的单行中文字幕 |
| `report.json` | 质检摘要、文件哈希、采样位置、响度及真峰值 |
| `inference.yaml` | 引擎可能写出的推理配置，保留在本机 |

对照 [验收清单](../references/quality.md) 复核。需要改善表现力时，参考 [情绪对照练习](EXAMPLE.md)。
