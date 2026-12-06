"""9 秒干录样例验证: 全曲逐帧 pyin 轨迹 + 逐音区间对表"""
import numpy as np, librosa

WAV = sys.argv[1] if len(sys.argv) > 1 else 'dry_gm_118bpm_9s.wav'  # 输入路径由命令行给出
y, sr = librosa.load(WAV, sr=22050, mono=True)
hop = 128
f0, voiced, vprob = librosa.pyin(
    y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("A5"),
    sr=sr, frame_length=2048, hop_length=hop, switch_prob=0.1,
)
times = librosa.times_like(f0, sr=sr, hop_length=hop)

# 逐 0.1s 轨迹
print("全曲音高轨迹 (每 0.1s, 仅显示可信帧):")
print("-" * 52)
t = 0.0
while t < len(y) / sr:
    m = (times >= t) & (times < t + 0.1)
    if m.sum():
        seg, vp = f0[m], vprob[m]
        v = ~np.isnan(seg)
        if v.sum() >= 2 and vp[v].mean() > 0.5:
            f = np.nanmedian(seg)
            print(f"{t:5.1f}s  {f:7.1f}Hz  {librosa.hz_to_note(f)}")
    t += 0.1

# 模型 8 个音的区间对表
MODEL = [
    (5.10, 5.36, 67), (5.36, 5.62, 70), (5.62, 5.88, 69), (5.88, 6.14, 66),
    (6.14, 6.36, 63), (6.36, 6.58, 62), (6.58, 6.84, 58), (6.84, 6.97, 57),
]
print("\n逐音验证 (模型判 vs pyin 实测):")
print("-" * 60)
names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
ok = 0
for i, (t0, t1, midi) in enumerate(MODEL, 1):
    m = (times >= t0) & (times < t1)
    seg, vp = f0[m], vprob[m]
    v = ~np.isnan(seg)
    if v.sum() < 2:
        print(f"音{i} 区间 {t0:.2f}-{t1:.2f}s: 无有效基频")
        continue
    f = np.nanmedian(seg)
    got_midi = int(round(librosa.hz_to_midi(f)))
    hit = "OK " if got_midi == midi else f"DIFF(模型{midi}={names[midi%12]}{midi//12-1})"
    if got_midi == midi:
        ok += 1
    gn = names[got_midi % 12] + str(got_midi // 12 - 1)
    mn = names[midi % 12] + str(midi // 12 - 1)
    print(f"音{i} [{hit}] 模型 {mn:4s} -> 实测 {gn:4s} ({f:6.1f}Hz)")
print("-" * 60)
print(f"验证: {ok}/{len(MODEL)}")
