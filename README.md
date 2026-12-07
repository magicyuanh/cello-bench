# 大提琴转写工作台 / Cello Transcription Workbench (cello_bench)

大提琴曲转写流水线的本地 Web 工作台。方法论权威文档：[docs_methodology.md](docs_methodology.md)（中文）。

A local web workbench for transcribing cello recordings into letter/ABC notation, with per-note instrument verification. Authoritative methodology doc: [docs_methodology.md](docs_methodology.md) (Chinese).

## 启动 | Quick Start

双击 `workbench.bat`（Windows），或在仓库目录手动：

Double-click `workbench.bat` (Windows), or run manually from the repo root:

```
python -m uvicorn server:app --host 127.0.0.1 --port 8899
```

`python` 需是装好依赖的那个解释器；不是的话改 `workbench.bat` 顶部的 `PY` 变量或直接写完整路径。

浏览器打开 / Open in browser: http://127.0.0.1:8899

## 用法 | Usage

1. 上传音频（wav/mp3/m4a/flac，自动归一化 22050Hz 单声道）
2. 选模式：**独奏干录**（pyin 路，默认勾选降八度修正）或 **带伴奏**（颤音指纹路）
3. 可选传现成 `.lab` 跳过 SheetSage2 转录
4. 跑完看：字母谱 / 逐音验证表（OK/近似/不一致着色）/ RMS 能量图 / 疑似漏检 / 争议音逐帧轨迹

1. Upload audio (wav/mp3/m4a/flac; auto-normalized to 22050 Hz mono)
2. Pick a mode: **solo dry recording** (pyin path, octave-correction checked by default) or **with accompaniment** (vibrato-fingerprint path)
3. Optionally supply an existing `.lab` to skip SheetSage2 transcription
4. Review the results: letter notation / per-note verification table (OK / near-miss / mismatch, color-coded) / RMS energy plot / suspected missed notes / frame-by-frame pitch trajectories for disputed notes

## 内置铁律 | Built-in Rules (enforced in code, not memory)

- pyin 全音域 C2–A5（fmax 封顶 = 整八度伪影）— pyin scans the full range C2–A5 (capping fmax produces octave-artifacts)
- 音高比较一律 MIDI 号（防 A♯/Bb 等音异名误报）；实测显示统一用 Eb/Ab/Bb 拼写 — pitch comparison always via MIDI numbers (avoids enharmonic false alarms); display spelling fixed to Eb/Ab/Bb
- 中位数会被音尾滑音劫持 → 稳定段聚类判定，污染时标「稳定段」，仍不一致给逐帧轨迹人眼判读 — interval medians get hijacked by end-of-note glides → cluster on stable segments; flag contaminated ones; expose frame trajectories for eyeball adjudication
- 复调禁 pyin，走颤音指纹（揉弦深度 >15 音分 + 3–10Hz 摆动 = 旋律）— polyphonic audio: pyin is banned, use the vibrato fingerprint (vibrato depth >15 cents + 3–10 Hz oscillation = melody)
- m4a 等格式先 ffmpeg 转 wav — convert m4a etc. to wav via ffmpeg first

## 结构 | Layout

- `server.py` FastAPI（Python 3.12+，端口 8899 / port 8899）
- `pipeline/sheetsage_run.py` GPU 转录，由独立 GPU venv 执行；模型与 venv 路径写在脚本内，换机器需对应修改 — GPU transcription, executed by a separate GPU venv; model and venv paths live in the script (overridable via env vars below)
- `pipeline/letters.py | verify.py | vibrato.py` 验证链（验证环境解释器，路径在 `config.py` 的 `VERIFY_PY`）— verification chain (interpreter set via `VERIFY_PY` in `config.py`)
- `tasks/` 每任务一目录：audio.wav / melody_instrumental.lab / result.json / task.json — one directory per task
- 外部资产只读引用，不迁移 SheetSage2 目录 — external assets are referenced read-only; the SheetSage2 directory is never moved

> 注 / Note: `tools/`（abcm2ps 8.14.18 / abc2xml v269 / MuseScore 4.7.7 / cloudflared）与 `tasks/`（演奏者录音 / performer recordings）不随本仓库分发——每项是什么、去哪下载、放哪个路径，见 / are not distributed with this repo — what each is, where to download, and where to place it: **[SETUP_TOOLS.md](SETUP_TOOLS.md)**；隐蔽前缀真值放本地 `secret.txt`（模板见 / secret prefix goes in a local `secret.txt`, template in `secret.txt.example`）。

