# 大提琴转写工作台 (cello_bench)

大提琴曲转写流水线的本地 Web 工作台。方法论权威文档：[docs_methodology.md](docs_methodology.md)。

## 启动

双击 `workbench.bat`（Windows），或在仓库目录手动：

```
python -m uvicorn server:app --host 127.0.0.1 --port 8899
```

`python` 需是装好依赖的那个解释器；不是的话改 `workbench.bat` 顶部的 `PY` 变量或直接写完整路径。

浏览器打开 http://127.0.0.1:8899

## 用法

1. 上传音频（wav/mp3/m4a/flac，自动归一化 22050Hz 单声道）
2. 选模式：**独奏干录**（pyin 路，默认勾选降八度修正）或 **带伴奏**（颤音指纹路）
3. 可选传现成 `.lab` 跳过 SheetSage2 转录
4. 跑完看：字母谱 / 逐音验证表（OK/近似/不一致着色）/ RMS 能量图 / 疑似漏检 / 争议音逐帧轨迹

## 内置铁律（不靠人记）

- pyin 全音域 C2–A5（fmax 封顶 = 整八度伪影）
- 音高比较一律 MIDI 号（防 A♯/Bb 等音异名误报）；实测显示统一用 Eb/Ab/Bb 拼写
- 中位数会被音尾滑音劫持 → 稳定段聚类判定，污染时标「稳定段」，仍不一致给逐帧轨迹人眼判读
- 复调禁 pyin，走颤音指纹（揉弦深度 >15 音分 + 3–10Hz 摆动 = 旋律）
- m4a 等格式先 ffmpeg 转 wav

## 结构

- `server.py` FastAPI（Python 3.12+，端口 8899）
- `pipeline/sheetsage_run.py` GPU 转录，由独立 GPU venv 执行；模型与 venv 路径写在脚本内，换机器需对应修改
- `pipeline/letters.py | verify.py | vibrato.py` 验证链（验证环境解释器，路径在 `config.py` 的 `VERIFY_PY`）
- `tasks/` 每任务一目录：audio.wav / melody_instrumental.lab / result.json / task.json
- 外部资产只读引用，不迁移 SheetSage2 目录

> 注：`tools/`（abcm2ps 8.14.18 / abc2xml v269 / MuseScore 4.7.7 / cloudflared）与 `tasks/`（演奏者录音）不随本仓库分发——每项是什么、去哪下载、放哪个路径，见 **[SETUP_TOOLS.md](SETUP_TOOLS.md)**；隐蔽前缀真值放本地 `secret.txt`（模板见 `secret.txt.example`）。

## 架构

```mermaid
flowchart LR
    UI["浏览器 Web UI"] -->|"HTTP :8899"| SRV["server.py · FastAPI 任务编排"]
    SRV -->|"音频（归一化 22050Hz 单声道）"| GPU["sheetsage_run.py · GPU 转录<br>（独立 venv，Py3.11 + torch）<br>SheetSage2 = MERT-v2-FullSong + LoRA<br>bf16 · cuda:0"]
    GPU -->|".lab 转写标注"| VER["验证链（验证环境，Py3.12）<br>letters.py · verify.py · vibrato.py"]
    VER -->|"result.json：字母谱 / 逐音验证表<br>/ RMS 能量图 / 争议音逐帧轨迹"| SRV
    VER --> ABC["abc.py：lab → ABC"]
    ABC --> SCORE["abcm2ps → SVG<br>abc2xml → MuseScore → PDF"]
    SRV <--> T[("tasks/<br>每任务一目录")]
```

两个 Python 环境严格分离：**GPU venv** 只装 torch/transformers（无 librosa），只跑转录；**验证环境** 装 librosa/NumPy/FastAPI，跑服务与验证链。互不污染，接口只有 `.lab` 文件与命令行。

## 硬件条件

