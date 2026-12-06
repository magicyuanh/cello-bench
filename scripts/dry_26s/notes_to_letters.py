# -*- coding: utf-8 -*-
"""把 melody_instrumental.lab 转成音名序列(G小调, 82BPM, 4/4)。"""
bpm = 82.0
beat = 60 / bpm          # 一拍时长
bar_len = 4 * beat       # 一小节

NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']

def note_name(p):
    return NAMES[p % 12] + str(p // 12 - 1)

def dur_mark(db):
    """按拍数给个直观记号"""
    if db < 0.4:  return "♪短"
    if db < 0.9:  return "1拍"
    if db < 1.6:  return "2拍"
    if db < 2.5:  return "3拍"
    return "4拍+"

notes = []
with open('melody_instrumental.lab', encoding='utf-8') as f:
    for line in f:
        parts = line.split()
        if len(parts) >= 3:
            s, t, p = float(parts[0]), float(parts[1]), int(float(parts[2]))
            notes.append((s, t, p))

notes.sort()
print("G小调 / 4/4 / 82BPM / 共 %d 个音" % len(notes))
print()
cur_bar = 0
for s, t, p in notes:
    bar = int(s // bar_len) + 1
    if bar != cur_bar:
        cur_bar = bar
        print("--- 第 %d 小节 ---" % bar)
    db = (t - s) / beat
    print("  %.2fs  %-4s  %.2f拍 %s" % (s, note_name(p), db, dur_mark(db)))
