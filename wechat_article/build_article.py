# -*- coding: utf-8 -*-
"""正文只维护一次，同时生成 Markdown 工作稿与公众号可复制的 HTML 排版稿。"""
from pathlib import Path
import re
import html as _html

HERE = Path(__file__).parent
B = []

def h1(t): B.append(("h1", t))
def h2(t): B.append(("h2", t))
def h3(t): B.append(("h3", t))
def p(t): B.append(("p", t))
def lead(t): B.append(("lead", t))
def img(src, cap): B.append(("img", (src, cap)))
def table(head, rows): B.append(("table", (head, rows)))
def hr(): B.append(("hr", ""))
def note(lines): B.append(("note", lines))
def code(t): B.append(("code", t))
def src(t): B.append(("src", t))

# ───────────────────────── 正文 ─────────────────────────

h1("让 AI 听懂一把大提琴，我花了一个多月")

lead("AI 会写文章，会画图，会把一整本文档翻成另一种语言。可你递给它一段大提琴录音，请它把谱子写下来，它常常听错。")
lead("不是算力不够。是声音本身，不肯给边界。")
lead("钢琴有琴键落下的那一瞬，人声有字与字之间的停顿。大提琴没有。弓毛擦过弦，音是一条连续的线：会揉、会滑、会拖着一身泛音一起响。一个音在哪里收尾、下一个音从哪里起，连人耳都要犹豫半秒。")
lead("一个多月里，我和一位职业大提琴演奏者一起，把这件说不清的事，拆成了一条能一步步追问的流水线。她拉，我写；她逐音听，我逐音改。最后那段二十六秒的录音，二十八个音，她从头听到尾，说了一句：音全对了。")
lead("音全对了。这四个字，比任何跑分都重。")

hr()

h2("一、先看全貌：不是换模型，是搭一条链")

p("遇到听不准，第一反应通常是「换个更大的模型」。我们没有。大模型给的是概率，而爬谱要的是可交代的证据：哪一个音、哪一段时间、凭什么判它对这个音、错了能改哪里。")
p("于是整件事被拆成五层：**输入 → 转录 → 验证 → 排谱 → 输出**。关键不在任何一层有多聪明，而在于每一层都留下可查的痕迹，人的判断能回流到链上，改完重跑，不把已经确认过的部分再猜一遍。")

img("assets/00_flow_svg.png", "图 1｜全链流程：一段录音走到一张谱，五层，一条人工回流（点开放大）")

p("一句话概括分工：**大模型负责听懂，小算法负责较真，人负责最后点头。**")

h2("二、转录层：先让机器写一份草稿")

p("最上游是 SheetSage2。MERT 音乐底座 24 层全部冻结（2.4GB），只训练 LoRA 旁路和解码器（合计 219MB）：梅尔频谱 128 bins、每秒 25 帧，卷积下采样压成帧向量流，解码器像听写一样，自回归地吐出「起音｜音高｜止音」事件，落成一份 lab —— 每行一个音，起止时间加一个 MIDI 音高号。")
p("26 秒的录音，GPU 约 26 秒出稿，纯 CPU 也就一两分钟。但它只是草稿。草稿不负责对，负责把「大概有哪些音」先摆到桌面上。")

img("assets/01_sheetsage2.png", "图 2｜SheetSage2：冻结的底座负责听懂，轻量的适配器负责听写")

h2("三、验证层：四路并行，专门挑草稿的错")

p("这一层花掉的时间最多。四条算法线各管一个问题，互不越界；再加一道整数比较把结论收口。整套工作台用到的算法，先列个清单：")

