"""CLI for planning, checking, synthesizing and QA. Run from the portable Python."""
import argparse
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voice_profile import ASR, HAN, lesson, load, params, preflight


def digest(path):
    with path.open("rb") as f:
        h = sha256()
        for part in iter(lambda: f.read(2**20), b""):
            h.update(part)
        return h.hexdigest()


def chinese(text):
    import cn2an
    return "".join(HAN.findall(cn2an.transform(text, "an2cn")))


def evaluate(row, heard):
    from pypinyin import lazy_pinyin
    ref, hyp = chinese(row["text"]), chinese(heard)
    score = SequenceMatcher(None, lazy_pinyin(ref), lazy_pinyin(hyp), autojunk=False).ratio()
    missing = [key for key in row["keywords"] if chinese(key) not in hyp]
    return {"heard": heard, "score": score, "missing": missing,
            "passed": score >= .96 and not missing}


def prepare(raw):
    """Detect quiet runs in 5 ms frames. Remove silence, never stretch speech."""
    import numpy as np
    x = np.asarray(raw, dtype=np.float32).reshape(-1)
    win = 240
    power = np.sqrt(np.mean(np.pad(x, (0, -len(x) % win)).reshape(-1, win)**2, axis=1))
    active = power > max(float(np.percentile(power, 90)) * .035, .0001)
    idx = np.flatnonzero(active)
    if not len(idx):
        raise ValueError("静音片段")
    start, end = max(0, idx[0]-4), idx[-1]+5
    parts = []
    for left, right in zip(idx, idx[1:]):
        if right-left-1 > 52:
            parts.append(x[start*win:(left+15)*win])
            start = right-14
    parts.append(x[start*win:end*win])
    y = np.concatenate(parts)
    y *= min(.9/np.max(np.abs(y)), .12/np.sqrt(np.mean(power[active]**2)))
    for segment in (y[:480], y[::-1][:768]):
        segment *= .5 - .5*np.cos(np.linspace(0, np.pi, len(segment)))
    return y


def recognize(asr, clip):
    from scipy.signal import resample_poly
    samples = resample_poly(clip, 1, 3)
    return asr.generate(input=samples, disable_pbar=True)[0]["text"]


def render(data, cfg, rows, out, retries, seed):
    import numpy as np
    import soundfile as sf
    from TTS_infer_pack.TTS import TTS
    from funasr import AutoModel
    tts = TTS(cfg)
    if cfg.version != "v5turbo" or not data["s1"].samefile(cfg.t2s_weights_path):
        raise RuntimeError("模型加载后发生回退")
    asr = AutoModel(model=str(data["engine"]/ASR), device="cpu", ncpu=4,
                    disable_update=True, disable_pbar=True)
    verified = []
    for i, row in enumerate(rows, 1):
        for attempt in range(retries+1):
            current = seed + 100*i + attempt
            options = params(data, row, current)
            chunks = []
            for sr, audio in tts.run(options):
                if sr != 48000 or audio.ndim != 1:
                    raise ValueError(f"音频格式异常 {sr} {audio.shape}")
                chunks.append(audio.astype(np.float32))
            y = prepare(np.concatenate(chunks))
            review = evaluate(row, recognize(asr, y))
            review.update(segment=i, seed=current, emotion=row["emotion"])
            with (out/"checks.jsonl").open("a", encoding="utf8") as f:
                f.write(json.dumps(review, ensure_ascii=False)+"\n")
            print(json.dumps(review, ensure_ascii=False), flush=True)
            if review["passed"]:
                path = out/f"clip-{i:03d}.wav"
                sf.write(path, y, 48000, subtype="PCM_24")
                verified.append(dict(review, file=path.name, sha256=digest(path),
                                     reference_sha256=digest(Path(options["ref_audio_path"]))))
                break
        else:
            raise RuntimeError(f"第 {i} 段重试耗尽，停止拼接，检查 checks.jsonl")
    from master import finish
    finish(data, rows, verified, out, lambda a: len(chinese(recognize(asr, a))), digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "check", "run"])
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--lesson", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--retries", type=int, choices=range(9), default=5)
    parser.add_argument("--seed", type=int, default=88100)
    args = parser.parse_args()
    if args.action != "check":
        if not args.lesson:
            parser.error("需要 --lesson")
        rows = lesson(args.lesson)
        for i, row in enumerate(rows, 1):
            print(i, row["scene"], row["emotion"], len(HAN.findall(row["text"])))
    if args.action == "plan":
        return
    if not args.profile:
        parser.error("需要 --profile")
    data = load(args.profile.resolve())
    if args.action == "check":
        with tempfile.TemporaryDirectory() as tmp:
            cfg = preflight(data, Path(tmp))
            import cn2an, funasr, pypinyin, scipy, soundfile
            from master import check_filters
            check_filters(data["ffmpeg"])
            print(cfg.version, cfg.device, "FP16", "4 prompts OK")
        return
    if not args.out:
        parser.error("需要新的 --out 目录")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    cfg = preflight(data, out)
    render(data, cfg, rows, out, args.retries, args.seed)


if __name__ == "__main__":
    main()
