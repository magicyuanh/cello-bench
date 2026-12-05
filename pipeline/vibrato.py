# -*- coding: utf-8 -*-
"""带伴奏成品验证：颤音指纹（pyin 单 F0 会被伴奏劫持，禁用）。
方法：复数解调提取候选频率的瞬时频率；揉弦深度(10-90音分分位)>15 且 3-10Hz 摆动 = 演奏旋律。
每个音符测两个候选带：模型音高、其低八度。
"""
import numpy as np
import librosa
from scipy.signal import butter, filtfilt

from config import SR
from pipeline.letters import note_name


def vibrato_profile(seg, f0, sr, bw=12.0):
    """返回 (瞬时频率中位, 揉弦深度音分, 主摆动频率Hz)；能量不足返回 None。"""
    t = np.arange(len(seg)) / sr
    ana = seg * np.exp(-2j * np.pi * f0 * t)
    b, a = butter(4, bw / (sr / 2))
    z = filtfilt(b, a, ana)
    inst_f = np.diff(np.unwrap(np.angle(z))) / (2 * np.pi) * sr + f0
    inst_f = inst_f[len(seg) // 6: -len(seg) // 6]
    inst_f = inst_f[np.abs(inst_f - f0) < 40]
    if len(inst_f) < 50:
        return None
    med = np.median(inst_f)
    cents = 1200 * np.log2(inst_f / med)
    depth = np.percentile(cents, 90) - np.percentile(cents, 10)
    x = inst_f - med
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    fr = np.fft.rfftfreq(len(x), 1 / sr)
    m = (fr >= 3) & (fr <= 10)
    vib_hz = float(fr[m][np.argmax(spec[m])]) if m.sum() else 0.0
    return float(med), float(depth), vib_hz


def verify_accompanied(wav, notes, bpm):
    y, sr = librosa.load(wav, sr=SR, mono=True)
    out = []
    for n in notes:
        dur = n["end"] - n["start"]
        s = n["start"] + min(0.10, dur * 0.2)
        e = n["end"] - min(0.10, dur * 0.2)
        seg = y[int(s * sr):int(e * sr)]
        if len(seg) < 50:
            seg = y[int(n["start"] * sr):int(n["end"] * sr)]
        if len(seg) > 50:
            seg = seg / (np.abs(seg).max() + 1e-9)
        row = dict(n, model_name=note_name(n["midi"]), verdict="能量不足", detail=[])
        f_model = 440.0 * 2 ** ((n["midi"] - 69) / 12)
        for label, f in ((note_name(n["midi"]), f_model),
                         (note_name(n["midi"] - 12) + "(低八度)", f_model / 2)):
            r = vibrato_profile(seg, f, sr)
            if r is None:
                row["detail"].append({"band": label, "status": "能量不足"})
                continue
            med, depth, vhz = r
            row["detail"].append({
                "band": label, "median_hz": round(med, 1), "depth_cents": round(depth, 1),
                "wobble_hz": round(vhz, 1),
                "vibrato": depth > 15 and vhz > 0,
            })
        bands = row["detail"]
        if bands and len(bands) == 2 and all(b.get("status") is None for b in bands):
            if bands[0]["vibrato"] and not bands[1]["vibrato"]:
                row["verdict"] = "OK(模型音=旋律)"
            elif bands[1]["vibrato"] and not bands[0]["vibrato"]:
                row["verdict"] = "旋律在低八度"
            elif bands[0]["vibrato"] and bands[1]["vibrato"]:
                row["verdict"] = "两带都揉(需人工)"
            else:
                row["verdict"] = "伴奏/谐波(需人工)"
        out.append(row)

    summary = {}
    for r in out:
        summary[r["verdict"]] = summary.get(r["verdict"], 0) + 1
    return {"rows": out, "summary": summary, "mode": "accompanied"}