table(
    ["算法", "回答什么问题", "关键约束"],
    [
        ["SheetSage2 神经转录", "录音里大概有哪些音", "MERT 冻结 + LoRA，25 帧/秒自回归"],
        ["pYIN 概率音高追踪", "每一帧此刻是什么音", "搜索域封死 C2–A5，防整八度伪影"],
        ["RMS 能量包络", "这一刻到底有没有声", "只报漏检，不碰音高判定"],
        ["稳定段聚类", "这个音该算哪个音高", "分簇取「帧多、散布小」，滑音尾巴丢弃"],
        ["颤音指纹", "一屋子声音里谁在拉琴", "揉弦 >15 音分、3–10Hz"],
        ["MIDI 号整数比较", "模型写的音和实测差多少", "先转整数，等音异名零歧义"],
        ["调号配对拼写", "这颗音该叫什么名字", "调号音阶优先，导音就近半音"],
        ["整数格量化 + 拆 tie", "秒怎么变成音符时值", "只认 1/2/4/8 与附点 3/6 格"],
        ["连奏填充 + 跨小节切分", "气口和长音怎么记", "音长 = 下一音起音，长音在线上切开"],
        ["音区自适应谱号切换", "这一小节用哪种谱号", "中位音判门槛，滞回带防抖"],
    ],
)

h3("① pYIN：此刻是什么音")

p("把录音切成小帧，逐帧问一次「现在最可能是哪个音高」。pYIN 给的不是单一答案，而是一组带概率的候选 F0，概率最高的那条当选。全音域搜索必须封在 C2–A5 —— 不封顶，算法会盯上整数倍频率，凭空造出整八度伪影。这条参数是学费换来的。")

img("assets/02_pyin.png", "图 3｜pYIN：逐帧候选按概率投票，选中概率最高的那条 F0")

h3("② RMS：这一刻有没有声")

p("只算每帧的均方根响度，不认音高。它回答一个笨问题：这里明明有声音，谱上怎么没有音符？响度曲线鼓起来、底下却没有音符区间覆盖，就标成疑似漏检，转人工听。它和 pYIN 分工清清楚楚：一个管「有没有」，一个管「是什么」，谁也不越界。")

img("assets/04_rms.png", "图 4｜RMS 能量包络：曲线高、竖条缺，就是漏抄的候选位置")

h3("③ 稳定段聚类：中位数会被滑音骗走")

p("一个音内部，前大半段站得稳稳的，尾巴却常滑向下一个音。若把全体帧一锅端取中位数，结果会卡在两簇之间的空档 —— 判出一个录音里根本不存在的音。")
p("所以先按音高邻近度把帧分组，选「帧数最多、散布最小」的那一簇，簇内中位数才算数；滑音尾巴单独成簇，直接丢弃。被丢弃簇和选中簇纠缠不清的音，往往被自动标成「不一致」—— 这恰恰是人工拆分最该去看的地方。")

img("assets/03_stable_cluster.png", "图 5｜稳定段聚类：先把帧分组，再让站得稳的那一簇说话")

h3("④ 颤音指纹：谁在揉弦，谁就是真人")

p("一旦琴和伴奏一起响，单音高算法会看花眼。换一个问题：哪一边在抖？真人揉弦是音高的周期性小抖动，幅度超过 15 音分、每秒 3 到 10 次；合成伴奏是稳的。在模型认的位置和低八度位置各开一个探针，哪边在揉，旋律就在哪边。两边都揉或两边都稳，机器不硬猜，交回人耳。")

img("assets/05_vibrato.png", "图 6｜颤音指纹：复调录音里，用「抖不抖」认出真旋律")

h3("⑤ MIDI 整数比较：把音变成数字，再谈对错")

p("A♯4 和 B♭4 是同一颗键，字符串比较会被写法骗；466.2 和 465.9 是同一次按弦，浮点比较会被小数骗。一律先换算成 MIDI 整数：MIDI = 69 + 12·log₂(频率/440)，四舍五入。70 就是 70，怎么写都不会错。结论分三档：OK、近似（差半音上下）、不一致。")

img("assets/06_midi.png", "图 7｜同一个音，三个名字，一个整数：70 = 70 = 70")

p("那段二十六秒的样音，终态是 **28 个音：27 个 OK、1 个近似、0 个不一致**。唯一那个「近似」不是机器错，是她按弦略偏高了几十音分 —— 人拉的痕迹，该留着，不该抹平。")

h3("那个被滑音吞掉的 G2")