| 组件 | 要求 | 实测参考 |
|---|---|---|
| GPU 转录 | 任意 CUDA GPU，bf16 推理，显存 ≥ 4G | 26s 音频转录 1.8s，峰值显存 2.08G |
| Web 服务 + 验证链 | 纯 CPU，无特殊要求 | — |
| 磁盘 | 模型约 9G：SheetSage2 目录约 6.8G（含自带 GPU venv），MERT-v2-FullSong 约 2.4G | — |

没有独显也能用：上传现成 `.lab` 跳过 GPU 转录，全链只走 CPU。

## 安装

```bash
# 验证链环境（Python 3.12）
pip install -r requirements.txt

# GPU 转录环境（独立 venv，见 pipeline/sheetsage_run.py 的调用路径）
pip install -r requirements-gpu.txt
```

隐蔽前缀：复制 `secret.txt.example` 为 `secret.txt`，填入你自己的随机串。

机器相关路径均可用环境变量覆盖（不设则用脚本内默认值）：

| 环境变量 | 作用 | 默认值 |
|---|---|---|
| `CELLO_PY` | 验证链解释器（装好 requirements.txt 的那个） | `C:\Program Files\Python312\python.exe` |
| `CELLO_SHEETSAGE_HOME` | SheetSage2 模型目录（含自带 GPU venv） | `D:\Models\SheetSage2` |
| `CELLO_MERT_HOME` | MERT-v2-FullSong 父模型目录 | `D:\Models\MERT-v2-FullSong` |
| `CELLO_SECRET_PATH` | 隐蔽前缀（优先于 secret.txt） | 无（secret.txt / dev） |

## 回归真值

26 秒样例（25.88s，lab 27 音 → 终稿 28 音）：八度修正成立，无漏检；终稿比 lab 多一个 G2 = 音 #5 尾部滑音人工拆分（工作台以下钻轨迹给出证据）。真实演奏普遍偏 sharp（+37~70 音分），近似判定属正常现象。对应文件见 `samples/`。

## 样例音频（samples/）

演奏者授权公开的两段即兴独奏干录（已去除个人信息与设备元数据，中性命名）：

- `dry_gm_82bpm_26s.wav` — 25.9s，G 小调 / 82 BPM，音域 D2–D5（回归真值对应的录音）
- `dry_gm_118bpm_9s.wav` — 9.0s，G 小调 / 118 BPM，音域 G2–B♭3
- `dry_gm_82bpm_26s.lab` — 上一段录音的终稿标注（28 音，含音 #5 尾部滑音人工拆分：2.15–2.26 与 2.26–2.5 两条）
- `dry_gm_82bpm_26s.abc` — 对应终稿字母谱（先低音谱号后高音谱号，验证音区自适应切换）

试跑：上传任一段 wav → 选「独奏干录」→ 勾选降八度修正 → 对照逐音验证表；或直接传 `.lab` 跳过 GPU 转录，用验证链核对该标注。

## 五线谱三件套（2026-11-16 接入）

结果页五线谱区提供：**下载 .abc** ｜ **出图 SVG**（abcm2ps）｜ **导出 PDF**（MuseScore）。

- `pipeline/abc.py`：lab → ABC。铁律：时值全部在八分整数格量化；不可表示时值（如 5/8）拆 tie；4/4 小节 = 8 个八分（L:1/8）；谱号随音区自动切换（小节中位 ≥C4 高音谱号、≤G3 低音谱号，滞回防抖）。
- `tools/abcm2ps/`：abcm2ps 8.14.18（Cosmopolitan 多平台二进制，**只接受绝对路径**）。
- `tools/abc2xml/`：abc2xml.py v269（Wim Vree）。**MuseScore 4 已移除 ABC 原生导入**，PDF 链 = abc → abc2xml → MusicXML → MuseScore。
- `tools/MuseScore/`：MuseScore Studio 4.7.7 便携版（PA.c 安装器被 7-Zip 直接拆包安装，未跑安装器）。MuseScore4.exe 退出码 = 转换 Ret 码，静默失败时看 `tools/MuseScore/Data/settings/logs/*.log`。
- 下载工具 7z/7zfull（完整解码器含 NSIS/MSI）在 `tools/_dl/`，日志备注本机代理对 GitHub 大文件 502 需 --retry。
