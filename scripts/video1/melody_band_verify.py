# 决定性验证：pyin 限制在旋律带（模型音域 F4-D5 = 349-587Hz，放宽到 300-700Hz）
# 若旋律真在模型八度 → 全曲跟踪良好且与模型一致；若旋律低八度 → 该带基本无跟踪
import numpy as np, librosa

WAV = sys.argv[1] if len(sys.argv) > 1 else 'audio.wav'  # 输入路径由命令行给出
LAB = sys.argv[2] if len(sys.argv) > 2 else 'melody_instrumental.lab'  # 输入路径由命令行给出
y, sr = librosa.load(WAV, sr=22050, mono=True)
hop = 128

# 只跟踪旋律带
f0m, vm, vpm = librosa.pyin(y, fmin=300, fmax=700, sr=sr,
                            frame_length=2048, hop_length=hop, switch_prob=0.1)
tm = librosa.times_like(f0m, sr=sr, hop_length=hop)

notes = []
for line in open(LAB, encoding="utf-8"):
    a, b, p = line.split()
    notes.append((float(a), float(b), int(p)))

names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
nn = lambda p: names[p % 12] + str(p // 12 - 1)

print("旋律带 pyin(300-700Hz) vs 模型逐音对表：")
ok = 0; has = 0
for i, (s, e, p) in enumerate(notes):
    m = (tm >= s + 0.03) & (tm <= e - 0.03)
    seg = f0m[m]; v = ~np.isnan(seg)
    if v.sum() >= 3:
        has += 1
        f = np.nanmedian(seg)
        gm = int(round(librosa.hz_to_midi(f)))
        match = gm % 12 == p % 12 and abs(gm - p) <= 1
        if match: ok += 1
        dev = 1200 * np.log2(f / (440 * 2 ** ((p - 69) / 12)))
        flag = "OK" if match else "X "
        print(f"音{i+1:2d} [{flag}] 模型={nn(p):4s} 带内实测={librosa.hz_to_note(f):5s}"
              f"({f:6.1f}Hz) 偏差{dev:+6.0f}音分 帧数{int(v.sum())}")
    else:
        print(f"音{i+1:2d} [??] 模型={nn(p):4s} 旋律带无跟踪帧({int(v.sum())})")

print(f"\n带内跟踪覆盖: {has}/{len(notes)}，模型一致: {ok}/{len(notes)}")

# 全曲旋律带跟踪率（对照：若旋律低八度，跟踪率应很低）
allv = ~np.isnan(f0m)
print(f"全曲旋律带有声帧占比: {allv.mean()*100:.0f}%")
