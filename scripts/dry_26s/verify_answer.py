"""验收 MiniMax 生成的答句：逐帧 pyin 检测音高，切分成音符并与目标音列对比"""
import numpy as np, librosa, sys

WAV = sys.argv[1] if len(sys.argv) > 1 else 'answer_minimax_seed123.wav'  # 输入路径由命令行给出
TARGET = ["D5", "C5", "Bb4", "A4", "G4", "F#4", "G4"]

y, sr = librosa.load(WAV, sr=22050, mono=True)
print(f"载入: {len(y)/sr:.1f}s @ {sr}Hz")

hop = 256
f0, voiced, vprob = librosa.pyin(
    y,
    fmin=librosa.note_to_hz("C2"),
    fmax=librosa.note_to_hz("A5"),
    sr=sr, frame_length=2048, hop_length=hop, switch_prob=0.1,
)
times = librosa.times_like(f0, sr=sr, hop_length=hop)

# 逐 0.2s 采样，取该窗口内有效帧的中位音高
print("\n时间轴音高轨迹 (每 0.2s):")
print("-" * 62)
traj = []
t = 0.0
while t < len(y) / sr:
    m = (times >= t) & (times < t + 0.2)
    if m.sum():
        seg = f0[m]
        vp = vprob[m]
        valid = ~np.isnan(seg)
        if valid.sum() >= 3 and vp[valid].mean() > 0.5:
            f = np.nanmedian(seg)
            note = librosa.hz_to_note(f)
            traj.append((t, f, note, vp[valid].mean()))
    t += 0.2

for t, f, note, p in traj:
    print(f"{t:5.1f}s  {f:7.1f}Hz  {note:5s}  (可信度 {p:.2f})")

# 切分成音符段（相邻音名变化才分段）
print("\n切分后的音符序列:")
print("-" * 62)
segs = []
if traj:
    cur = [traj[0]]
    for item in traj[1:]:
        if item[2] == cur[-1][2]:
            cur.append(item)
        else:
            segs.append(cur)
            cur = [item]
    segs.append(cur)

# 合并过短段(<0.4s)到相邻同向段
merged = []
for s in segs:
    dur = len(s) * 0.2
    if merged and dur < 0.4:
        merged[-1].extend(s)
    else:
        merged.append(s)

result = []
for s in merged:
    fs = [x[1] for x in s]
    result.append((s[0][0], s[-1][0] + 0.2, np.median(fs), s[0][2], np.median(fs)))

for i, (t0, t1, f, note, med) in enumerate(result, 1):
    print(f"音{i:2d}: {t0:5.1f}-{t1:5.1f}s ({t1-t0:4.1f}s)  {f:7.1f}Hz  {note}")

print("\n" + "=" * 62)
print(f"目标音列: {' -> '.join(TARGET)}")
print(f"实际音列: {' -> '.join(r[3] for r in result)}")