p("最值得说的一次修正，是开头漏了一个 G2。工作台没有把它当成「模型不行」，而是把「不一致」当线索：逐帧轨迹显示 2.26 秒处音高从 A2 跳到 G2，可 lab 把这一整段写成了同一个音。人耳一听，确实是两个音。于是在 2.26 秒切一刀，补回 G2，写回已核对的清单，重跑 —— 重跑会自动跳过转录，只重算验证和排谱，不会把确认过的部分重新猜一遍。")
p("这条回流是整套设计的要害：机器负责给出可被追问的证据，人负责在证据上落最后一笔。她那句「音全对了」，说的是这一版。")

img("assets/00_flow_anim.gif", "图 8｜让流程动起来：一颗音从录音走到谱面，五层依次点亮（动图）")

h2("四、排谱层：把「对的音」写成「能拉的谱」")

p("音全对了，谱还不一定能看。记谱是一整套语法：时值要咬在格上，一个音符写不下的长度得用连线，跨小节要切开，同一颗音在不同调里有不同名字，而大提琴的音域横跨两个谱号的舒适区。这一步和音乐听觉无关，纯是规矩，但一条都不能少。")

h3("⑥ 调号配对拼写：名字由调号说了算")

p("A♯4 与 B♭4 是同一个频率、两个合法名字。G 小调自带降 B，就写 B♭，谱面干净、无需临时记号；F♯ 虽不在自然音阶里，但它是半音引入主音的导音，只能写 F♯，不能写 G♭。拼错不是难看 —— 早期把 B♭ 误写成 A♭，解析器在 G 小调里找不到这个音，直接还原成 A，一个音当场变成另一个音。")

img("assets/07_spelling.png", "图 9｜同一颗键、两个名字，调号决定用哪一个")

h3("⑦ 整数格量化：5 格写不出，就拆成连线")

p("BPM 82，一格八分音符约 0.366 秒。实测起音时间先四舍五入咬到最近的格，逐音单调推进，后面的音不许比前面的音更早落格。接着撞上记谱的硬规矩：单个音符只能吃下 1、2、4、8 格，或附点的 3、6 格 —— 5 格写不出来。解法是贪心拆成 4+1，中间加一条 tie：谱上两个音符，演奏上仍是同一个音，总时值分毫不差。")

img("assets/08_quantize.png", "图 10｜秒咬到八分格，写不下的长度用 tie 拆开")

h3("⑧ 连奏填充：气口不算休止，长音在线上切开")

p("大提琴连奏里，音与音之间的气口是呼吸，不是休止符。所以音长一律取「下一个音的起音 − 本音的起音」，实测的音尾落在哪里并不管。若这个长度跨过小节线，就在小节线上把它切成两段、左右用连线接住 —— 谱面合规，听起来仍是一口气。")

img("assets/09_legato.png", "图 11｜连奏填充与跨小节切分：谱上断开，手上不断")

h3("⑨ 谱号跟着音区走，但不来回翻面")

p("大提琴 C2–A5 跨 45 个半音。固定用高音谱号记 G2，起手就是三条加线，越往下越多；换成低音谱号，G2 正好坐在五线最底行。于是每小节取中位音：升到 C4 才换高音谱号，落到 G3 才换低音谱号，中间留一段滞回带 —— 旋律在门槛附近徘徊时，谱号不跟着抖。整首样音只切了一次。")

img("assets/10_clef.png", "图 12｜音区自适应谱号切换：跨门槛才换，中间留滞回带")

p("排谱最后只落在一个文件上：score.abc。页面显示的、下载的 SVG、导出的 PDF，一律从它出。此前踩过一次「看到的和下载的不一样」的坑，根因是页面缓存了旧快照；现在磁盘文件是唯一事实源，快照漂移这条路被堵死。")

h2("五、输出层：让专业的人不必先学工具")

