# -*- coding: utf-8 -*-
"""SheetSage2 推理入口。由 SheetSage2 自带 .venv 执行（有 torch/transformers，无 librosa）。
用法: python sheetsage_run.py <audio_path> <output_dir>
"""
import os
import sys
import time

import torch
from transformers import AutoModel

AUDIO, OUT = sys.argv[1], sys.argv[2]

# 模型路径可用环境变量覆盖：CELLO_SHEETSAGE_HOME / CELLO_MERT_HOME
SAGE_HOME = os.environ.get("CELLO_SHEETSAGE_HOME", r"D:\Models\SheetSage2")
MERT_HOME = os.environ.get("CELLO_MERT_HOME", r"D:\Models\MERT-v2-FullSong")

t0 = time.time()
print("[sheetsage] loading model (bf16, cuda:0)...", flush=True)
model = AutoModel.from_pretrained(
    SAGE_HOME,
    trust_remote_code=True,
    base_model_path=MERT_HOME,
    torch_dtype=torch.bfloat16,
    device_map={"": "cuda:0"},
).eval()
print(f"[sheetsage] loaded in {time.time()-t0:.1f}s", flush=True)

t1 = time.time()
result = model.transcribe(AUDIO, output_dir=OUT)
print(f"[sheetsage] transcribed in {time.time()-t1:.1f}s", flush=True)
events = result.get("events") or []
print(f"[sheetsage] events: {len(events)}", flush=True)
