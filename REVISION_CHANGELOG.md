# EE301FZ_ECG — 第二轮技术修正与优化变更日志 (`REVISION_CHANGELOG.md`)

**日期**：2026-11-28  
**目标**：核心 DSP 审计修复、R 峰 T 波误检改善评估、无人工噪声 SNR 对照实验（Exp 7）、GUI 视觉升级与全量复验。

---

## 一、核心 DSP 与数据配置修复 (`src/`)

1. **`src/config.py`**：
   - 将 `BEAT_SYMBOLS` 从 19 个符号修正为官方 **18 个**真实心搏符号，移除了误纳入的 `"?"`（WFDB code 30 `Learning`）。
   - 修正 `RECORD_NOTES["106"]` 的事实错误描述：明确 `106` 在 `0–60 s` 全部为 `N` 心搏伴显著 T 波，频繁 PVC 出现在 `60 s` 之后。
   - 新增 `DEFAULT_MAX_PEAK_WIDTH_MS = 100.0`（依据 Dev 集 FWHM `19.4–46.0 ms` 设定，保留 $>2\times$ 安全裕量）、`CONFIRM_WINDOWS_SEC = [600.0, 1200.0]` 与 `CONFIRM_RECORDS = ["112", "117", "123", "209"]`。
   - 为 `DEFAULT_FIR_*_TAPS` 补充显式注释，严格区分 `taps (M)` 与滤波器阶数 `order (N = M - 1)`。
2. **`src/data_loader.py`**：
   - 完善 `split` 字段划分逻辑，支持 `"dev"`、`"test"`、`"confirm"` 与 `"other"`。
3. **`src/rpeak_detector.py`**：
   - 在 `DetectorConfig` 新增可选 `max_peak_width_ms: float | None = DEFAULT_MAX_PEAK_WIDTH_MS`，在 `RPeakResult` 记录 `max_width_samples`。
   - 当 `max_peak_width_ms` 启用时，向 `scipy.signal.find_peaks` 传入 `width=(None, max_width_samp)` 与 `rel_height=0.5`，无需引入复杂算法即可过滤宽大 T 波（如 `Rec 113`、`Rec 106`）。
4. **`src/filters.py`**：
   - 将 `compute_cascade_frequency_response` 默认点数 `worN` 由 `4096` 提升至 `8192`，提高 `0–5 Hz` 频响分辨率。
   - 在 `apply_iir_filter(..., zero_phase=True)` 增加 `sosfiltfilt` 最小输入长度校验与明确报错。
   - 更新文档字符串，明确 Type-I FIR `taps` vs `order` 以及双向零相位 IIR 等效幅度平方响应 `|H(f)|^2`。
5. **`src/spectral.py`**：
   - 澄清 `compute_band_energy` 返回值为归一化单边幅值平方和（$\text{mV}^2$）。

---

## 二、实验脚本更新与新增对照实验 (`experiments/`)

1. **`experiments/exp1_denoising_basics.py`** & **`experiments/exp2_filter_comparison.py`**：
   - 消除 `round(..., 6)` / `round(..., 8)` 造成的极小残余能量截断为 `0.0` 的问题，统一采用科学计数法输出，并新增 `*_suppression_db` 列。
   - 更新 `fig03` 图例，同时标明 FIR 的 `taps` 与 `order = M - 1` 以及 IIR 的 `sosfiltfilt (|H|^2)` 性质。
2. **`experiments/exp4_rpeak_and_hr.py`**：
   - 同台对比 Round 1 基线（`max_peak_width_ms=None`）与新默认规则（`100.0 ms`）。
   - 新增离线时间留出确认（`600–660 s` 与 `1200–1260 s`）输出至 `exp4_temporal_confirmation.csv`，新增 `106 [60–180 s]` PVC 窗口诊断，并在 `exp4_rpeak_and_hr.json` 如实记录在线新记录（`112, 117, 123, 209`）因 TLS/网络不可达未下载的状态。
   - 新增对比图 `fig13_rpeak_challenging_records.{png,svg}`。
3. **`experiments/exp5_snr_robustness.py`**：
   - 将汇总表拆分为 `Dev_3`、`Test_7` 与 `All_10_Records` 三组独立统计，更新 `fig08` 与 `fig09`。
   - 关键变化（All-10 均值）：`5 dB` F1 由 `0.9573 → 0.9941`（Test-7 `0.9390 → 0.9916`），HR MAE 由 `6.873 → 0.511 BPM`（Test-7 `9.818 → 0.730 BPM`）。
4. **`experiments/exp6_parameter_sensitivity.py`**：
   - 增加第 4 组仅在 Dev 集执行的灵敏度扫描 `Max_Peak_Width_ms`（`50–150 ms`，Dev 平均 F1 恒为 `1.0000`），将 `fig11` 扩展为 2×2 四子图并修正 FIR taps/order 标签。
5. **`experiments/exp7_snr_control_analysis.py`**（新增）& **`experiments/run_all_experiments.py`**：
   - 新增无人工噪声直接滤波对照实验与线性误差功率分解，输出 `exp7_snr_control_per_record.csv`、`exp7_snr_control_summary.csv`、`exp7_snr_control_analysis.json` 与 `fig12_snr_anomaly_decomposition.{png,svg}`。

---

## 三、GUI 视觉重构与功能扩展 (`gui/app.py`, `run_demo.py`)

1. **字体与样式**：注册标准比例无衬线字体（`Segoe UI` / 回退 `DejaVu Sans`），重构简洁工程风 QSS，修复左侧控制区子控件样式覆盖 `Start` 按钮的问题，转义所有 `&` 为 `&&` 去除助记符下划线。
2. **波形与频谱**：统一原始/含噪/滤波配色（`#1F4E79` / `#D95F02` / `#1B9E77`），降低网格密度（`alpha=0.14`），关闭轴 SI 自动前缀消除 `(x0.001)`。
3. **指标卡片与作用域**：顶部新增 4 张高亮核心 KPI 卡片（`Average HR`、`Detection F1-score`、`HR Error`、`SNR Improvement`），明确标注整段作用域及当前可视窗口范围，并将 `Viewport Inst. HR` 绑定至当前可视窗口内 R 峰。
4. **新增控制与标签页**：左侧增加 `Max Peak Width Guard (T-wave Filter)` 开关与滑块（`40–200 ms`）；新增 `Convolution Analysis`（实时双域卷积对比与耗时曲线）与 `Experiment Results`（真实 CSV 曲线与数据表浏览）两个标签页；`run_demo.py` 新增 `--tab` 启动参数。

---

## 四、测试扩充 (`tests/`)

- 测试用例由 27 项扩充至 **32 项**，全部通过（`pytest tests -v`，耗时 `9.82 s`）：
  - 新增 `test_beat_symbols_whitelist_excludes_question_mark`
  - 新增 `test_zero_phase_iir_actual_response_matches_displayed`（含短信号防护测试）
  - 新增 `test_peak_width_filter_rejects_broad_twave_preserves_sharp_rpeak`
  - 新增 `test_detector_and_metrics_handle_flat_and_extreme_thresholds`
  - 扩充 `tests/test_gui.py` 覆盖窗口缩放、极端参数、`Convolution Analysis` 与 `Experiment Results` 标签页并生成 4 张最新截图。