p("三件套并行出谱：abcjs 在页面里即时渲染，abcm2ps 批量出 SVG，abc2xml 转 MusicXML 后交给 MuseScore 4 出打印级 PDF。手机上没有悬停，32 处术语就改成轻点气泡，就地展开，不跳走、不查资料。")
p("但我更在意的不是这几个按钮，是结果页给的东西：一张逐音验证表，每个音标着 OK / 近似 / 不一致，争议音能下钻到逐帧轨迹。它说的不是「信我」，是「你可以自己看，也可以推翻我」。")

h2("六、一张图收好")

img("assets/00_flow_full.png", "图 13｜完整流程大图，含五条全程铁律，点开放大可保存")

hr()

h2("附录｜10 个算法的名称与公式")

p("正文为了好读，把几处细节做了简化。这份附录按工作台源码的实现口径，把十个算法的名称、公式和关键参数一次列全；想较真的读者，以这里为准。")
p("先说清边界：pYIN 是 librosa 的实现，SheetSage2 是外部预训练模型，这两处的公式按各自的标准形式列出；工作台自研的是参数选择、判据、排谱规则和那条人工回流的链子。")

h3("算法 1｜SheetSage2 神经转录（MERT-v2 + LoRA + 自回归解码）")
code("""M = log Mel(|STFT(x)|²)
  128 bins · n_fft 2048 · hop 240 → 下采样 25 fps
H = Encoder_frozen(M)         24 层 MERT，2.4GB 冻结
h = W₀x + (α/r)·B·A·x        LoRA r=64，可训练 219MB
P(Y|M) = Π_t P(y_t | y_<t, H)
ŷ_t = argmax P(·)   y = (onset, pitch, offset)""")
src("源码：pipeline/sheetsage_run.py:15–27（模型侧公式，工作台只做调用）")

h3("算法 2｜pYIN 概率音高追踪（YIN 差分 + HMM/Viterbi）")
code("""d_t(τ)  = Σ_{j=1..W} (x_{t+j} − x_{t+j+τ})²
d'_t(τ) = d_t(τ) / [(1/τ) Σ_{j=1..τ} d_t(j)]
F̂ = argmax_F Π_t P(o_t|F_t)·P(F_t|F_{t−1})
fmin=C2 · fmax=A5 · sr=22050
frame=2048 · hop=256 (11.6ms) · switch_prob=0.1""")
src("源码：pipeline/verify.py:88–91；config.py:43–46")

h3("算法 3｜RMS 能量包络与漏检探测")
code("""RMS[k] = √( (1/N) Σ_n x[kH+n]² )
E[k]   = 20·log10(RMS[k] + 1e−9)
θ = median(E) + 6 dB              (0.25s 步进)
hot = E > θ
covered = ∃n: n.start−0.1 ≤ t ≤ n.end+0.1
(hot ∧ ¬covered) 连续 ≥ 0.4s → 疑似漏检""")
src("源码：pipeline/verify.py:42–47, 60–82")

h3("算法 4｜稳定段聚类（防滑音污染）")
code("""m_i = 69 + 12·log2(f_i/440)
b_i = round(m_i)
dom = argmax_b #{i : b_i = b}      众数半音箱
C = { f_i : |m_i − dom| < 0.6 }   ±0.6 半音窗口
f_stable = median(C)
slid = |f_stable − median(f_all)| > 0.6""")
src("源码：pipeline/verify.py:22–37")

h3("算法 5｜颤音指纹（复数解调瞬时频率）")
code("""f_model = 440·2^((m−69)/12)
双带 = {f_model, f_model/2}
z[n] = LPF₄{ x[n]·e^(−2πi·f₀·n/sr) }
       Butterworth 4 阶 / 12Hz / filtfilt
f_inst[n] = f₀ + (sr/2π)·Δunwrap(arg z[n])
c[n] = 1200·log2(f_inst[n] / median(f_inst))
depth = P90(c) − P10(c)
f_vib = argmax_{3..10Hz} |FFT{(f_inst−med)·Hann}|
vibrato ⇔ depth > 15 音分 ∧ f_vib ∈ [3,10] Hz""")
src("源码：pipeline/vibrato.py:14–33, 49–71")

