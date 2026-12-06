# 补测 5 个争议长音的颤音指纹
import numpy as np, librosa
from scipy.signal import butter, filtfilt

def vibrato_profile(seg, f0, sr, bw=12.0):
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
    vhz = fr[m][np.argmax(spec[m])] if m.sum() else 0
    return med, depth, vhz

y, sr = librosa.load(sys.argv[1] if len(sys.argv) > 1 else "audio.wav", sr=22050, mono=True)
CASES = [
    ("音2 1.53-3.31 模型C#5", 1.70, 3.20, [("C#5(模型)", 554.4), ("C#4(低八度)", 277.2), ("E4(段内最强)", 329.6)]),
    ("音13 20.19-21.83 模型A4", 20.35, 21.70, [("A4(模型)", 440.0), ("A3(低八度)", 220.0)]),
    ("音27 29.99-31.61 模型F#4", 30.15, 31.45, [("F#4(模型)", 370.0), ("F#3(低八度)", 185.0)]),
    ("音22 26.71-28.33 模型G#4", 26.90, 28.15, [("G#4(模型)", 415.3), ("G#3(低八度)", 207.7), ("E4(段内最强)", 329.6)]),
    ("音8 13.57-16.90 模型F#4", 13.75, 16.70, [("F#4(模型)", 370.0), ("F#3(低八度)", 185.0), ("A3(和声)", 220.0)]),
]
for label, s, e, cands in CASES:
    seg = y[int(s * sr):int(e * sr)]
    seg = seg / (np.abs(seg).max() + 1e-9)
    print(label)
    for name, f in cands:
        r = vibrato_profile(seg, f, sr)
        if r is None:
            print(f"   {name:14s} 能量不足")
            continue
        med, depth, vhz = r
        verdict = "★旋律(有揉弦)" if depth > 15 else "  伴奏/谐波(稳)"
        print(f"   {name:14s} 中位{med:7.1f}Hz  揉弦深度{depth:5.1f}音分  摆动{vhz:4.1f}Hz  {verdict}")
    print()
