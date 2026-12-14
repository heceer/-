"""Offline v5turbo profile. No network lookup or model training."""
import json
import os
from pathlib import Path
import re
import sys
import wave

TEMP = {"contrast": .98, "emphasis": .96, "warm": .96, "question": .98}
ASR = "tools/asr/models/speech_paraformer-large_asr_nat-zh-cn-16k-common-vocab8404-pytorch"
V5 = "GPT_SoVITS/pretrained_models/gsv-v5-pretrained"
HAN = re.compile(r"[\u3400-\u9fff]")


def read(path):
    return path.read_text(encoding="utf-8-sig")


def lesson(path):
    rows = json.loads(read(path))
    if not isinstance(rows, list) or not rows:
        raise ValueError("讲稿为空或格式错误")
    for i, row in enumerate(rows, 1):
        lines = row["lines"]
        if row["emotion"] not in TEMP or type(row["scene"]) is not int:
            raise ValueError(f"段 {i} 的分镜或情绪错误")
        if not lines or any(not isinstance(pair, list) or len(pair) != 2 for pair in lines):
            raise ValueError(f"段 {i} 需要读音、显示文字两列")
        for speak, show in lines:
            if not HAN.search(speak) or not re.fullmatch(r"[\u3400-\u9fff，。！？、；：“”‘’…—\x20]+", speak):
                raise ValueError(f"段 {i} 请将数字和外文写成中文读音")
            if not show.strip() or len(show) > 32 or re.search(r"[。\r\n]|(?<!\d)\.|\.(?!\d)", show):
                raise ValueError(f"段 {i} 请用 32 字内单行字幕，去掉句号")
        text = "".join(pair[0] for pair in lines)
        if not 35 <= len(HAN.findall(text)) <= 75:
            raise ValueError(f"段 {i} 建议 35–65 个汉字，最长 75 字")
        keys = row["keywords"]
        if not isinstance(keys, list) or not keys or any(not HAN.search(k) or k not in text for k in keys):
            raise ValueError(f"段 {i} 必须指定原文中的关键词")
        row["text"] = text
    return rows


def load(path):
    data = json.loads(read(path))
    def resolve(value):
        return (path.parent / value).resolve()
    for name in ("engine", "s1", "ffmpeg"):
        data[name] = resolve(data[name])
    if data["s1"].suffix != ".ckpt" or data["s1"].name.lower() == "s1v3.ckpt":
        raise ValueError("请指定有使用授权的专属微调 S1")
    if set(data["prompts"]) != set(TEMP):
        raise ValueError("需要四类情绪参考")
    for ref in data["prompts"].values():
        ref["file"] = resolve(ref["file"])
        if not ref["text"].strip():
            raise ValueError("参考音转写不能为空")
    return data


def params(data, row, seed):
    key = row["emotion"]
    ref = data["prompts"][key]
    return dict(ref_audio_path=str(ref["file"]), prompt_text=ref["text"],
                prompt_lang="all_zh", text=row["text"], text_lang="all_zh",
                text_split_method="cut0", speed_factor=1.0, top_k=15, top_p=.95,
                temperature=TEMP[key], sample_steps=12, repetition_penalty=1.18,
                batch_size=1, parallel_infer=False, use_cuda_graph=False,
                use_flash_attention=False, seed=seed)


def preflight(data, work):
    engine = data["engine"]
    exe = engine / "runtime/python.exe"
    s2 = engine / V5 / "s2Gv5turbo.pth"
    for f in (exe, data["s1"], data["ffmpeg"], s2, engine / V5 / "vocoder.pth",
              engine / ASR / "model.pt", engine / "tools/portable_runtime.py"):
        if not f.is_file() or not f.stat().st_size:
            raise FileNotFoundError(f)
    if not exe.samefile(sys.executable):
        raise RuntimeError(f"请使用 {exe}")
    for key, ref in data["prompts"].items():
        with wave.open(str(ref["file"]), "rb") as src:
            if not 3 <= src.getnframes()/src.getframerate() <= 10:
                raise ValueError(f"{key} 参考音应为 3–10 秒的 PCM WAV")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", OMP_NUM_THREADS="4")
    os.chdir(engine)
    sys.path.insert(0, str(engine))
    from tools.portable_runtime import activate
    activate()
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("cuda:0 不可用")
    from TTS_infer_pack.TTS import TTS_Config
    opts = dict(TTS_Config.default_configs["v5turbo"], version="v5turbo",
                device="cuda:0", is_half=True, t2s_weights_path=str(data["s1"]),
                vits_weights_path=str(s2))
    for k in ("bert_base_path", "cnhuhbert_base_path"):
        if not Path(opts[k]).is_dir():
            raise FileNotFoundError(opts[k])
    cfg = TTS_Config({"custom": opts})
    if (str(cfg.device) != "cuda:0" or not cfg.is_half or cfg.version != "v5turbo"
            or not data["s1"].samefile(cfg.t2s_weights_path) or not s2.samefile(cfg.vits_weights_path)):
        raise RuntimeError("模型或设备发生回退")
    cfg.configs_path = str(work / "inference.yaml")
    return cfg
