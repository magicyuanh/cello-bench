# -*- coding: utf-8 -*-
"""大提琴转写工作台 - FastAPI 服务。运行: uvicorn server:app --port 8765"""
import json
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

import librosa
import soundfile as sf
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import config as C
from pipeline.abc import render_abc
from pipeline.letters import render as render_letters, load_lab
from pipeline.verify import verify_solo
from pipeline.vibrato import verify_accompanied

site = FastAPI(title="cello-bench", docs_url=None, redoc_url=None, openapi_url=None)
TASKS = {}  # id -> dict
LOCK = threading.Lock()


def load_existing():
    for d in sorted(C.TASKS_DIR.iterdir()):
        j = d / "task.json"
        if j.is_file():
            t = json.loads(j.read_text(encoding="utf-8"))
            t.pop("log", None)
            TASKS[t["id"]] = t


load_existing()


def save_task(t):
    j = {k: v for k, v in t.items() if k not in ("thread",)}
    (C.TASKS_DIR / t["id"] / "task.json").write_text(
        json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")


def log(t, msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    t.setdefault("log", []).append(line)
    print(line, flush=True)


@site.post("/api/tasks")
def create_task(audio: UploadFile = File(...),
                lab: UploadFile = File(None),
                mode: str = Form("solo"),
                bpm: float = Form(82.0),
                octave_down: bool = Form(True),
                key: str = Form("Gm"),
                title: str = Form("")):
    tid = time.strftime("%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
    d = C.TASKS_DIR / tid
    d.mkdir()
    raw = d / f"upload_{Path(audio.filename).name}"
    raw.write_bytes(audio.file.read())
    t = {"id": tid, "title": title or Path(audio.filename).stem,
         "mode": mode, "bpm": bpm, "octave_down": octave_down, "key": key,
         "raw_audio": raw.name,
         "status": "created", "log": [], "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    TASKS[tid] = t

    # 有现成 lab 则存起来，跳过转录（小文件，同步存）
    if lab is not None and lab.filename:
        (d / "provided.lab").write_bytes(lab.file.read())
        t["has_provided_lab"] = True
    save_task(t)
    # 异步化：上传接口立即返回，标准化+转录全在后台线程跑（应对 CF 100s 代理超时）
    threading.Thread(target=run_pipeline, args=(tid,), daemon=True).start()
    return {"id": tid}


def _normalize(src: Path, dst: Path):
    """统一转 22050 Hz 单声道 wav。librosa 不支持的格式（m4a 等）走 ffmpeg。"""
    try:
        y, _ = librosa.load(str(src), sr=C.SR, mono=True)
    except Exception:
        tmp = src.with_suffix(".conv.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src),
                        "-ar", str(C.SR), "-ac", "1", str(tmp)], check=True)
        y, _ = librosa.load(str(tmp), sr=C.SR, mono=True)
        tmp.unlink()
    sf.write(str(dst), y, C.SR)


def run_pipeline(tid):
    t = TASKS[tid]
    d = C.TASKS_DIR / tid
    try:
        t["status"] = "running"
        wav = d / "audio.wav"
        if not wav.is_file():
            log(t, "音频标准化（22050 Hz 单声道）...")
            _normalize(d / t["raw_audio"], wav)

        # 1) 转录（有 provided.lab 则跳过）
        if (d / "provided.lab").is_file():
            lab = d / "melody_instrumental.lab"
            shutil.copy(d / "provided.lab", lab)
            log(t, "使用上传的现成 lab，跳过 SheetSage2 转录")
        else:
            out = d / "transcribe_out"
            out.mkdir(exist_ok=True)
            log(t, "SheetSage2 转录开始（GPU，模型加载约 1 分钟）...")
            r = subprocess.run([str(C.SHEETSAGE_PY), str(C.SHEETSAGE_RUNNER),
                                str(wav), str(out)],
                               cwd=str(C.ROOT), capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            for line in (r.stdout or "").strip().splitlines()[-6:]:
                log(t, line)
            if r.returncode != 0:
                for line in (r.stderr or "").strip().splitlines()[-8:]:
                    log(t, "ERR " + line)
                raise RuntimeError("SheetSage2 转录失败")
            lab = out / "melody_instrumental.lab"
            shutil.copy(lab, d / "melody_instrumental.lab")
            log(t, "转录完成")

        # 2) 字母谱（干录降八度时显示也降八度，只影响显示）
        notes = load_lab(d / "melody_instrumental.lab")
        shift = -12 if (t["mode"] == "solo" and t["octave_down"]) else 0
        t["letters"] = render_letters(d / "melody_instrumental.lab", t["bpm"], shift)
        t["abc"] = render_abc(notes, t["bpm"], t.get("key", "Gm"), t["title"], shift)
        (d / "score.abc").write_text(t["abc"], encoding="utf-8")
        log(t, f"字母谱完成：{len(notes)} 音")

        # 3) 验证（两路分岔）
        if t["mode"] == "accompanied":
            t["verify"] = verify_accompanied(str(wav), t["letters"]["detail"], t["bpm"])
            log(t, f"颤音指纹验证完成：{t['verify']['summary']}")
        else:
            t["verify"] = verify_solo(str(wav), t["letters"]["detail"], t["bpm"], t["octave_down"])
            log(t, f"pyin 逐音验证完成：{t['verify']['summary']}"
                   + (f"；疑似漏检 {len(t['verify']['missing'])} 段" if t["verify"]["missing"] else ""))

        (d / "result.json").write_text(
            json.dumps({"letters": t["letters"], "verify": t["verify"]},
                       ensure_ascii=False), encoding="utf-8")
        t["status"] = "done"
        log(t, "任务完成")
    except Exception as e:
        t["status"] = "error"
        log(t, f"失败: {e}")
    finally:
        save_task(t)


@site.post("/api/tasks/{tid}/run")
def run_task(tid: str):
    t = TASKS.get(tid)
    if not t:
        raise HTTPException(404)
    if t["status"] in ("running",):
        raise HTTPException(409, "已在运行")
    th = threading.Thread(target=run_pipeline, args=(tid,), daemon=True)
    th.start()
    return {"ok": True}


@site.get("/api/tasks")
def list_tasks():
    return [{k: v for k, v in t.items() if k not in ("thread", "log", "letters", "verify")}
            for t in sorted(TASKS.values(), key=lambda x: x["id"], reverse=True)]


@site.get("/api/tasks/{tid}")
def get_task(tid: str):
    t = TASKS.get(tid)
    if not t:
        raise HTTPException(404)
    # score.abc 磁盘文件优先：重跑转换/手工修正后，task.json 里的 abc 快照会过期，
    # 以文件为准才能保证「页面显示 = 下载的 SVG/PDF」同源。
    abc_f = C.TASKS_DIR / tid / "score.abc"
    if abc_f.is_file():
        t["abc"] = abc_f.read_text(encoding="utf-8")
    return {k: v for k, v in t.items() if k != "thread"}


@site.get("/api/tasks/{tid}/audio")
def task_audio(tid: str):
    return FileResponse(C.TASKS_DIR / tid / "audio.wav", media_type="audio/wav")


@site.get("/api/tasks/{tid}/abc")
def task_abc(tid: str):
    f = C.TASKS_DIR / tid / "score.abc"
    if not f.is_file():
        raise HTTPException(404)
    return FileResponse(f, media_type="text/plain", filename=f"{tid}.abc")


@site.get("/api/tasks/{tid}/svg")
def task_svg(tid: str, inline: bool = False):
    """abcm2ps 批量出图：score.abc → score.svg（静物镜快照级谱面）。
    inline=1 时不带附件头，浏览器直接预览（手机端下载常被拦，预览+系统保存更可靠）。"""
    import subprocess
    d = C.TASKS_DIR / tid
    abc_f = d / "score.abc"
    if not abc_f.is_file():
        raise HTTPException(404, "该任务没有 score.abc")
    out = C.ABCM2PS_EXE.parent / "out.svg"
    for old in C.ABCM2PS_EXE.parent.glob("out*.svg"):
        old.unlink()
    r = subprocess.run([str(C.ABCM2PS_EXE), "-g", "-O", out.as_posix(),
                        abc_f.as_posix()], capture_output=True, text=True, timeout=60)
    produced = sorted(C.ABCM2PS_EXE.parent.glob("out*.svg"))
    if not produced:
        raise HTTPException(500, "abcm2ps 未产出文件: " + (r.stdout + r.stderr)[-300:])
    dst = d / "score.svg"
    produced[0].replace(dst)
    if inline:
        return FileResponse(dst, media_type="image/svg+xml")
    return FileResponse(dst, media_type="image/svg+xml", filename=f"{tid}.svg")


@site.get("/api/tasks/{tid}/pdf")
def task_pdf(tid: str, inline: bool = False):
    """MuseScore 打印交付：score.abc →(abc2xml)→ MusicXML →(MuseScore)→ score.pdf。
    inline=1 时不带附件头，手机浏览器原生预览 PDF 并提供保存/分享。"""
    import subprocess
    d = C.TASKS_DIR / tid
    abc_f = d / "score.abc"
    if not abc_f.is_file():
        raise HTTPException(404, "该任务没有 score.abc")
    exe = C.musescore_exe()
    if not exe:
        raise HTTPException(501, "MuseScore 未安装")
    # 1) ABC → MusicXML（MuseScore4 已移除 ABC 导入，先转 MusicXML）
    r = subprocess.run([str(C.VERIFY_PY), str(C.ABC2XML_PY), abc_f.name, "-o", "."],
                       capture_output=True, text=True, timeout=60, cwd=str(d))
    xml_f = d / "score.xml"
    if not xml_f.is_file():
        raise HTTPException(500, "abc2xml 转换失败: " + (r.stdout + r.stderr)[-300:])
    # 2) MusicXML → PDF
    pdf_f = d / "score.pdf"
    r = subprocess.run([str(exe), "-f", "-o", str(pdf_f), str(xml_f)],
                       capture_output=True, text=True, timeout=180)
    if not pdf_f.is_file():
        raise HTTPException(500, "MuseScore 转换失败: " + (r.stdout + r.stderr)[-300:])
    if inline:
        return FileResponse(pdf_f, media_type="application/pdf")
    return FileResponse(pdf_f, media_type="application/pdf", filename=f"{tid}.pdf")


site.mount("/", StaticFiles(directory=str(C.WEB_DIR), html=True), name="web")

# 对外壳：整站只暴露在隐蔽路径前缀下，根路径与猜错路径一律 404（见 config.SECRET_PATH）
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/" + C.SECRET_PATH, site)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=C.HOST, port=C.PORT)
