# -*- coding: utf-8 -*-
"""独奏干录验证：全音域 pyin 逐音对表 + RMS 能量图 + 漏检检测。
铁律内置：pyin fmin=C2 fmax=A5 全音域；比较一律 MIDI 号（防等音异名误报）。
"""
import numpy as np
import librosa

from config import PYIN_FMIN, PYIN_FMAX, SR
from pipeline.letters import note_name


def _seg_f0(times, f0, s, e):
    m = (times >= s + 0.02) & (times <= e - 0.02)
    vals = f0[m]
    if len(vals) < 2:
        m = (times >= s) & (times <= e)
        vals = f0[m]
    valid = vals[~np.isnan(vals)]
    return valid


def _stable_f0(vals):
    """稳定段判定：中位数会被音尾滑音劫持（rec15/rec18 实测）。
    把帧级 MIDI 值按半音聚类取最大簇，簇内取中位 → 稳定音高。"""
    if len(vals) == 0:
        return None, False
    mid = float(np.median(vals))
    midis = librosa.hz_to_midi(vals)
    # 半音聚类取最大簇
    rounded = np.round(midis).astype(int)
    bins = {}
    for m in rounded:
        bins[int(m)] = bins.get(int(m), 0) + 1
    dom = max(bins, key=bins.get)
    cluster = midis[np.abs(midis - dom) < 0.6]
    stable = float(np.median(librosa.midi_to_hz(cluster)))
    return stable, abs(stable - mid) > 0.6  # 第二个返回值: 中位数是否被滑音污染


def _energy_svg(y, sr, notes, width=680, height=120):
    """全曲 RMS 包络 SVG，音符区间淡蓝铺底。"""
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=1024)[0]
    db = 20 * np.log10(rms + 1e-9)
    # 归一化到画面
    lo, hi = np.percentile(db, 2), db.max()
    pts_x = np.linspace(0, width, len(db))
    pts_y = height - (db - lo) / max(hi - lo, 1e-9) * (height - 8) - 4
    path = "M" + " L".join(f"{x:.1f},{yy:.1f}" for x, yy in zip(pts_x, pts_y))
    dur = len(y) / sr
    bands = "".join(
        f'<rect x="{n["start"]/dur*width:.1f}" y="0" width="{max((n["end"]-n["start"])/dur*width,1):.1f}" '
        f'height="{height}" fill="#3b82f6" opacity="0.10"/>'
        for n in notes
    )
    return (f'<svg viewBox="0 0 {width} {height}" width="100%" style="background:#f8fafc;'
            f'border:1px solid #e2e8f0">{bands}'
            f'<path d="{path}" fill="none" stroke="#334155" stroke-width="1.2"/></svg>')


def _missing_notes(y, sr, notes):
    """能量高却无音符覆盖的区段 = 疑似漏检（rec15 教训）。0.25s 步进。"""
    hop = int(0.25 * sr)
    bins = []
    for i in range(0, len(y) - hop, hop):
        seg = y[i:i + hop]
        bins.append((i / sr, 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)))
    if not bins:
        return []
    thresh = float(np.median([b[1] for b in bins])) + 6.0
    missing, cur = [], None
    for t, db in bins:
        covered = any(n["start"] - 0.1 <= t <= n["end"] + 0.1 for n in notes)
        hot = db > thresh
        if hot and not covered:
            cur = [t, t + 0.25] if cur is None else [cur[0], t + 0.25]
        else:
            if cur and cur[1] - cur[0] >= 0.4:
                missing.append({"start": round(cur[0], 2), "end": round(cur[1], 2)})
            cur = None
    if cur and cur[1] - cur[0] >= 0.4:
        missing.append({"start": round(cur[0], 2), "end": round(cur[1], 2)})
    return missing


def verify_solo(wav, notes, bpm, octave_down=True):
    y, sr = librosa.load(wav, sr=SR, mono=True)
    hop = 256
    f0, _, _ = librosa.pyin(y, fmin=librosa.note_to_hz(PYIN_FMIN),
                            fmax=librosa.note_to_hz(PYIN_FMAX), sr=sr,
                            frame_length=2048, hop_length=hop, switch_prob=0.1)
    times = librosa.times_like(f0, sr=sr, hop_length=hop)

    offset = -12 if octave_down else 0
    out = []
    for n in notes:
        vals = _seg_f0(times, f0, n["start"], n["end"])
        f, slid = _stable_f0(vals) if len(vals) else (None, False)
        target = n["midi"] + offset
        row = dict(n, model_name=note_name(n["midi"]),
                   target_name=note_name(target), target=target)
        if f is None:
            row.update(measured=None, verdict="无F0", diff=None, trace=[])
        else:
            midi = librosa.hz_to_midi(f)
            diff = midi - target
            verdict = "OK" if abs(diff) < 0.6 else ("近似" if abs(diff) < 1.0 else "不一致")
            row.update(measured_hz=round(f, 1),
                       measured_name=note_name(int(round(midi))),  # 统一等音拼写，防 A♯/Bb 误读
                       measured_midi=round(float(midi), 2), verdict=verdict, diff=round(float(diff), 2),
                       slide_note=bool(slid))
            if verdict == "不一致":
                m = (times >= n["start"]) & (times <= n["end"]) & ~np.isnan(f0)
                idx = np.where(m)[0][:: max(1, m.sum() // 40)][:40]  # 稀释到 ~40 点
                row["trace"] = [{"t": round(float(times[i]), 2), "hz": round(float(f0[i]), 1),
                                 "name": note_name(int(round(librosa.hz_to_midi(f0[i]))))}
                                for i in idx]
        out.append(row)

    summary = {v: sum(1 for r in out if r["verdict"] == v) for v in ("OK", "近似", "不一致", "无F0")}
    return {
        "rows": out, "summary": summary,
        "energy_svg": _energy_svg(y, sr, notes),
        "missing": _missing_notes(y, sr, notes),
        "octave_down": octave_down,
    }
