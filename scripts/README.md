# scripts/ — 方法论归档脚本

`docs_methodology.md` 第四节各实战案例所用的验证/转换脚本原样归档。
**这些是一次性研究脚本**：部分常量按当次录音（BPM、音区）手工设定，
不构成可复用库——复现方法论时请把它们当「当时的解题过程」读，而不是当工具跑。
输入路径优先由命令行参数给出；`rec18/verify_all_notes.py` 与 `rec18/final_verdict_pyin.py`
未传参时默认跑仓库内 `samples/` 的 26s 样例（可端到端复现 28 音验证）。

- `rec18/` — 26s 独奏干录（G 小调 82BPM）：逐音 pyin 验证、F0 检查、letters 排谱雏形
- `rec15/` — 9s 独奏干录（118BPM）：漏检长音（G2）的验证
- `video1/` — 37s 带伴奏复调：颤音指纹族（vibrato_fingerprint 为复调主判据，
  其余三种单 F0 方法留档作「被伴奏劫持」的反例）

对应的公开样例音频与真值见 `samples/`。