h3("算法 6｜MIDI 号比较与三档判定")
code("""m(f) = 69 + 12·log2(f/440)
Δ = m(f_stable) − (m_lab + δ)   δ = −12（干录）
|Δ| < 0.6        → OK
0.6 ≤ |Δ| < 1.0  → 近似
|Δ| ≥ 1.0        → 不一致
note_name(p) = NAMES[p mod 12] + str(⌊p/12⌋−1)""")
src("源码：pipeline/verify.py:97–110；pipeline/letters.py:7–11")

h3("算法 7｜调号配对拼写（enharmonic spelling，查表规则）")
code("""cls = m mod 12 ; oct = ⌊m/12⌋ − 1
spell(m,K) = acc(cls,K) ∥ LETTER[cls] ∥ octave_mark(oct)
acc = "" 若 cls ∈ sig(K)，否则 EXPLICIT[cls]
sig(Gm) = {10:'b', 3:'b'}  → B♭/E♭ 由调号承担
EXPLICIT = {1:'^',3:'_',6:'^',8:'_',10:'_'} → F♯ 写 ^F
octave_mark: ≥5 小写+撇号 / =4 大写 / <4 大写+逗号""")
src("源码：pipeline/abc.py:6–36")

h3("算法 8｜整数格量化 + 不可表示时值拆 tie")
code("""u = 60/(2·BPM) 秒/格          BPM 82 → 0.3659s
p_i = round(t_i/u)
p_i ← max(p_i, p_{i−1}+1)     单调防碰
R = {32,28,24,16,14,12,8,7,6,4,3,2,1}
split(d): c = max{x∈R : x≤d}，重复至 d=0
段间加 tie；d=5 → [4,1]""")
src("源码：pipeline/abc.py:39–50, 65–69")

h3("算法 9｜连奏填充 + 跨小节切分")
code("""d_i = max(1, p_{i+1} − p_i)
末音 d = (⌊p_i/8⌋+1)·8 − p_i
BAR = 8 (4/4, L:1/8)
bar = ⌊cur/8⌋ ; off = cur mod 8
seg = min(left, 8 − off)
tie = (left − seg > 0) ∨ (j < |chunks|−1)""")
src("源码：pipeline/abc.py:71–94")

h3("算法 10｜音区自适应谱号切换（滞回）")
code("""med = sorted(p)[⌊n/2⌋]       小节内上中位音
clef₀ = bass if med < 60 else treble
bass → treble : med ≥ 60        (C4 = 60)
treble → bass : med ≤ 55        (G3 = 55)
其余保持；滞回带 = MIDI 56–59""")
src("源码：pipeline/abc.py:97–118")

p("十式里，前五式回答「听到了什么」，第六式回答「对不对」，后四式回答「怎么写下来」。整条链子没有一处需要人去相信机器：每一式都留了可查的数，也留了可推翻的口子。")

hr()

h2("写在最后")

p("一个多月下来，最真切的体会不是「AI 还不行」，而是 AI 最吃力的地方，往往正是边界模糊的地方：一个音的尾巴、一次揉弦、一口气。模型给概率，算法给约束，人给判断，三者缺一，谱子就差那么一两个音。")
p("我们没有让机器替谁去听，只是把「到底听清了没有」变成一件可以追问、可以修改、可以重跑的事。")
p("她那句「音全对了」，是给这条链子签的字。")

