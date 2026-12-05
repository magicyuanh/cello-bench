# -*- coding: utf-8 -*-
"""把十张算法图解 + 动画流程图合成一份「算法与流程总览」HTML。

用法：python build_atlas.py
输入：atlas_src/*.svg（十张算法图解）、pipeline_flowchart_anim.html（动画流程图）
输出：algo_atlas.html（单文件，零外部依赖）
"""
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SRC = HERE / "atlas_src"
OUT = HERE / "algo_atlas.html"

# ---------------------------------------------------------------- 章节内容
CHAPTERS = [
    dict(no="01", svg="01_sheetsage2.svg", chain="tr", chain_name="转录链",
         title="SheetSage2 神经转录",
         role="听录音 → 输出每个音的起止时间与音高（lab 文件）",
         pts=[
             "输入侧：24 kHz 录音 → 128 个梅尔频带频谱（n_fft 2048 / hop 240）→ 每秒 25 帧；深度可分离卷积（核 31）把时间轴压成帧向量流，单段最长直进 5 分钟",
             "编码器 = 冻结的 MERT-v2-FullSong 底座（24 层 / hidden 1024 / 2.4 GB），负责通用音乐听觉；真正为「听写大提琴」训练的只有 LoRA r=64 旁路 + 解码器，合计 219 MB",
             "解码器 6 层 512 维、词表 31678，自回归逐 token 生成「起音｜音高｜止音」事件，时间分辨率 10 ms，落成 lab（每行 = 起音 止音 MIDI 号）",
             "实测性能：26 s 录音 GPU 约 26 s 出 lab，纯 4 核 CPU 约 1–2 分钟 —— 后者正是敢用便宜云主机的胜负手",
         ],
         src="pipeline/sheetsage_run.py"),
    dict(no="02", svg="02_pyin.svg", chain="vf", chain_name="验证链",
         title="pyin 概率音高追踪",
         role="逐瞬间测「此刻是什么音」，全音域防八度伪影",
         pts=[
             "按约 20 ms 一帧切开，每帧不是只给一个答案，而是给一排候选音高各配一个概率 —— 投票制天然抗干扰",
             "大蓝点是概率最高的 F0；小灰点是八度误判这类低概率候选，被概率机制自动压掉",
             "把每帧 F0 连成音高线：前段平直 = 音站得稳，尾段下滑 = 大提琴运弓的自然滑音",
             "铁律：搜索范围必须封 C2–A5。不封顶 pyin 会盯上基频的整数倍，整八度伪影就是这么来的",
         ],
         src="pipeline/verify.py"),
    dict(no="03", svg="03_stable_cluster.svg", chain="vf", chain_name="验证链",
         title="稳定段聚类",
         role="把一帧帧音高变成可靠的「判定音」，滑音尾巴不计入",
         pts=[
             "簇 1（蓝）：音符内站得稳的帧，挤在同一条音高线上 → 帧数多、散布小，中位数就是判定音",
             "簇 2（橙）：运弓音尾滑向下个音的帧 —— 它是过渡不是音，整簇丢弃",
             "反面教材：偷懒对全体帧取中位数，会卡在两簇之间的空档，判出一个录音里根本不存在的音",
             "实战价值：两簇纠缠的音常被自动判「不一致」，而这个 flag 恰恰是人工拆分候选点 —— rec18 漏掉的 G2 就是顺着这条轨迹在 2.26 s 拆开的",
         ],
         src="pipeline/verify.py"),
    dict(no="04", svg="04_rms.svg", chain="vf", chain_name="验证链",
         title="RMS 能量包络",
         role="查「有没有音被漏掉」—— 只认有没有声，不认音高",
         pts=[
             "RMS = 把录音按帧切开后逐帧算均方根响度；曲线高的地方就是声音大的地方",
             "淡蓝竖条是转录出的每个音符的时间区间，一条条铺在响度轴下面",
             "红虚线框是关键场景：曲线明显凸起（有声音）却没有任何竖条（转录没记这个音）→ 标记疑似漏检，转人工听",
             "分工：RMS 管「漏没漏」，pyin 管「准不准」，两条线互不越界，合起来才是完整验证",
         ],
         src="pipeline/verify.py"),
    dict(no="05", svg="05_vibrato.svg", chain="vf", chain_name="验证链",
         title="颤音指纹",
         role="复调录音（琴 + 伴奏）里定位哪一边才是真人旋律",
         pts=[
             "复调场景下单音算法会看花眼。颤音指纹换个问法：不问「是什么音」，问「哪边在抖」",
             "在 AI 认的音（带 1）和低八度位置（带 2）各开一个带通探针",
             "真人揉弦 = 音高周期性小抖动，幅度超 15 音分、每秒 3–10 次；机器伴奏/合成波形纹丝不动",
             "四种判定：带 1 揉 = 旋律在这；带 2 揉 = 旋律其实比 AI 记的低八度（修过真实案例）；两带都揉或都稳 = 机器认输，转人工",
         ],
         src="pipeline/vibrato.py"),
    dict(no="06", svg="06_midi.svg", chain="vf", chain_name="验证链 · 贯穿全程",
         title="MIDI 号整数比较",
         role="音高统一折算成整数比对，等音异名零歧义",
         pts=[
             "同一个音的三种出现方式 —— pyin 实测 466.2 Hz、模型拼的 A♯4、修正写法 B♭4 —— 折算成 MIDI 号后都是 70，整数一比就齐",
             "rec18 真实案例：实测 A4（69）vs 目标 A♯4（70），整数差 1 → 落进 0.6–1 半音判定带 → 判「近似」而不是「不一致」，既不放过也不冤枉",
             "字符串比较会被写法骗（A♯ ≠ B♭），浮点比较会被 466.2 / 465.9 的误差骗 —— 只有整数比较零歧义",
             "衔接：pyin 给出频率（浮点）→ 立刻折算成 MIDI 整数 → 后面所有比对（稳定段中位数、判定、分级）全在整数域进行",
         ],
         src="全程（verify.py / letters.py / abc.py）"),
    dict(no="07", svg="07_spelling.svg", chain="sc", chain_name="排谱链",
         title="调号配对拼写",
         role="决定这个音在谱面上该叫什么名字",
         pts=[
             "A 和 B 之间的那颗黑键：一个频率（466 Hz）、两个合法名字（A♯4 / B♭4）。音高由键盘决定，名字由调号决定",
             "B♭2：Gm 调号本身就带降 B → 拼成 B♭，音符直接落在调号家族里，不用临时升降记号",
             "F♯2：不在 Gm 自然音阶里，但它是导音 —— 半音引入主音 G（rec18 结尾 F♯2→G2 的正格终止就靠它）→ 必须写 F♯，不能写 G♭",
             "拼错的代价不是难看，是变成另一个音：rec18 早期 B♭ 被误拼，解析器在 Gm 调号里找不到它，还原成了 A，验证直接标红",
         ],
         src="pipeline/abc.py"),
    dict(no="08", svg="08_quantize.svg", chain="sc", chain_name="排谱链",
         title="整数格量化 + 不可表示时值拆 tie",
         role="把「秒」变成「格子」，写不出的时值拆成连线音",
         pts=[
             "咬格：谱面不认秒。按 BPM 算出网格（BPM 82 时一格 = 八分音符 ≈ 0.366 s），每个音的起止四舍五入到最近格线：0.85 s = 2.32 格 → 2 格；0.31 s = 0.85 格 → 1 格",
             "可表示集合：单个音符只能吃下 1、2、4、8 格（整值）或 3、6 格（附点）。5 格写不成一个音符 —— d5 不是合法记谱，rec18 里真出现过，排谱器当场拒绝",
             "拆 tie：把 5 格拆成 4 格 + 1 格，中间用弧线连起来 —— 谱面上是两个写得出的音符，演奏上是同一个音不断开，总时值分毫不差",
             "附带保险：量化逐音单调推进，后一个音永远不早于前一个音落格，防止四舍五入把两个音挤进同一格、时值算出负数溢出",
         ],
         src="pipeline/abc.py"),
    dict(no="09", svg="09_legato.svg", chain="sc", chain_name="排谱链",
         title="连奏填充 + 跨小节长音切分",
         role="回答「音有多长」和「长音怎么过小节线」",
         pts=[
             "连奏填充：转录器测到的音尾和下一个音起音之间有一段换弓气口，排谱时不当休止符记，直接把前音时值延长到下一个音的起音 —— 大提琴是连奏乐器，如实记气口会让谱面碎成一片",
             "末音没有「下一个音」，就延到自己所在小节的末尾收住",
             "跨小节切分：填充完的音可能很长（图中 F♯2 共 5 格撞上小节线）→ 3 格留在本小节顶到线上、2 格进下一小节，tie 跨过小节线。终稿里「F♯2 跨小节延续、之后到延长的 G2」正是这条规则的产物",
             "全序：起音咬格 → 连奏填时值 → 跨小节切段 → 不可表示拆 tie（发生在切段之后）→ 成行出谱",
         ],
         src="pipeline/abc.py"),
    dict(no="10", svg="10_clef.svg", chain="sc", chain_name="排谱链",
         title="音区自适应谱号切换",
         role="让音符写在最省眼的那一行",
         pts=[
             "大提琴音域 C2–A5 跨 45 个半音，天然横跨两个谱号的舒适区。固定高音谱号记 G2，音符沉到五线底下 3 条加线起步；换低音谱号记同一个 G2，正好坐在五线最底行",
             "逐小节判定，不是逐音：每小节取中位音高（整小节排序取中间值），个别溜高溜低的音劫持不了整小节的决定",
             "滞回防抖：升降门槛刻意不对称 —— 升要 ≥ C4（60），降要 ≤ G3（55），中间 56–59 是「保持现状」的缓冲带。旋律在 C4 附近徘徊时谱号不会每小节翻一次面",
             "rec18 的 PDF 正是这个形态：低音谱号起步、行内切一次高音谱号，全谱只切一次",
         ],
         src="pipeline/abc.py"),
]

