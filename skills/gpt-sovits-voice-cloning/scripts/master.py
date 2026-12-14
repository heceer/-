"""48 kHz mastering and speech-driven subtitle boundaries."""
import json
import subprocess

import numpy as np
import soundfile as sf

from voice_profile import HAN

SR = 48000
CHAIN = ("highpass=f=70,equalizer=f=230:width_type=o:width=1.4:g=-1.0,"
         "equalizer=f=3200:width_type=o:width=1.6:g=1.4,"
         "acompressor=threshold=-22dB:ratio=2.0:attack=12:release=120:makeup=1.5,"
         "loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000,pan=stereo|c0=c0|c1=c0,"
         "alimiter=limit=0.92:level=false:latency=true")


def ff(exe, *args):
    proc = subprocess.run([str(exe), "-hide_banner", "-nostdin", "-n", *map(str, args)],
                          capture_output=True, encoding="utf8", errors="replace")
    if proc.returncode:
        raise RuntimeError(proc.stderr[-1600:])
    return proc.stderr


def check_filters(exe):
    ff(exe, "-f", "lavfi", "-i", "sine=frequency=400:duration=4:sample_rate=48000",
       "-af", CHAIN, "-f", "null", "-")


def measure(exe, file):
    log = ff(exe, "-i", file, "-af", "loudnorm=I=-16:TP=-1.5:LRA=7:print_format=json",
             "-f", "null", "-")
    # Some FFmpeg builds print the muxer's progress after the JSON block.
    report, _ = json.JSONDecoder().raw_decode(log[log.rfind("{"):])
    return float(report["input_i"]), float(report["input_tp"])


def master(exe, work):
    stage = work/"stereo.wav"
    ff(exe, "-i", work/"dry.wav", "-af", CHAIN, "-c:a", "pcm_s24le", stage)
    integrated, peak = measure(exe, stage)
    # Duplicating mono to stereo changes integrated loudness. Measure both channels.
    gain = min(-16-integrated, -1.55-peak)
    file = work/"voice.wav"
    ff(exe, "-i", stage, "-af", f"volume={gain:.4f}dB", "-c:a", "pcm_s24le", file)
    integrated, peak = measure(exe, file)
    if not (-16.5 <= integrated <= -15.5 and peak <= -1.5):
        raise ValueError(f"需复核母带 {integrated} LUFS, {peak} dBTP")
    return integrated, peak


def boundaries(y, lines, count):
    """Use syllable estimates, then ASR prefixes, then a 20 ms RMS window."""
    lengths = [len(HAN.findall(s)) for s, _ in lines]
    points = [0]
    for i, target in enumerate(np.cumsum(lengths)[:-1], 1):
        start = points[-1]+int(.2*SR)
        stop = len(y)-int(.2*SR)*(len(lines)-i)
        guess = int(len(y)*target/sum(lengths))
        left, right = max(start, guess-SR), min(stop, guess+SR)
        if left >= right:
            raise ValueError("字幕时长过短，复核切行")
        for _ in range(5):
            mid = (left+right)//2
            if count(y[:mid]) < target:
                left = mid
            else:
                right = mid
        estimate = (left+right)//2
        grid = range(max(start, estimate-6720), min(stop, estimate+6720)+1, 48)
        best = min(grid, key=lambda k: (np.mean(y[k-480:k+480]**2), abs(k-estimate)))
        points.append(best)
    return points+[len(y)]


def stamp(sample):
    s, ms = divmod(round(sample*1000/SR), 1000)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def finish(data, rows, verified, out, count, digest):
    if not rows or len(rows) != len(verified) or not all(x["passed"] for x in verified):
        raise ValueError("还有未通过的片段")
    pieces = [np.zeros(9600, dtype="float32")]
    cursor = len(pieces[0])
    for i, (row, info) in enumerate(zip(rows, verified)):
        file = out/info["file"]
        if digest(file) != info["sha256"]:
            raise ValueError("质检后音频已改变")
        clip, sr = sf.read(file, dtype="float32")
        if sr != SR or clip.ndim != 1:
            raise ValueError("分段格式错误")
        if i:
            gap = 7680 if rows[i-1]["scene"] == row["scene"] else 14400
            pieces.append(np.zeros(gap, dtype="float32"))
            cursor += gap
        info.update(scene=row["scene"], start=cursor, stop=cursor+len(clip))
        pieces.append(clip)
        cursor += len(clip)
    pieces.append(np.zeros(28800, dtype="float32"))
    sf.write(out/"dry.wav", np.concatenate(pieces), SR, subtype="PCM_24")
    integrated, peak = master(data["ffmpeg"], out)
    y, sr = sf.read(out/"voice.wav", dtype="float32")
    if sr != SR or y.ndim != 2 or y.shape[1] != 2 or abs(len(y)-cursor-28800) > 48:
        raise ValueError("母带采样率、声道或时长异常")
    cues = []
    for row, info in zip(rows, verified):
        a, b = info["start"], info["stop"]
        cuts = boundaries(y[a:b, 0], row["lines"], count)
        for (_, show), left, right in zip(row["lines"], cuts, cuts[1:]):
            cues.append(f"{len(cues)+1}\n{stamp(a+left)} --> {stamp(a+right)}\n{show}\n")
    (out/"voice.srt").write_text("\n".join(cues), encoding="utf8")
    report = dict(version="v5turbo", speed_factor=1.0, rate=sr, channels=2, frames=len(y),
                  integrated_lufs=integrated, true_peak_dbtp=peak, cues=len(cues),
                  s1_sha256=digest(data["s1"]), audio_sha256=digest(out/"voice.wav"),
                  segments=verified)
    (out/"report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(f"OK {len(y)/sr:.3f}s, {integrated} LUFS, {peak} dBTP, {len(cues)} cues")