## 架构 | Architecture

```mermaid
flowchart LR
    UI["Browser Web UI"] -->|"HTTP :8899"| SRV["server.py · FastAPI orchestration"]
    SRV -->|"audio (normalized 22050 Hz mono)"| GPU["sheetsage_run.py · GPU transcription<br>(separate venv, Py3.11 + torch)<br>SheetSage2 = MERT-v2-FullSong + LoRA<br>bf16 · cuda:0"]
    GPU -->|".lab transcription"| VER["Verification chain (Py3.12)<br>letters.py · verify.py · vibrato.py"]
    VER -->|"result.json: letter notation / per-note table<br>/ RMS plot / disputed-note trajectories"| SRV
    VER --> ABC["abc.py: lab → ABC"]
    ABC --> SCORE["abcm2ps → SVG<br>abc2xml → MuseScore → PDF"]
    SRV <--> T[("tasks/<br>one dir per task")]
```

两个 Python 环境严格分离：**GPU venv** 只装 torch/transformers（无 librosa），只跑转录；**验证环境** 装 librosa/NumPy/FastAPI，跑服务与验证链。互不污染，接口只有 `.lab` 文件与命令行。

Two Python environments are strictly separated: the **GPU venv** carries only torch/transformers (no librosa) and runs transcription only; the **verification environment** carries librosa/NumPy/FastAPI and runs the server plus the verification chain. No cross-contamination — the only interfaces are `.lab` files and the command line.

## 硬件条件 | Hardware Requirements

| 组件 / Component | 要求 / Requirement | 实测 / Measured |
|---|---|---|
| GPU 转录 / GPU transcription | 任意 CUDA GPU，bf16 推理，显存 ≥ 4G / any CUDA GPU, bf16 inference, ≥ 4 GB VRAM | 26s 音频转录 1.8s，峰值显存 2.08G / 26 s audio transcribed in 1.8 s, peak VRAM 2.08 GB |
| Web 服务 + 验证链 / Web server + verification chain | 纯 CPU，无特殊要求 / CPU only, no special requirements | — |
| 磁盘 / Disk | 模型约 9G：SheetSage2 目录约 6.8G（含自带 GPU venv），MERT-v2-FullSong 约 2.4G / ~9 GB models: SheetSage2 dir ~6.8 GB (incl. bundled GPU venv), MERT-v2-FullSong ~2.4 GB | — |

没有独显也能用：上传现成 `.lab` 跳过 GPU 转录，全链只走 CPU。

Works without a discrete GPU: upload a ready-made `.lab` to skip transcription — the whole chain then runs on CPU.

## 安装 | Installation

```bash
# 验证链环境 / Verification-chain environment (Python 3.12)
pip install -r requirements.txt

# GPU 转录环境 / GPU transcription environment
# (独立 venv / separate venv — see pipeline/sheetsage_run.py)
pip install -r requirements-gpu.txt
```

隐蔽前缀：复制 `secret.txt.example` 为 `secret.txt`，填入你自己的随机串。

Secret prefix: copy `secret.txt.example` to `secret.txt` and fill in your own random string.

机器相关路径均可用环境变量覆盖（不设则用脚本内默认值）：

Machine-specific paths are overridable via environment variables (script defaults apply if unset):

| 环境变量 / Variable | 作用 / Purpose | 默认值 / Default |
|---|---|---|
| `CELLO_PY` | 验证链解释器（装好 requirements.txt 的那个）/ verification-chain interpreter (the one with requirements.txt installed) | `C:\Program Files\Python312\python.exe` |
| `CELLO_SHEETSAGE_HOME` | SheetSage2 模型目录（含自带 GPU venv）/ SheetSage2 model directory (incl. bundled GPU venv) | `D:\Models\SheetSage2` |
| `CELLO_MERT_HOME` | MERT-v2-FullSong 父模型目录 / MERT-v2-FullSong parent model directory | `D:\Models\MERT-v2-FullSong` |
| `CELLO_SECRET_PATH` | 隐蔽前缀（优先于 secret.txt）/ secret prefix (takes precedence over secret.txt) | 无 / none (secret.txt / dev) |

## 回归真值 | Regression Ground Truth

