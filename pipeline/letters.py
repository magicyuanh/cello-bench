# -*- coding: utf-8 -*-
"""melody_instrumental.lab → 字母谱。
记谱约定（与 rec18 终稿一致）：chromatic 音名表（Eb/Ab/Bb），'—' 延长一拍，'|' 小节线。
"""
from pathlib import Path

NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]


def note_name(p):
    return NAMES[p % 12] + str(p // 12 - 1)


def load_lab(lab_path):
    notes = []
    with open(lab_path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 3:
                notes.append((float(parts[0]), float(parts[1]), int(float(parts[2]))))
    notes.sort()
    return notes


def to_letters(notes, bpm, shift=0):
    """按小节组织，返回 (per-note 明细, 小节文本行)。时值按拍数折算。
    shift: 显示用八度修正（干录 -12），只改显示不改 lab 数据。"""
    beat = 60.0 / bpm
    bar_len = 4 * beat
    detail = []
    bars = {}
    for s, e, p in notes:
        bar = int(s // bar_len) + 1
        beats = (e - s) / beat
        detail.append({
            "idx": len(detail) + 1, "start": round(s, 2), "end": round(e, 2),
            "midi": p, "name": note_name(p + shift), "beats": round(beats, 2), "bar": bar,
        })
        bars.setdefault(bar, []).append(detail[-1])

    lines = []
    for bar in sorted(bars):
        toks = []
        for n in bars[bar]:
            ext = max(0, min(3, int(round(n["beats"])) - 1))
            toks.append(n["name"] + "—" * ext)
        lines.append("| " + " ".join(toks) + " |")
    return detail, lines


def render(lab_path, bpm, shift=0):
    detail, lines = to_letters(load_lab(lab_path), bpm, shift)
    text = f"共 {len(detail)} 个音 / {bpm:g} BPM / 4/4\n\n" + "\n".join(lines)
    return {"detail": detail, "text": text}