# ───────────────────────── 发稿提示（不进 HTML 正文） ─────────────────────────
note([
    "【发稿提示 · 以下请勿发布】",
    "",
    "■ 插图顺序（共 13 张，assets/ 目录内，均为 2 倍图，可直接上传公众号）",
    "  图 1  00_flow_svg.png     全链流程图（主图）",
    "  图 2  01_sheetsage2.png   SheetSage2 神经转录",
    "  图 3  02_pyin.png         pYIN 概率音高追踪",
    "  图 4  04_rms.png          RMS 能量包络",
    "  图 5  03_stable_cluster.png  稳定段聚类",
    "  图 6  05_vibrato.png      颤音指纹",
    "  图 7  06_midi.png         MIDI 号整数比较",
    "  图 8  00_flow_anim.gif    动画流程图（1.6MB，22 秒一轮）",
    "  图 9  07_spelling.png     调号配对拼写",
    "  图 10 08_quantize.png     整数格量化 + 拆 tie",
    "  图 11 09_legato.png       连奏填充 + 跨小节切分",
    "  图 12 10_clef.png         音区自适应谱号切换",
    "  图 13 00_flow_full.png    完整流程长图（放文末，点开可放大）",
    "",
    "■ 脱敏：导出图片时已把内部访问前缀、隧道信息、内部录音代号替换为「样音」；"
    "正文不出现演奏者姓名、照片、访问地址、服务器与组织信息。原资产文件未改动。",
    "",
    "■ 发布操作：用浏览器打开同名 HTML → 全选复制正文粘贴到公众号编辑器 →"
    "按上方图序手动上传 13 张图（本地相对路径图片不会被编辑器抓取）。"
    "表格若在手机端偏挤，可截图后以图片替换。",
    "",
    "■ 备选标题：",
    "  1. 让 AI 听懂一把大提琴，我花了一个多月",
    "  2. 她说「音全对了」：一段二十六秒录音，二十八个音",
    "  3. 音乐是 AI 的盲区，我们把大提琴爬谱拆成了十个算法",
    "",
    "■ 事实核对：28 音 / 27 OK + 1 近似 + 0 不一致；2.26 秒拆出 G2；"
    "26 秒录音 GPU 约 26 秒出 lab；BPM 82、一格八分约 0.366 秒；"
    "MERT 24 层冻结 2.4GB + 适配器 219MB。",
    "",
    "■ 附录（10 个算法公式）按源码实现口径，与正文科普简化有 5 处差异，"
    "以下为内部核对用，勿发布：",
    "  ① 稳定段聚类：源码是众数半音箱 + ±0.6 半音窗口，无「散布最小」比较；"
    "污染阈值 0.6 的单位是 Hz。",
    "  ② MIDI 比较：源码用浮点半音差配 0.6/1.0 阈值，非四舍五入取整；"
    "取整只发生在显示音名。",
    "  ③ 可表示时值：源码 R 有 13 个值，正文与图 10 简写成 1/2/4/8 与附点 3/6。",
    "  ④ 谱号中位：源码为 sorted()[n//2] 上中位，非严格中位数。",
    "  ⑤ pYIN 为 librosa 实现、SheetSage2 为外部模型，二者非工作台自研。",
    "  正文这 5 处未改动；附录首段已声明「以附录为准」，避免读者误读。",
    "",
    "■ 附录代码块若在公众号编辑器里被压成一行，建议把 10 个代码块截图为图片插入。",
])

# ───────────────────────── 渲染 ─────────────────────────

STYLE = {
    "h1": "font-size:23px;font-weight:700;color:#1a1a1a;line-height:1.5;margin:8px 0 26px;letter-spacing:.5px;",
    "h2": "font-size:19px;font-weight:700;color:#1a1a1a;line-height:1.5;"
          "margin:40px 0 16px;padding-left:12px;border-left:4px solid #b8860b;",
    "h3": "font-size:16px;font-weight:700;color:#0c447c;line-height:1.6;margin:28px 0 10px;",
    "p": "font-size:16px;line-height:1.85;color:#333;margin:0 0 18px;letter-spacing:.3px;",
    "lead": "font-size:16px;line-height:1.9;color:#333;margin:0 0 16px;letter-spacing:.4px;",
    "cap": "text-align:center;font-size:13px;color:#888;margin:0 0 28px;line-height:1.6;",
}

def inline(t):
    t = re.sub(r"\*\*(.+?)\*\*", r'<strong style="color:#1a1a1a">\1</strong>', t)
    t = re.sub(r"`(.+?)`", r'<code style="background:#f2f4f7;padding:1px 4px;border-radius:3px;font-size:14px">\1</code>', t)
    return t