26 秒样例（25.88s，lab 27 音 → 终稿 28 音）：八度修正成立，无漏检；终稿比 lab 多一个 G2 = 音 #5 尾部滑音人工拆分（工作台以下钻轨迹给出证据）。真实演奏普遍偏 sharp（+37~70 音分），近似判定属正常现象。对应文件见 `samples/`。

The 26-second sample (25.88 s, 27 notes in lab → 28 notes in final): the octave correction holds, no missed notes; the extra G2 in the final is a manual split of note #5's end glide (the workbench supplies the drill-down trajectory as evidence). Real performances generally run sharp (+37–70 cents), so "near-miss" verdicts are normal. Files: `samples/`.

## 样例音频 | Sample Audio (samples/)

演奏者授权公开的两段即兴独奏干录（已去除个人信息与设备元数据，中性命名）：

Two improvised solo dry recordings, released with the performer's consent (personal info and device metadata stripped, neutral filenames):

- `dry_gm_82bpm_26s.wav` — 25.9s，G 小调 / G minor, 82 BPM，音域 / range D2–D5（回归真值对应的录音 / the ground-truth recording）
- `dry_gm_118bpm_9s.wav` — 9.0s，G 小调 / G minor, 118 BPM，音域 / range G2–B♭3
- `dry_gm_82bpm_26s.lab` — 上一段录音的终稿标注（28 音，含音 #5 尾部滑音人工拆分：2.15–2.26 与 2.26–2.5 两条）/ final annotation of the above (28 notes, incl. the manual split of note #5's end glide: 2.15–2.26 and 2.26–2.5)
- `dry_gm_82bpm_26s.abc` — 对应终稿字母谱（先低音谱号后高音谱号，验证音区自适应切换）/ matching final letter notation (bass clef then treble clef — exercises the range-adaptive clef switching)

试跑：上传任一段 wav → 选「独奏干录」→ 勾选降八度修正 → 对照逐音验证表；或直接传 `.lab` 跳过 GPU 转录，用验证链核对该标注。

Quick run: upload either wav → pick "solo dry recording" → check octave correction → read the verification table; or upload the `.lab` directly to skip GPU transcription and audit the annotation with the verification chain.

## 五线谱三件套 | Staff-Notation Toolchain (added 2026-11-16)

结果页五线谱区提供：**下载 .abc** ｜ **出图 SVG**（abcm2ps）｜ **导出 PDF**（MuseScore）。

The staff-notation section of the results page offers: **Download .abc** | **Render SVG** (abcm2ps) | **Export PDF** (MuseScore).

- `pipeline/abc.py`：lab → ABC。铁律：时值全部在八分整数格量化；不可表示时值（如 5/8）拆 tie；4/4 小节 = 8 个八分（L:1/8）；谱号随音区自动切换（小节中位 ≥C4 高音谱号、≤G3 低音谱号，滞回防抖）。— lab → ABC converter. Rules: all durations quantized to eighth-note integer grid; unrepresentable durations (e.g. 5/8) split with ties; a 4/4 bar = 8 eighths (L:1/8); clef auto-switches with register (bar median ≥C4 → treble, ≤G3 → bass, hysteresis prevents flapping).
- `tools/abcm2ps/`：abcm2ps 8.14.18（Cosmopolitan 多平台二进制，**只接受绝对路径**）。— Cosmopolitan multi-platform binary, **accepts absolute paths only**.
- `tools/abc2xml/`：abc2xml.py v269（Wim Vree）。**MuseScore 4 已移除 ABC 原生导入**，PDF 链 = abc → abc2xml → MusicXML → MuseScore。— MuseScore 4 dropped native ABC import, so the PDF chain is abc → abc2xml → MusicXML → MuseScore.
- `tools/MuseScore/`：MuseScore Studio 4.7.7 便携版（PA.c 安装器被 7-Zip 直接拆包安装，未跑安装器）。MuseScore4.exe 退出码 = 转换 Ret 码，静默失败时看 `tools/MuseScore/Data/settings/logs/*.log`。— portable build (NSIS installer unpacked with 7-Zip, installer never run). MuseScore4.exe's exit code is the conversion Ret code; on silent failure check `tools/MuseScore/Data/settings/logs/*.log`.
- 下载工具 7z/7zfull（完整解码器含 NSIS/MSI）在 `tools/_dl/`，日志备注本机代理对 GitHub 大文件 502 需 --retry。— the 7z/7zfull download utilities (full NSIS/MSI decoders) are in `tools/_dl/`; local proxy needs `--retry` for large GitHub downloads (502s).
