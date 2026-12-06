# 全曲 35 音窄带能量对表：模型音 f0 vs 低八度 f0/2 的频谱幅度对比
# 判定每音真实八度归属（复调音频，用窄带峰值能量而非 pyin 单 F0）
import numpy as np, librosa

WAV = sys.argv[1] if len(sys.argv) > 1 else 'audio.wav'  # 输入路径由命令行给出
LAB = sys.argv[2] if len(sys.argv) > 2 else 'melody_instrumental.lab'  # 输入路径由命令行给出
y, sr = librosa.load(WAV, sr=22050, mono=True)

notes = []
for line in open(LAB, encoding="utf-8"):
    a, b, p = line.split()
    notes.append((float(a), float(b), int(p)))

names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
nn = lambda p: names[p % 12] + str(p // 12 - 1)

def band_amp(seg, freq, bw=4.0):
    """窄带峰值幅度：freq ± 4Hz 内最大谱线"""
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    freqs = np.fft.rfftfreq(len(seg), 1 / sr)
    m = (freqs >= freq - bw) & (freqs <= freq + bw)
    return spec[m].max() if m.sum() else 0.0

print(f"{'音':>4} {'区间':>16} {'模型':>5} | {'f0幅度':>7} {'f0/2幅度':>8} | 比值 判定")
print("-" * 66)
votes = 0
for i, (s, e, p) in enumerate(notes):
    a, b = s + 0.05, e - 0.05
    if b - a < 0.15:
        a, b = s, e
    seg = y[int(a * sr):int(b * sr)]
    f0 = 440 * 2 ** ((p - 69) / 12)
    amp_hi = band_amp(seg, f0)
    amp_lo = band_amp(seg, f0 / 2)
    ratio = amp_hi / (amp_lo + 1e-9)
    # 判定：hi 强 = 模型八度对；lo 强 = 实际低八度
    if ratio > 1.8:
        v, mark = "模型对", "✓"
        votes += 1
    elif ratio < 0.55:
        v, mark = "低八度", "↓"
    else:
        v, mark = "双八度/模糊", "~"
    print(f"音{i+1:2d} {s:6.2f}-{e:6.2f}s {nn(p):>5} | {amp_hi:7.1f} {amp_lo:8.1f} | {ratio:4.2f} {mark} {v}")

print(f"\n模型八度直接成立: {votes}/{len(notes)}")
