# -*- coding: utf-8 -*-
"""逐音符终检: 按 SheetSage2 切分的 27 个音符区间, 用全音域 pyin 逐段测 F0,
与"修正版字母谱"(模型整体降一八度) 一一对表, 输出每个音的判定。
"""
import os

import numpy as np
import librosa

SRC = os.path.join(os.path.dirname(__file__), "..", "..", "samples", "dry_gm_82bpm_26s.wav")  # 仓库内样例
LAB = os.path.join(os.path.dirname(__file__), "..", "..", "samples", "dry_gm_82bpm_26s.lab")  # 仓库内终稿标注

y, sr = librosa.load(SRC, sr=22050, mono=True)
print("全曲 pyin (C2-A5, hop=256, frame=2048) ...", flush=True)
hop = 256
f0, voiced, vprob = librosa.pyin(y, fmin=librosa.note_to_hz("C2"),
                                 fmax=librosa.note_to_hz("A5"), sr=sr,
                                 frame_length=2048, hop_length=hop,
                                 switch_prob=0.1)
times = librosa.times_like(f0, sr=sr, hop_length=hop)

notes = []
with open(LAB, encoding="utf-8") as f:
    for line in f:
        a, b, c = line.split()
        notes.append((float(a), float(b), int(c)))
notes.sort()

def seg_f0(s, e):
    m = (times >= s + 0.02) & (times <= e - 0.02)
    vals = f0[m]
    if len(vals) < 2:  # 太短则放宽
        m = (times >= s) & (times <= e)
        vals = f0[m]
    valid = vals[~np.isnan(vals)]
    return float(np.median(valid)) if len(valid) else None

def nm(midi):
    return librosa.midi_to_note(int(round(midi)))

beat = 60 / 82
bar_len = 4 * beat
print("%-4s %-12s %-7s %-10s %-9s %-7s" % ("#", "区间(s)", "模型", "修正(降8度)", "pyin实测", "判定"))
corrected = []
for idx, (s, e, p) in enumerate(notes, 1):
    f = seg_f0(s, e)
    model_name = nm(p)
    fix_name = nm(p - 12)
    if f is None:
        print("%-4d %-12s %-7s %-10s %-9s %s" % (idx, "%.2f-%.2f" % (s, e), model_name, fix_name, "无F0", "??"))
        corrected.append((s, e, p - 12, "??"))
        continue
    midi = librosa.hz_to_midi(f)
    meas = nm(midi)
    # 判定: 与修正版同音名(忽略八度标记差1的情况)
    diff = midi - (p - 12)
    verdict = "OK" if abs(diff) < 0.6 else ("近似" if abs(diff) < 1.0 else "不一致(%+.1f半音)" % diff)
    print("%-4d %-12s %-7s %-10s %-9s(%.1fHz) %s" % (idx, "%.2f-%.2f" % (s, e), model_name, fix_name, meas, f, verdict))
    corrected.append((s, e, p - 12, verdict))

print("\n== 修正版字母谱终稿 ==")
cur = 0
for s, e, p, v in corrected:
    bar = int(s // bar_len) + 1
    if bar != cur:
        cur = bar
        print(" | ", end="")
    print(nm(p), end=" ")
print("|")
