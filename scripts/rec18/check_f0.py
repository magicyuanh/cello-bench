# -*- coding: utf-8 -*-
"""对 final_note.wav (19.5s起的尾音) 做基频检测,验证最后一个音到底是 D4/D5/D6。"""
import numpy as np
import wave

with wave.open('final_note.wav', 'rb') as w:
    sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64)
x = x / np.abs(x).max()
sr = 48000

def f0_autocorr(seg, sr, fmin=50, fmax=1500):
    seg = seg - seg.mean()
    seg = seg * np.hanning(len(seg))
    ac = np.correlate(seg, seg, mode='full')[len(seg) - 1:]
    ac /= ac[0] + 1e-12
    lo, hi = int(sr / fmax), int(sr / fmin)
    lag = lo + np.argmax(ac[lo:hi])
    return sr / lag, ac[lag]

# 每 0.5s 一帧
frame = int(sr * 0.5)
print("时间段(相对19.5s)   F0(Hz)    最近音名   峰值强度")
names = {293.66: 'D4', 587.33: 'D5', 1174.66: 'D6', 220.0: 'A3', 440.0: 'A4', 880.0: 'A5'}
for i in range(0, len(x) - frame, frame):
    seg = x[i:i + frame]
    if np.abs(seg).max() < 0.02:
        continue
    f0, strength = f0_autocorr(seg, sr)
    # 找最近的参考音
    import math
    midi = 69 + 12 * math.log2(f0 / 440)
    names_all = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']
    nm = names_all[int(round(midi)) % 12] + str(int(round(midi)) // 12 - 1)
    print("%4.1f - %4.1fs      %7.2f   %-4s      %.2f" % (i / sr, (i + frame) / sr, f0, nm, strength))

print()
print("参考: D4=293.66Hz(MIDI62)  D5=587.33Hz(MIDI74)  D6=1174.66Hz(MIDI86)")
