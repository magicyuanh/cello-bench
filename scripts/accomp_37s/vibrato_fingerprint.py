# 颤音指纹判别：复调混音中区分"旋律(有揉弦FM)"与"伴奏(稳如磐石)"
# 方法：复数解调——对候选频率 f 的窄带信号做 e^{-i2πft} 搬移 + 低通，
#       相位导数 = 瞬时频率，看有没有 5-8Hz 的周期性摆动(揉弦)
import numpy as np, librosa
from scipy.signal import butter, filtfilt

WAV = sys.argv[1] if len(sys.argv) > 1 else 'audio.wav'  # 输入路径由命令行给出
y, sr = librosa.load(WAV, sr=22050, mono=True)

def vibrato_profile(seg, f0, sr, bw=12.0):
    """返回 (瞬时频率中位, 揉弦深度音分, 主摆动频率)"""
    t = np.arange(len(seg)) / sr
    ana = seg * np.exp(-2j * np.pi * f0 * t)          # 搬移到 0Hz
    b, a = butter(4, bw / (sr / 2))                    # ±bw Hz 低通
    z = filtfilt(b, a, ana)
    inst_f = np.diff(np.unwrap(np.angle(z))) / (2 * np.pi) * sr + f0
    inst_f = inst_f[len(seg) // 6: -len(seg) // 6]     # 去掉两端瞬态
    inst_f = inst_f[np.abs(inst_f - f0) < 40]          # 去野点
    if len(inst_f) < 50:
        return None
    med = np.median(inst_f)
    cents = 1200 * np.log2(inst_f / med)
    depth = np.percentile(cents, 90) - np.percentile(cents, 10)
    # 主摆动频率：对去均值瞬时频率做 FFT 找 3-10Hz 主峰
    x = inst_f - med
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    fr = np.fft.rfftfreq(len(x), 1 / sr)
    m = (fr >= 3) & (fr <= 10)
    vib_hz = fr[m][np.argmax(spec[m])] if m.sum() else 0
    return med, depth, vib_hz

# 争议段：(标签, 起止, [(候选名, 频率), ...]) —— 模型音、其低八度、段内最强峰都测
CASES = [
    ("音1 0.01-1.53 模型G#4", 0.10, 1.43,
     [("G#4(模型)", 415.3), ("G#3(低八度)", 207.7), ("E4(段内最强)", 329.6)]),
    ("音5 8.44-10.17 模型B4", 8.60, 10.05,
     [("B4(模型)", 493.9), ("B3(低八度)", 246.9), ("F#4(段内次强)", 370.0)]),
    ("音14 21.83-22.24 模型D5", 21.87, 22.22,
     [("D5(模型)", 587.3), ("D4(低八度)", 293.7), ("A3(和声)", 220.0)]),
    ("音30 33.2-34.76 模型F#4", 33.35, 34.65,
     [("F#4(模型)", 370.0), ("F#3(低八度)", 185.0)]),
    ("音12 19.37-20.19 模型E4(快音,基准)", 19.45, 20.10,
     [("E4(模型)", 329.6)]),
]

print("候选频带瞬时频率分析（揉弦深度 = 10-90音分分位宽度，>15音分且3-10Hz主峰 = 演奏旋律）：\n")
for label, s, e, cands in CASES:
    seg = y[int(s * sr):int(e * sr)]
    seg = seg / (np.abs(seg).max() + 1e-9)
    print(f"{label}")
    for name, f in cands:
        r = vibrato_profile(seg, f, sr)
        if r is None:
            print(f"   {name:14s} 能量不足")
            continue
        med, depth, vhz = r
        verdict = "★旋律(有揉弦)" if depth > 15 else "  伴奏/谐波(稳)"
        print(f"   {name:14s} 中位{med:7.1f}Hz  揉弦深度{depth:5.1f}音分  摆动{vhz:4.1f}Hz  {verdict}")
    print()
