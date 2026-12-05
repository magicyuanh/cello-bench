# -*- coding: utf-8 -*-
"""lab 音符 → ABC 记谱（五线谱源文本，abcjs/abcm2ps/MuseScore 通用）。
单声部、按小节组装、补休止符；八度修正只影响显示（与字母谱同规则）。
"""

# 调号表：调名 → ABC 的 K 头 + 调号覆盖的半音类 {semitone_class: '#'或'b'}
_SIG = {
    "C":  ({}, "C"), "Am": ({}, "Am"),
    "G":  ({6: "#"}, "G"), "Em": ({6: "#"}, "Em"),
    "D":  ({6: "#", 1: "#"}, "D"), "Bm": ({6: "#", 1: "#"}, "Bm"),
    "A":  ({6: "#", 1: "#", 8: "#"}, "A"),
    "E":  ({6: "#", 1: "#", 8: "#", 3: "#"}, "E"),
    "F":  ({10: "b"}, "F"), "Dm": ({10: "b"}, "Dm"),
    "Bb": ({10: "b", 3: "b"}, "Bb"), "Gm": ({10: "b", 3: "b"}, "Gm"),
    "Eb": ({10: "b", 3: "b", 8: "b"}, "Eb"), "Cm": ({10: "b", 3: "b", 8: "b"}, "Cm"),
}
# 音级 → ABC 字母。拼写必须与调号字母配对：Bb 写 B（调号降 B），不写 A♭；
# Eb 写 E；F# 写 F。否则调号覆盖时（写纯字母）会读成错音。
_LETTER = {0: "C", 1: "C", 2: "D", 3: "E", 4: "E", 5: "F", 6: "F",
           7: "G", 8: "G", 9: "A", 10: "B", 11: "B"}
# 调号没覆盖到的变化音要显式写升降号
_EXPLICIT = {1: "^", 3: "_", 6: "^", 8: "_", 10: "_"}


def _pitch(midi, sig):
    cls = midi % 12
    octv = midi // 12 - 1          # C4=60 → 4
    letter = _LETTER[cls]
    if octv >= 5:
        body = letter.lower() + "'" * (octv - 5)
    elif octv == 4:
        body = letter
    else:
        body = letter + "," * (4 - octv)
    acc = "" if cls in sig else _EXPLICIT.get(cls, "")
    return acc + body


# 可精确表示的时值（八分音符单位，L:1/8 下）：基音长 2^n 加 0/1/2 个附点
_REPR = [32, 28, 24, 16, 14, 12, 8, 7, 6, 4, 3, 2, 1]


def _split_dur(d):
    """把任意八分数拆成一串可表示时值（贪心取最大），相邻段之间加 tie。"""
    out = []
    while d > 0:
        c = next(x for x in _REPR if x <= d)
        out.append(c)
        d -= c
    return out or [1]


def render_abc(notes, bpm, key="Gm", title="", shift=0):
    """连奏填充：音长=到下一个音的起音（气口不当休止记）；跨小节自动切分加 tie。
    全部时值在八分音符整数格上量化（防浮点溢出小节），不可表示时值拆 tie。
    与人工终稿字母谱的形态约定一致。"""
    sig, k_hdr = _SIG.get(key, _SIG["Gm"])
    beat = 60.0 / bpm
    unit = beat / 2                       # 八分音符（秒）
    BAR = 8                               # 4/4 一小节 = 8 个八分（L:1/8）

    if not notes:
        return "X:1\nT:%s\nM:4/4\nL:1/8\nQ:1/4=%g\nK:%s\nz16 |\n" % (title, bpm, k_hdr)

    ns = sorted((s, e, p + shift) for s, e, p in notes)
    pos = [int(round(s / unit)) for s, e, p in ns]   # 起音的整数格位置
    for i in range(1, len(pos)):                     # 单调化：极快音碰撞时后音右移一格
        if pos[i] <= pos[i - 1]:
            pos[i] = pos[i - 1] + 1

    # 每个音的总时值（八分数）：连奏填充到下一音起音；末音延到所在小节尾
    dur = []
    for i, (s, e, p) in enumerate(ns):
        if i + 1 < len(ns):
            d = max(1, pos[i + 1] - pos[i])
        else:
            bar_end = (pos[i] // BAR + 1) * BAR
            d = max(1, bar_end - pos[i])
        dur.append(d)

    # 展开成 (bar, 小节内偏移, 时值, pitch, tie) 段
    segs = {}
    for i, (s, e, p) in enumerate(ns):
        left, cur = dur[i], pos[i]
        while left > 0:
            bar, off = cur // BAR, cur % BAR
            seg = min(left, BAR - off)
            chunks = _split_dur(seg)
            for j, c in enumerate(chunks):
                tie = (left - seg > 0) or (j < len(chunks) - 1)
                segs.setdefault(bar, []).append((off, c, p, tie))
                off += c
            left -= seg
            cur = (bar + 1) * BAR

    lines = []
    cur_clef = None                       # 随音区自动切换（滞回防抖）
    for bar in sorted(segs):
        toks, cursor = [], 0
        for off, d, p, tie in sorted(segs[bar]):
            if off > cursor:
                gap = off - cursor
                toks.append("z" + (str(gap) if gap > 1 else ""))
            toks.append(_pitch(p, sig) + (str(d) if d > 1 else "") + ("-" if tie else ""))
            cursor = off + d
        if cursor < BAR:
            toks.append("z" + (str(BAR - cursor) if BAR - cursor > 1 else ""))
        line = " ".join(toks) + " |"
        # 谱号切换：小节中位音 ≥C4 换高音谱号、≤G3 换低音谱号
        med = sorted(p for _, _, p, _ in segs[bar])[len(segs[bar]) // 2]
        if cur_clef is None:
            cur_clef = "bass" if med < 60 else "treble"
        elif cur_clef == "bass" and med >= 60:
            cur_clef = "treble"
            line = "[V:1 clef=treble] " + line
        elif cur_clef == "treble" and med <= 55:
            cur_clef = "bass"
            line = "[V:1 clef=bass] " + line
        lines.append(line)

    # 每 4 小节并成一行（一行一小节会让排谱软件报 underfull、谱面过散）
    joined = ["".join(lines[i:i + 4]) for i in range(0, len(lines), 4)]

    # 谱头谱号 = 第一小节的音区判定（与行内切换同一规则）
    b0 = segs[min(segs)]
    clef = "bass" if sorted(p for _, _, p, _ in b0)[len(b0) // 2] < 60 else "treble"

    head = ["X:1", f"T:{title}", "M:4/4", "L:1/8", f"Q:1/4={bpm:g}", f"K:{k_hdr}",
            f"V:1 clef={clef} name=Cello"]
    return "\n".join(head + joined) + "\n"