def render_md():
    out = []
    for kind, val in B:
        if kind in ("h1", "h2", "h3"):
            out.append("#" * {"h1": 1, "h2": 2, "h3": 3}[kind] + " " + val)
        elif kind in ("p", "lead"):
            out.append(val)
        elif kind == "img":
            src, cap = val
            out.append(f"![{cap}]({src})\n\n*{cap}*")
        elif kind == "code":
            out.append("```text\n" + val + "\n```")
        elif kind == "src":
            out.append("*" + val + "*")
        elif kind == "table":
            head, rows = val
            out.append("| " + " | ".join(head) + " |")
            out.append("| " + " | ".join(["---"] * len(head)) + " |")
            for r in rows:
                out.append("| " + " | ".join(r) + " |")
        elif kind == "hr":
            out.append("---")
        elif kind == "note":
            out.append("\n---\n")
            out.extend(val)
        out.append("")
    return "\n".join(out).rstrip() + "\n"

def render_html():
    parts = ['<div style="max-width:677px;margin:0 auto;padding:20px 0 40px;'
             'font-family:-apple-system,\'PingFang SC\',\'Microsoft YaHei\',sans-serif;'
             'color:#333;background:#fff;">']
    for kind, val in B:
        if kind == "note":
            continue
        if kind in ("h1", "h2", "h3"):
            parts.append(f"<{kind} style=\"{STYLE[kind]}\">{inline(val)}</{kind}>")
        elif kind in ("p", "lead"):
            parts.append(f'<p style="{STYLE[kind]}">{inline(val)}</p>')
        elif kind == "img":
            src, cap = val
            parts.append(f'<p style="text-align:center;margin:26px 0 8px;">'
                         f'<img src="{src}" alt="{cap}" style="max-width:100%;height:auto;'
                         f'border-radius:6px;display:block;margin:0 auto;"></p>')
            parts.append(f'<p style="{STYLE["cap"]}">{cap}</p>')
        elif kind == "code":
            parts.append('<pre style="background:#f6f7f9;border:1px solid #e8ebef;'
                         'border-radius:6px;padding:12px 14px;margin:0 0 10px;'
                         'font-size:12.5px;line-height:1.8;color:#334155;'
                         'font-family:Consolas,Monaco,monospace;'
                         'white-space:pre-wrap;word-break:break-word;overflow-x:auto;">'
                         + _html.escape(val, quote=False) + '</pre>')
        elif kind == "src":
            parts.append('<p style="font-size:12px;color:#888;margin:0 0 24px;'
                         'line-height:1.6;">' + inline(val) + '</p>')
        elif kind == "table":
            head, rows = val
            parts.append('<table style="width:100%;border-collapse:collapse;font-size:13px;'
                         'line-height:1.7;margin:8px 0 26px;">')
            parts.append('<thead><tr>' + "".join(
                f'<th style="text-align:left;padding:9px 8px;background:#f6f7f9;'
                f'border-bottom:1px solid #e2e8f0;color:#555;font-weight:600;">{inline(c)}</th>'
                for c in head) + "</tr></thead><tbody>")
            for r in rows:
                parts.append("<tr>" + "".join(
                    f'<td style="padding:9px 8px;border-bottom:1px solid #eef1f4;'
                    f'vertical-align:top;">{inline(c)}</td>' for c in r) + "</tr>")
            parts.append("</tbody></table>")
        elif kind == "hr":
            parts.append('<hr style="border:none;border-top:1px solid #e8e8e8;margin:34px 0;">')
    parts.append("</div>")
    body = "\n".join(parts)
    return ("<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head><meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            "<title>让 AI 听懂一把大提琴</title></head>\n"
            "<body style=\"margin:0;background:#fff;\">\n" + body + "\n</body>\n</html>\n")

(HERE / "大提琴工作台_公众号文章.md").write_text(render_md(), encoding="utf-8")
(HERE / "大提琴工作台_公众号文章.html").write_text(render_html(), encoding="utf-8")
print("md", len(render_md()), "chars; html", len(render_html()), "chars")