# ---------------------------------------------------------------- 流程图片段
def flowchart_parts():
    html = (HERE / "pipeline_flowchart_anim.html").read_text(encoding="utf-8")
    svg = re.search(r'(<svg id="flow".*?</svg>)', html, re.S).group(1)
    head = re.search(r'<div class="ctl">.*?</div>\s*<div class="bar">.*?</div>\s*'
                     r'<div class="chips" id="chips">.*?</div>\s*'
                     r'<div class="phase" id="phase">.*?</div>', html, re.S).group(0)
    script = re.search(r'<script>(.*?)</script>', html, re.S).group(1)
    return head, svg, script


def read_svg(name):
    s = (SRC / name).read_text(encoding="utf-8").strip()
    s = re.sub(r'\s+xmlns(:xlink)?="[^"]*"', '', s, count=2)
    return s


def chapter_html(c):
    pts = "\n".join('      <li>%s</li>' % p for p in c["pts"])
    return f"""
  <section class="ch" id="ch{c['no']}" data-chain="{c['chain']}">
    <div class="ch-head">
      <span class="no">{c['no']}</span>
      <div class="ch-title">
        <h2>{c['title']}</h2>
        <p class="role">{c['role']}</p>
      </div>
      <span class="tag tag-{c['chain']}">{c['chain_name']}</span>
    </div>
    <figure class="fig"><div class="paper">{read_svg(c['svg'])}</div></figure>
    <ul class="pts">
{pts}
    </ul>
    <div class="src">代码位置：<code>{c['src']}</code></div>
  </section>"""


