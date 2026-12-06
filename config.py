# -*- coding: utf-8 -*-
"""大提琴转写工作台 - 路径配置。所有外部资产只读引用，不迁移。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS_DIR = ROOT / "tasks"
WEB_DIR = ROOT / "web"
TASKS_DIR.mkdir(exist_ok=True)

# SheetSage2（只读调用）。环境变量 CELLO_SHEETSAGE_HOME 可覆盖。
SHEETSAGE_DIR = Path(os.environ.get("CELLO_SHEETSAGE_HOME", r"D:\Models\SheetSage2"))
SHEETSAGE_PY = SHEETSAGE_DIR / ".venv" / "Scripts" / "python.exe"
SHEETSAGE_RUNNER = ROOT / "pipeline" / "sheetsage_run.py"

# 验证环境 = 系统 Python312（librosa 1.0.0 全套）。环境变量 CELLO_PY 可覆盖。
VERIFY_PY = Path(os.environ.get("CELLO_PY", r"C:\Program Files\Python312\python.exe"))

# 排谱工具（只读调用）
ABCM2PS_EXE = ROOT / "tools" / "abcm2ps" / "abcm2ps-8.14.18" / "abcm2ps.exe"
ABC2XML_PY = ROOT / "tools" / "abc2xml" / "abc2xml.py"      # ABC→MusicXML（MuseScore4 已不支持 ABC 导入）
MUSESCORE_DIR = ROOT / "tools" / "MuseScore"      # 便携版解压目标


def musescore_exe():
    """便携版/安装版都兼容，找不到返回 None。"""
    for cand in [
        MUSESCORE_DIR / "App" / "MuseScore" / "bin" / "MuseScore4.exe",
        MUSESCORE_DIR / "bin" / "MuseScore4.exe",
        Path(r"C:\Program Files\MuseScore 4\bin\MuseScore4.exe"),
    ]:
        if cand.exists():
            return cand
    return None


HOST = "127.0.0.1"
PORT = 8899

# 对外隐蔽路径（生日礼物线）：整站挂在此前缀下，根路径与猜错路径一律 404。
# 防护=隐身非上锁：链接泄露即门开，换串重发即重置入口。
# 真值不进 git：本地放 secret.txt（已 gitignore）或设环境变量 CELLO_SECRET_PATH。
SECRET_PATH = os.environ.get(
    "CELLO_SECRET_PATH",
    (ROOT / "secret.txt").read_text(encoding="utf-8").strip()
    if (ROOT / "secret.txt").exists() else "dev",
)

# pyin 铁律：全音域 C2-A5（fmax 封顶会产生整八度伪影）
PYIN_FMIN = "C2"
PYIN_FMAX = "A5"
SR = 22050
