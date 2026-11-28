# EE301FZ — 项目需求与第二轮技术验收清单 (REQUIREMENTS CHECKLIST)

状态标记说明：
- `PASS`：已完成并通过实际运行或自动化测试验证，具有明确证据文件。
- `PARTIAL`：部分完成，已明确列出已完成项与未验证/受限项。
- `FAIL`：尚未满足要求或存在明显缺陷。
- `PENDING CONFIRMATION`：需要人工现场确认或受环境条件限制待确认。

---

## 1. Handbook 核心要求与项目边界

| 编号 | 来源要求 | 当前状态 | 证据 / 说明 |
|---|---|---|---|
| HB-01 | 7 人小组项目，方法透明可解释且便于全员参加个人答辩 | PASS | 全部采用经典 DSP（FIR/IIR、双域卷积、Hann FFT、阈值+不应期+宽度门限），原理与参数见 [docs/ALGORITHM_THEORY_AND_PARAMS.md](docs/ALGORITHM_THEORY_AND_PARAMS.md) |
| HB-02 | Handbook 第 1 页通用条款写明 "audio or control signal"，但第 6 页官方选题 5 为 **ECG Denoising and Heart Rate Detection** | PENDING CONFIRMATION | 文档内部表述差异保持记录，技术实现严格按官方选题 5 执行，建议答辩前向 Dr. Li Sun 确认 |
| HB-03 | 必须包含信号的频域分析（Frequency-domain analysis） | PASS | [src/spectral.py](src/spectral.py) 实现 Hann 窗相干增益归一化单边 FFT，覆盖 `fig02`、`fig04` 与 GUI 实时频谱 |
| HB-04 | 必须包含至少一种同时在时域和频域实现的卷积运算 | PASS | [src/convolution.py](src/convolution.py) 实现显式时域卷积与零填充 FFT 卷积；Exp 3 (`fig05`)、`tests/test_convolution.py` 与 GUI `Convolution Analysis` 标签页验证误差 $< 3\times 10^{-15}\text{ mV}$ |
| HB-05 | 第 6 页选题 5：无医学诊断；分析 BW/PLI/HF；HP/LP/BS 卷积滤波；R 峰检测；平均与瞬时心率；多噪声评价 | PASS | 完整覆盖 `src/`、`experiments/` 与 `gui/`，已明确标注 `Recorded ECG Playback` 与非医学诊断声明 |
| HB-06 | 课程最终报告（IEEE 40%）、演示视频（30%）、互评与答辩（20%） | PENDING CONFIRMATION | 本轮明确不撰写课程报告与论文正文 |

---

## 2. 第二轮技术审计与优化逐项验收表

| 编号 | 技术验收项 | 当前状态 | 证据 / 备注 |
|---|---|---|---|
| R2-01 | MIT-BIH 导联、采样率与心搏白名单核查（移除混淆符号 `?`） | PASS | 已从 `src/config.py` `BEAT_SYMBOLS` 移除 `"?"`（WFDB `Learning`），保留 18 个官方心搏符号；[tests/test_data_loader.py](tests/test_data_loader.py) `4/4 PASSED` |
| R2-02 | FIR taps $M$ 与阶数 $N = M - 1$ 区分及零填充/群延迟补偿核验 | PASS | 已在 `src/config.py`、`src/filters.py`、`exp2`、`exp6` 与 GUI 统一标注；`exp7` 证实零延迟滞后 `0 samples` vs 因果 `920 samples` |
| R2-03 | 双向 IIR 零相位频响与实际正弦响应一致性校验 | PASS | [src/filters.py](src/filters.py) `worN=8192` + 短信号防护；[tests/test_filters.py](tests/test_filters.py) 实测与显示频响偏差 $< 0.5\text{ dB}$ |
| R2-04 | 修复 `exp1` / `exp2` 小数截断导致误标为 `0.0` 的缺陷 | PASS | [experiments/exp1_denoising_basics.py](experiments/exp1_denoising_basics.py) 与 [experiments/exp2_filter_comparison.py](experiments/exp2_filter_comparison.py) 改为科学计数法并新增 `*_suppression_db` |
| R2-05 | R 峰检测局限分析（Rec 113/106）与开发集简单物理改进 | PARTIAL | 开发集确立 `max_peak_width_ms = 100.0 ms`，在 `0–60 s`（Test-7 F1 `0.9390 → 0.9916`）及未触碰离线时间窗 `[600–660 s]`（Test-7 `0.9466 → 0.9964`）有效抑制 T 波 FP；**但受限于本地离线环境无法下载全新 PhysioNet 记录（`112, 117, 123, 209`），跨新患者独立验证为 `PENDING CONFIRMATION`**；且 `105 [1200–1260 s]` 存在宽伪差漏检局限（已如实记录） |
| R2-06 | 高 SNR 负改善现象的零人工噪声对照与 Dev/Test 分开汇总 | PASS | 新增 [experiments/exp7_snr_control_analysis.py](experiments/exp7_snr_control_analysis.py)、`fig12` 及更新 `exp5` 按 `Dev_3` / `Test_7` / `All_10_Records` 分别汇总 |
| R2-07 | GUI 视觉重构、字体/配色/作用域标注与 `Convolution Analysis` / `Experiment Results` 标签页 | PASS | [gui/app.py](gui/app.py) 全部 3 个标签页连接真实 DSP 管线与真实 CSV；[results/logs/gui_workspace_latest.png](results/logs/gui_workspace_latest.png)、[results/logs/gui_convolution_tab.png](results/logs/gui_convolution_tab.png)、[results/logs/gui_experiments_tab.png](results/logs/gui_experiments_tab.png) 目视检验通过 |
| R2-08 | 自动化测试（含边缘/极端工况）与实际桌面手工交互验证 | PARTIAL | 全部 **32 项** `pytest` 自动化测试（含无头 GUI、极端噪声/阈值、窗口缩放）全部通过，日志存 [results/logs/pytest_results.log](results/logs/pytest_results.log)；**真实物理桌面显示器的人工鼠标/键盘连续操作尚未现场执行（标记为 `PENDING CONFIRMATION`）** |
| R2-09 | 最终审计、变更日志与参数/运行文档交付（未破坏原始 PDF 与模板） | PASS | 已生成/更新 [FINAL_TECHNICAL_AUDIT.md](FINAL_TECHNICAL_AUDIT.md)、[REVISION_CHANGELOG.md](REVISION_CHANGELOG.md)、[docs/ALGORITHM_THEORY_AND_PARAMS.md](docs/ALGORITHM_THEORY_AND_PARAMS.md)、[README.md](README.md) 与 [PROJECT_STATUS.md](PROJECT_STATUS.md)；父目录 Handbook PDF 与 `report temple.docx` 完好无损 |
