# 逐音验证 video1 成品转录结果（铁律：全音域 pyin + 能量对照 + MIDI 号比较）
import numpy as np, librosa

WAV = sys.argv[1] if len(sys.argv) > 1 else 'audio.wav'  # 输入路径由命令行给出
LAB = sys.argv[2] if len(sys.argv) > 2 else 'melody_instrumental.lab'  # 输入路径由命令行给出

y, sr = librosa.load(WAV, sr=22050, mono=True)
hop = 128
f0, voiced, vprob = librosa.pyin(
    y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("A6"),
    sr=sr, frame_length=2048, hop_length=hop, switch_prob=0.1)
t = librosa.times_like(f0, sr=sr, hop_length=hop)
rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
rdb = librosa.amplitude_to_db(rms, ref=np.max)

# 读转录 lab
notes = []
for line in open(LAB, encoding="utf-8"):
    a, b, p = line.split()
    notes.append((float(a), float(b), int(p)))

names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
nn = lambda p: names[p % 12] + str(p // 12 - 1)

print(f"转录 {len(notes)} 音，逐音 pyin 对表（目标=模型原判，看是否整体高八度/音名错）：")
print()
ok = 0
for i, (s, e, p) in enumerate(notes):
    m = (t >= s + 0.03) & (t <= e - 0.03)  # 去掉起音/释音瞬态
    seg = f0[m]
    v = ~np.isnan(seg)
    dur = e - s
    if v.sum() >= 3:
        f = np.nanmedian(seg)
        got_midi = int(round(librosa.hz_to_midi(f)))
        target_midi = p
        oct_diff = (got_midi - target_midi) / 12.0
        name_match = got_midi % 12 == p % 12
        if name_match:
            ok += 1
        flag = "OK " if name_match else "X  "
        octv = ""
        if name_match and got_midi != target_midi:
            octv = f"  <- 八度差 {int(got_midi - target_midi)} 半音"
        # 稳定性：帧间分位
        q10, q90 = np.nanpercentile(seg[v], [10, 90])
        stab = "" if (q90 - q10) < 15 else "  [滑音/不稳]"
        print(f"音{i+1:2d} [{flag}] {s:6.2f}-{e:6.2f}s ({dur:4.2f}s) 模型={nn(p):4s}"
              f" 实测={librosa.hz_to_note(f):5s}({f:6.1f}Hz, MIDI {got_midi}) "
              f"10-90分位 {q10:.0f}-{q90:.0f}Hz{stab}{octv}")
    else:
        db = rdb[(t >= s) & (t <= e)].mean() if m.sum() else float("nan")
        print(f"音{i+1:2d} [??] {s:6.2f}-{e:6.2f}s ({dur:4.2f}s) 模型={nn(p):4s} 无有效帧 (能量 {db:.1f}dB)")

print(f"\n音名一致: {ok}/{len(notes)}")

# 漏检检查：转录无音区段但能量高
print("\n== 漏检检查（转录无音区段的能量） ==")
cov = np.zeros(len(t), dtype=bool)
for s, e, p in notes:
    cov |= (t >= s) & (t < e)
gaps = []
in_gap = False
for i in range(len(t)):
    if not cov[i] and not in_gap:
        gs = t[i]; in_gap = True
    elif cov[i] and in_gap:
        gaps.append((gs, t[i])); in_gap = False
if in_gap:
    gaps.append((gs, t[-1]))
for gs, ge in gaps:
    if ge - gs > 0.25:
        m = (t >= gs) & (t < ge)
        seg = f0[m]; v = ~np.isnan(seg)
        db = rdb[m].mean()
        f_med = np.nanmedian(seg[v]) if v.sum() > 3 else float("nan")
        info = f"F0中位 {f_med:.1f}Hz({librosa.hz_to_note(f_med)}) 帧{int(v.sum())}" if not np.isnan(f_med) else "无有效F0"
        print(f"  空档 {gs:5.2f}-{ge:5.2f}s ({ge-gs:4.2f}s) 能量 {db:6.1f}dB  {info}")
