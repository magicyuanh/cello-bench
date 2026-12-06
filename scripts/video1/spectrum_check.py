# FFT 频谱铁证：争议音段同时检查"模型音高"与"pyin实测音高"的能量归属
import numpy as np, librosa

WAV = sys.argv[1] if len(sys.argv) > 1 else 'audio.wav'  # 输入路径由命令行给出
y, sr = librosa.load(WAV, sr=22050, mono=True)

names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
def hz2n(f):
    m = 69 + 12 * np.log2(f / 440)
    return names[int(round(m)) % 12] + str(int(round(m)) // 12 - 1)

# (标签, 起s, 止s, 模型音MIDI, pyin实测Hz)
CASES = [
    ("音1 0.01-1.53",  0.10, 1.40, 68, 108.7),   # 模型G#4 vs 实测A2
    ("音3 3.31-5.01",  3.45, 4.90, 66, 186.1),   # 模型F#4 vs 实测F#3
    ("音5 8.44-10.17", 8.60, 10.05, 71, 124.2),  # 模型B4 vs 实测B2
    ("音10 17.71-18.54", 17.78, 18.48, 68, 430.0),# 模型G#4 vs 实测A4
    ("音14 21.83-22.24", 21.90, 22.20, 74, 73.8), # 模型D5 vs 实测D2
    ("音22 26.71-28.33", 26.85, 28.20, 68, 107.5),# 模型G#4 vs 实测A2
    ("音29 32.41-33.20", 32.50, 33.10, 64, 174.6),# 模型E4 vs 实测F3
]

print("每段列出 60-900Hz 内最强 6 个谱峰（* = 与模型音/实测音吻合）：")
for label, s, e, mm, meas in CASES:
    seg = y[int(s * sr):int(e * sr)]
    seg = seg - seg.mean()
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    freqs = np.fft.rfftfreq(len(seg), 1 / sr)
    m = (freqs >= 60) & (freqs <= 900)
    fr, sp = freqs[m], spec[m]
    peaks = []
    for i in range(2, len(sp) - 2):
        if sp[i] > sp[i - 2] and sp[i] > sp[i + 2] and sp[i] > sp.max() * 0.10:
            peaks.append((fr[i], sp[i] / sp.max()))
    peaks.sort(key=lambda x: -x[1])
    tgt_model = 440 * 2 ** ((mm - 69) / 12)
    print(f"\n{label}  模型={names[mm%12]}{mm//12-1}({tgt_model:.0f}Hz)  pyin实测={meas:.0f}Hz({hz2n(meas)})")
    shown = []
    for f, a in peaks:
        if any(abs(f - g) < 6 for g in shown):
            continue
        shown.append(f)
        tag = ""
        if abs(f - tgt_model) < 8: tag += " ←模型音"
        if abs(f - meas) < 8: tag += " ←pyin实测"
        if len(shown) <= 6:
            print(f"   {f:7.1f}Hz  幅度{a:5.2f}  {hz2n(f):4s}{tag}")