def main():
    head, flow_svg, flow_js = flowchart_parts()
    chapters = "\n".join(chapter_html(c) for c in CHAPTERS)

    rows = "\n".join(
        '      <tr><td class="c-no">{no}</td><td><b>{title}</b></td>'
        '<td><code>{src}</code></td><td>{role}</td></tr>'.format(**c)
        for c in CHAPTERS)

    nav = "\n".join(
        '      <a href="#ch{n}" data-i="{i}" title="{t}"><span>{n}</span></a>'.format(
            n=c["no"], i=i + 1, t=c["title"]) for i, c in enumerate(CHAPTERS))

    html = TEMPLATE.replace("@@FLOW_HEAD@@", head) \
                   .replace("@@FLOW_SVG@@", flow_svg) \
                   .replace("@@FLOW_JS@@", flow_js) \
                   .replace("@@CHAPTERS@@", chapters) \
                   .replace("@@TABLE_ROWS@@", rows) \
                   .replace("@@NAV@@", nav)
    OUT.write_text(html, encoding="utf-8")
    print("已生成 %s（%.1f KB，%d 章）" % (OUT.name, len(html) / 1024, len(CHAPTERS)))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>大提琴转写工作台 · 算法与流程总览</title>
<script>document.documentElement.className = "js";</script>
<style>
  :root{
    --bg:#f6f7f9; --paper:#ffffff; --ink:#1e293b; --muted:#64748b;
    --line:#e2e8f0; --chip:#eef2f6;
    --s1:#3b82f6; --s2:#16a34a; --s3:#d97706; --s4:#7c3aed; --s5:#dc2626;
    --viz-font:-apple-system,"PingFang SC","Microsoft YaHei","Segoe UI",sans-serif;
    --viz-series-1:#3b82f6; --viz-series-2:#16a34a;
    --viz-series-3:#f59e0b; --viz-series-5:#ef4444;
  }
  *{ box-sizing:border-box; }
  html{ scroll-behavior:smooth; }
  body{
    margin:0; padding:0 16px 80px; background:var(--bg); color:var(--ink);
    font-family:var(--viz-font); line-height:1.7;
    -webkit-print-color-adjust:exact; print-color-adjust:exact;
  }
  .wrap{ max-width:940px; margin:0 auto; }

  #topbar{ position:fixed; top:0; left:0; height:3px; width:0; background:var(--s1); z-index:50; }
  #autobar{ position:fixed; top:0; left:0; height:3px; width:0; background:var(--s3); z-index:51; }

  header.hero{ padding:52px 0 18px; text-align:center; }
  h1{ font-size:26px; margin:0 0 10px; letter-spacing:.5px; }
  .lead{ font-size:14px; color:var(--muted); margin:0 auto 22px; max-width:680px; }
  .chains{ display:flex; gap:12px; justify-content:center; flex-wrap:wrap; margin-bottom:8px; }
  .chain{
    flex:1; min-width:200px; max-width:280px; text-align:left; background:var(--paper);
    border:1px solid var(--line); border-top:3px solid var(--muted); border-radius:12px;
    padding:12px 16px;
  }
  .chain h3{ font-size:14px; margin:0 0 4px; font-weight:600; }
  .chain p{ font-size:12.5px; color:var(--muted); margin:0; }
  .chain.tr{ border-top-color:var(--s1); }
  .chain.vf{ border-top-color:var(--s3); }
  .chain.sc{ border-top-color:var(--s5); }

  .toolbar{
    position:sticky; top:0; z-index:40; display:flex; gap:8px; align-items:center;
    justify-content:center; flex-wrap:wrap; padding:10px 0; margin:18px 0 6px;
    background:var(--bg);
  }
  button{
    font:inherit; font-size:12.5px; color:var(--ink); background:var(--paper);
    border:1px solid var(--line); border-radius:999px; padding:6px 14px; cursor:pointer;
  }
  button:hover{ background:var(--chip); }
  button.on{ background:var(--s3); color:#fff; border-color:transparent; }
  .hint{ font-size:12px; color:var(--muted); }

  section.ch{
    background:var(--paper); border:1px solid var(--line); border-radius:14px;
    padding:24px 24px 20px; margin:22px 0; scroll-margin-top:70px;
  }
  section.ch.flow-sec{ padding:20px 24px 24px; }
  .ch-head{ display:flex; gap:14px; align-items:flex-start; margin-bottom:14px; }
  .no{
    font-size:13px; font-weight:600; color:#fff; background:var(--muted);
    border-radius:8px; padding:6px 10px; letter-spacing:1px; flex:none; margin-top:2px;
  }
  .ch[data-chain="tr"] .no{ background:var(--s1); }
  .ch[data-chain="vf"] .no{ background:var(--s3); }
  .ch[data-chain="sc"] .no{ background:var(--s5); }
  .ch-title{ flex:1; min-width:0; }
  .ch-title h2{ font-size:18px; margin:0 0 2px; font-weight:600; }
  .role{ font-size:13px; color:var(--muted); margin:0; }
  .tag{
    flex:none; font-size:11.5px; padding:3px 10px; border-radius:999px;
    border:1px solid var(--line); color:var(--muted); background:var(--chip); margin-top:4px;
  }
  .tag-tr{ color:var(--s1); border-color:var(--s1); }
  .tag-vf{ color:var(--s3); border-color:var(--s3); }
  .tag-sc{ color:var(--s5); border-color:var(--s5); }

  .fig{ margin:0 0 16px; }
  .paper{
    background:#fff; border:1px solid var(--line); border-radius:10px; padding:10px;
    overflow:hidden;
  }
  .paper svg{ display:block; width:100%; height:auto; font-family:var(--viz-font); }

  /* 入场动画只做「淡入」叠加：--op 是元素自身的 opacity（由 JS 从 SVG 属性读出），
     动画值 = --op × 入场系数，绝不覆盖原属性 —— 否则 0.045 的淡底色块会变成实心黑。 */
  .js .st{ opacity:calc(var(--op,1) * 0); transform:translateY(6px);
           transition:opacity .45s ease, transform .45s ease;
           transition-delay:calc(var(--i,0) * 45ms + 120ms); }
  .js .fig.in .st{ opacity:calc(var(--op,1) * 1); transform:none; }

  .pts{ margin:0 0 12px; padding-left:20px; font-size:13.5px; }
  .pts li{ margin:6px 0; }
  .src{ font-size:12px; color:var(--muted); }
  code{ font-family:ui-monospace,Consolas,monospace; font-size:12px;
        background:var(--chip); padding:1px 5px; border-radius:4px; }

  .ch h2.sec{ font-size:16px; margin:0 0 12px; font-weight:600; }
  table{ width:100%; border-collapse:collapse; font-size:13px; }
  th,td{ text-align:left; padding:9px 10px; border-bottom:1px solid var(--line); vertical-align:top; }
  th{ font-size:12px; color:var(--muted); font-weight:600; }
  td.c-no{ width:34px; color:var(--muted); font-variant-numeric:tabular-nums; }
  .rules{ margin:0; padding-left:20px; font-size:13.5px; }
  .rules li{ margin:6px 0; }

  #nav{
    position:fixed; right:14px; top:50%; transform:translateY(-50%); z-index:45;
    display:flex; flex-direction:column; gap:7px;
  }
  #nav a{
    width:26px; height:26px; border-radius:50%; border:1px solid var(--line);
    background:var(--paper); color:var(--muted); font-size:10.5px; text-decoration:none;
    display:flex; align-items:center; justify-content:center;
  }
  #nav a.on{ background:var(--s1); color:#fff; border-color:transparent; }
  @media (max-width:1100px){ #nav{ display:none; } }

  .flow-sec .ctl{ display:flex; gap:8px; justify-content:center; align-items:center;
                  flex-wrap:wrap; margin-bottom:10px; }
  .flow-sec .clock{ font-size:12px; color:var(--muted); font-variant-numeric:tabular-nums; min-width:96px; }
  .flow-sec .bar{ height:4px; background:var(--chip); border-radius:4px; overflow:hidden; margin:0 0 10px; }
  .flow-sec .bar i{ display:block; height:100%; width:0; background:var(--s1); }
  .flow-sec .chips{ display:flex; gap:6px; justify-content:center; flex-wrap:wrap; margin-bottom:10px; }
  .flow-sec .chip{ font-size:12px; padding:4px 12px; border-radius:999px; cursor:pointer;
                   border:1px solid var(--line); color:var(--muted); background:var(--paper); }
  .flow-sec .chip.on{ color:#fff; border-color:transparent; }
  .flow-sec .chip[data-k="in"].on{ background:var(--s4); }
  .flow-sec .chip[data-k="tr"].on{ background:var(--s1); }
  .flow-sec .chip[data-k="vf"].on{ background:var(--s3); }
  .flow-sec .chip[data-k="sc"].on{ background:var(--s5); }
  .flow-sec .chip[data-k="out"].on{ background:var(--s2); }
  .flow-sec .chip[data-k="fin"].on{ background:var(--muted); }
  .flow-sec .phase{ border:1px solid var(--line); border-radius:10px; background:var(--bg);
                    padding:10px 16px; font-size:13px; text-align:center; margin-bottom:12px; min-height:42px; }

  #flow .lane{ font-size:12px; fill:var(--muted); }
  #flow .node rect{ fill:var(--paper); stroke:var(--line); stroke-width:1; }
  #flow .node .t1{ font-size:14px; font-weight:500; fill:var(--ink); }
  #flow .node .t2{ font-size:12px; fill:var(--muted); }
  #flow .c-purple rect{ stroke:var(--s4); }
  #flow .c-blue rect{ stroke:var(--s1); }
  #flow .c-amber rect{ stroke:var(--s3); }
  #flow .c-red rect{ stroke:var(--s5); }
  #flow .c-green rect{ stroke:var(--s2); }
  #flow .c-gray rect{ stroke:var(--muted); stroke-dasharray:5 4; }
  #flow .arr{ stroke:var(--line); stroke-width:1.5; fill:none; marker-end:url(#arrowhead); }
  #flow .br{ stroke:var(--line); stroke-width:1; fill:none; stroke-dasharray:4 3; }
  #flow .ah{ stroke:var(--line); }
  #flow .dot{ fill:var(--s1); stroke:var(--paper); stroke-width:1.5; }

  footer{ text-align:center; font-size:12px; color:var(--muted); padding:18px 0 0; }
  @media print{
    body{ background:#fff; padding:0; }
    #topbar,#autobar,#nav,.toolbar,.flow-sec .ctl,.flow-sec .bar,
    .flow-sec .chips,.flow-sec .phase,footer{ display:none; }
    section.ch{ break-inside:avoid; border-color:#ccc; }
  }
</style>
</head>
<body>
<div id="topbar"></div>
<div id="autobar"></div>

<nav id="nav">
  <a href="#ch00" data-i="0" title="全链流程（动画）"><span>00</span></a>
@@NAV@@
</nav>

<div class="wrap">
  <header class="hero">
    <h1>大提琴转写工作台 · 算法与流程总览</h1>
    <p class="lead">录音进 → 字母谱 / 五线谱（SVG·PDF）出。全链十个算法，分属三条链：一条负责「听写」，一条负责「核对」，一条负责「排谱」。</p>
    <div class="chains">
      <div class="chain tr"><h3>转录链 · 1 个算法</h3><p>SheetSage2（MERT 底座 + 适配器）把录音听写成音符清单 lab</p></div>
      <div class="chain vf"><h3>验证链 · 5 个算法</h3><p>pyin / 稳定段聚类 / RMS / 颤音指纹 / MIDI 整数比较，逐音核对 lab 准不准、漏没漏</p></div>
      <div class="chain sc"><h3>排谱链 · 4 个算法</h3><p>调号拼写 / 量化拆 tie / 连奏填充与跨小节切分 / 谱号自适应，落成合法可读的谱面</p></div>
    </div>
  </header>

  <div class="toolbar">
    <button id="autoBtn">自动导览</button>
    <button id="prevBtn">上一章</button>
    <button id="nextBtn">下一章</button>
    <span class="hint">键盘 ← → 翻章 · 空格开关导览</span>
  </div>

  <section class="ch flow-sec" id="ch00" data-chain="flow">
    <h2 class="sec">00 · 全链流程（动画）</h2>
@@FLOW_HEAD@@
    <div class="paper">@@FLOW_SVG@@</div>
  </section>
@@CHAPTERS@@

  <section class="ch" id="chmap" data-chain="map">
    <h2 class="sec">算法地图</h2>
    <table>
      <thead><tr><th>#</th><th>算法</th><th>位置</th><th>干什么</th></tr></thead>
      <tbody>
@@TABLE_ROWS@@
      </tbody>
    </table>
  </section>

  <section class="ch" id="chrules" data-chain="map">
    <h2 class="sec">全程铁律</h2>
    <ul class="rules">
      <li>pyin 搜索域封 C2–A5 —— 不封顶必出整八度伪影（用真金白银换回来的参数）</li>
      <li>音高比对一律 MIDI 整数 —— 字符串会被写法骗，浮点会被 466.2 / 465.9 的误差骗</li>
      <li>稳定段聚类取中位数 —— 滑音是过渡不是音；「不一致」flag 是人工拆分候选点，不是报错</li>
      <li>量化逐音单调推进 —— 后音不早于前音落格，防时值溢出</li>
      <li>谱号升降门槛不对称（≥ C4 才升 / ≤ G3 才降）—— 旋律徘徊时谱号不翻面</li>
      <li>页面显示与下载件一律以磁盘 score.abc 为准 —— 杜绝快照漂移</li>
      <li>模型权重 CC BY-NC 4.0 —— 个人使用合规，须标注出处</li>
    </ul>
  </section>

  <footer>cello_bench · 单文件零依赖 · 图解采用固定浅色纸张底以保证十张图配色一致 · 打印时自动转静态</footer>
</div>

<script>
@@FLOW_JS@@
</script>

<script>
(function(){
  var secs = Array.prototype.slice.call(document.querySelectorAll("section.ch"));
  var figs = Array.prototype.slice.call(document.querySelectorAll(".fig"));
  var navLinks = Array.prototype.slice.call(document.querySelectorAll("#nav a"));
  var topbar = document.getElementById("topbar");
  var autobar = document.getElementById("autobar");
  var autoBtn = document.getElementById("autoBtn");
  var STEP = 11000;

  figs.forEach(function(fig){
    var svg = fig.querySelector("svg");
    if (!svg || fig.classList.contains("no-stagger")) return;
    var els = Array.prototype.filter.call(svg.children, function(e){
      var t = e.tagName.toLowerCase();
      return t !== "defs" && t !== "title" && t !== "desc";
    });
    if (els.length < 4) {
      var inner = [];
      els.forEach(function(e){
        if (e.children && e.children.length) inner = inner.concat(Array.prototype.slice.call(e.children));
      });
      if (inner.length >= 4) els = inner;
    }
    els.forEach(function(e, i){
      e.classList.add("st");
      e.style.setProperty("--i", Math.min(i, 20));
      // 元素自身的 opacity 属性要保留（淡底色块靠它才是淡的），
      // 交给 CSS 变量做乘法，避免 .st 的 opacity 把原值覆盖成 1。
      var a = e.getAttribute("opacity");
      if (a !== null && a !== "") {
        var v = parseFloat(a);
        if (!isNaN(v)) e.style.setProperty("--op", String(v));
      }
    });
  });

  var io = new IntersectionObserver(function(es){
    es.forEach(function(e){
      if (e.isIntersecting) e.target.classList.add("in");
    });
  }, { threshold: 0.12 });
  figs.forEach(function(f){ io.observe(f); });

  function currentIdx(){
    var best = 0, bestTop = Infinity;
    secs.forEach(function(s, i){
      var r = s.getBoundingClientRect();
      var d = Math.abs(r.top - 90);
      if (d < bestTop) { bestTop = d; best = i; }
    });
    return best;
  }
  function markNav(i){
    navLinks.forEach(function(a){ a.classList.toggle("on", parseInt(a.getAttribute("data-i"), 10) === i); });
  }

  window.addEventListener("scroll", function(){
    var h = document.documentElement;
    var max = h.scrollHeight - h.clientHeight;
    topbar.style.width = (max > 0 ? (h.scrollTop / max * 100) : 0).toFixed(2) + "%";
    markNav(currentIdx());
  }, { passive: true });

  function goTo(i){
    i = Math.max(0, Math.min(secs.length - 1, i));
    secs[i].scrollIntoView({ behavior: "smooth", block: "start" });
  }

  var auto = false, timer = null, t0 = 0, raf = null;
  function runBar(){
    if (!auto) { autobar.style.width = "0"; return; }
    var p = Math.min(1, (Date.now() - t0) / STEP);
    autobar.style.width = (p * 100).toFixed(2) + "%";
    raf = requestAnimationFrame(runBar);
  }
  function step(){
    var i = currentIdx();
    goTo(i + 1 < secs.length ? i + 1 : 0);
    t0 = Date.now() + 900;
  }
  function setAuto(on){
    auto = on;
    autoBtn.classList.toggle("on", on);
    autoBtn.textContent = on ? "停止导览" : "自动导览";
    if (timer) { clearInterval(timer); timer = null; }
    if (raf) { cancelAnimationFrame(raf); raf = null; }
    if (on) { t0 = Date.now() + 900; timer = setInterval(step, STEP); runBar(); }
    else { autobar.style.width = "0"; }
  }
  autoBtn.addEventListener("click", function(){ setAuto(!auto); });
  document.getElementById("prevBtn").addEventListener("click", function(){
    if (auto) setAuto(false);
    goTo(currentIdx() - 1);
  });
  document.getElementById("nextBtn").addEventListener("click", function(){
    if (auto) setAuto(false);
    goTo(currentIdx() + 1);
  });
  document.addEventListener("keydown", function(e){
    if (e.target && /INPUT|TEXTAREA/.test(e.target.tagName)) return;
    if (e.key === "ArrowDown" || e.key === "ArrowRight") { if (auto) setAuto(false); goTo(currentIdx() + 1); }
    else if (e.key === "ArrowUp" || e.key === "ArrowLeft") { if (auto) setAuto(false); goTo(currentIdx() - 1); }
    else if (e.key === " ") { e.preventDefault(); setAuto(!auto); }
  });
  navLinks.forEach(function(a){
    a.addEventListener("click", function(ev){
      ev.preventDefault();
      if (auto) setAuto(false);
      var i = parseInt(a.getAttribute("data-i"), 10);
      if (secs[i]) goTo(i);
    });
  });

  window.addEventListener("beforeprint", function(){
    document.querySelectorAll(".st").forEach(function(e){
      e.classList.remove("st");
      e.style.removeProperty("--i");
    });
  });
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
