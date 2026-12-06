# -*- coding: utf-8 -*-
"""用 librosa pyin(全音域 C2-A5) 对 26 秒干录样例做最终八度裁决 + 独立重转写。
对照: SheetSage2 判 D6(终音) / 老脚本 A4 封顶判 D4(终音) / 手搓自相关判 D5。
"""
import os

import numpy as np
import librosa

SRC = os.path.join(os.path.dirname(__file__), "..", "..", "samples", "dry_gm_82bpm_26s.wav")  # 仓库内样例
y, sr = librosa.load(SRC, sr=22050, mono=True)

# 1) 终音段(19.5s 起)精确 F0
seg = y[int(19.5 * sr):int(25.2 * sr)]
f0s, vp, _ = librosa.pyin(seg, fmin=librosa.note_to_hz("C2"),
                          fmax=librosa.note_to_hz("A5"), sr=sr,
                          frame_length=2048, switch_prob=0.1)
valid = f0s[~np.isnan(f0s)]
print("== 终音段 19.5-25.2s ==")
print("pyin 有效帧: %d, F0 中位数 %.1f Hz, 10/90 分位 %.1f/%.1f Hz"
      % (len(valid), np.median(valid), np.percentile(valid, 10), np.percentile(valid, 90)))
med = np.median(valid)
print("→ 音名: %s (MIDI %.2f)" % (librosa.hz_to_note(med), librosa.hz_to_midi(med)))

# 2) 全曲 pyin 音符切分(与 SheetSage2 结果对照)
f0, voiced, vprob = librosa.pyin(y, fmin=librosa.note_to_hz("C2"),
                                 fmax=librosa.note_to_hz("A5"), sr=sr,
                                 frame_length=2048, switch_prob=0.1)
hop = 512
times = librosa.times_like(f0, sr=sr, hop_length=hop)
notes = []
i = 0
while i < len(f0):
    if voiced[i] and vprob[i] > 0.7 and not np.isnan(f0[i]):
        j = i
        while j < len(f0) and voiced[j] and vprob[j] > 0.5 and not np.isnan(f0[j]):
            j += 1
        if (j - i) * hop / sr >= 0.15:  # >=150ms 的段
            med_f = np.nanmedian(f0[i:j])
            notes.append((times[i], times[j - 1], med_f))
        i = j
    else:
        i += 1

print("\n== 全曲 pyin 音符序列(>=150ms, 共 %d 个) ==" % len(notes))
all_midi = [librosa.hz_to_midi(n[2]) for n in notes]
for s, e, f in notes:
    m = librosa.hz_to_midi(f)
    print("%.2f-%.2fs  %-5s (MIDI %.1f, %.2f拍@82bpm)"
          % (s, e, librosa.hz_to_note(f), m, (e - s) / (60 / 82)))
mx = int(round(max(all_midi)))
print("\n全曲最高音: %s (MIDI %d)" % (librosa.midi_to_note(mx), mx))
print("参考: D4=MIDI62(293.7Hz) D5=MIDI74(587.3Hz) D6=MIDI86(1174.7Hz)")
