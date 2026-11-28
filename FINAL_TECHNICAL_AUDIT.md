# EE301FZ_ECG — 第二轮最终技术审计报告 (`FINAL_TECHNICAL_AUDIT.md`)

**审计对象**：`EE301FZ_ECG`（官方选题 5：**ECG Denoising and Heart Rate Detection**）  
**课程定位**：本科 *Signals and Systems* 课程小组项目（经典 DSP 方法、透明可解释、仅用于离线教学回放，不涉及医学诊断与课程报告撰写）  
**审计日期**：2026-11-28  

---

## 一、核心技术审计（11 项逐一核查结果）

| 审计项 | 核查结论 | 发现的问题 / 边界条件 | 修复措施与实证依据 |
|---|---|---|---|
| **1. MIT-BIH 记录、MLII 导联、采样率与心搏标注筛选** | **PASS（已核验）** | 10 条核心记录（`100, 101, 103, 105, 106, 108, 113, 115, 119, 234`）均存在完整 `.hea/.dat/.atr`，含 `MLII` 导联、`fs = 360.0 Hz`、`650000` 样本（1805.56 s）、无 NaN/Inf；`load_ecg_segment` 正确过滤 `+`、`~`、`x` 等非心搏标记。 | 见 [src/data_loader.py](src/data_loader.py)、[data/processed/dataset_manifest.csv](data/processed/dataset_manifest.csv) 与 `tests/test_data_loader.py`。 |
| **2. 心搏标注白名单（特别是 `?` 等混淆标注）** | **已修复并 PASS** | **Round 1 缺陷**：`src/config.py` 中 `BEAT_SYMBOLS` 原包含 `"?"`（19 个符号）。经查 `wfdb.io.annotation.ann_label_table`（code 30），`"?"` 为 **`Learning`（学习状态标注）**，并非真实心搏符号。尽管本轮 10 条本地记录 `0–60 s` 中未出现 `"?"`，但白名单定义存在混淆风险。 | 从 `src/config.py` `BEAT_SYMBOLS` 中移除 `"?"`，保留官方 **18 个**真实心搏符号（`N, L, R, B, A, a, J, S, V, r, F, e, j, n, E, /, f, Q`），并在 `tests/test_data_loader.py` 新增 `test_beat_symbols_whitelist_excludes_question_mark`。 |
| **3. Dev / Test 严格隔离** | **PASS（附说明）** | `DEV_RECORDS = ["100", "101", "105"]` 与 `TEST_RECORDS = ["103", "106", "108", "113", "115", "119", "234"]` 在 `src/config.py` 严格划分；`exp6_parameter_sensitivity.py` 仅使用 `DEV_RECORDS`。**需如实说明**：`TEST_RECORDS` 的 `0–60 s` 在 Round 1 与本轮定位缺陷时已被查看，因此属**事后检验集**；独立确认改用本地 30 分钟记录的未触碰时间窗 `[600–660 s]` 与 `[1200–1260 s]`（详见第二节）。 | 见 [src/config.py](src/config.py)、[src/data_loader.py](src/data_loader.py) 与 [results/tables/exp4_temporal_confirmation.csv](results/tables/exp4_temporal_confirmation.csv)。 |
| **4. 噪声幅度与 SNR 标定** | **PASS（已核验）** | 当 `target_snr_db` 启用时，以零均值 `reference_ecg` 功率 $P_{\text{sig}}$ 为基准按 $\alpha = \sqrt{P_{\text{sig}} / (P_{\text{noise}} \cdot 10^{\text{SNR}/10})}$ 等比例缩放启用分量（`bw_amp`/`pli_amp`/`hf_amp` 此时仅作相对配比权重）；实测输入 SNR 误差 $< 10^{-6}\text{ dB}$。GUI 中已增加清晰提示说明该语义。 | 见 [src/noise.py](src/noise.py) 与 `tests/test_noise.py`（`20/10/5/0 dB` 全通过）。 |
| **5. FFT 幅值归一化、频率坐标与单位** | **PASS（已核验）** | `src/spectral.py` 使用 Hann 窗（`fftbins=True`）、`rfftfreq(n_fft, 1/fs)`（Hz）、除以 `N * coherent_gain` 并对单边谱非直流/非奈奎斯特分量 $\times 2$，使幅度 $A$ 的正弦波峰值读取约 $A\text{ mV}$；已补充说明 `compute_band_energy` 单位为归一化幅值平方和（$\text{mV}^2$）。GUI 已关闭 PyQtGraph 自动 SI 前缀以避免 `(x0.001)` 歧义。 | 见 [src/spectral.py](src/spectral.py) 与 `tests/test_spectral.py`。 |
| **6. FIR 阶数与 taps 数量表述** | **已修复并 PASS** | **Round 1 模糊表述**：文档与界面多处混用“101 阶 / 101 taps”。对于 Type-I 线性相位 FIR，**taps 数为 $M$（奇数），滤波器阶数为 $N = M - 1$（偶数）**。例如 HP 为 `1441 taps / order 1440`，LP 为 `101 taps / order 100`，BS 为 `301 taps / order 300`。 | 已在 `src/config.py`、`src/filters.py`、`exp2`、`exp6` 图表标签及 GUI `Convolution Analysis` 下拉菜单中全部显式区分 `taps` 与 `order = M - 1`。 |
| **7. FIR 群延迟补偿、边界效应与 FFT 零填充** | **PASS（已核验）** | `src/convolution.py` 将信号与核均零填充至 $N_{\text{fft}} = 2^{\lceil \log_2(N+M-1) \rceil} \ge N+M-1$ 彻底消除循环混叠；对线性全卷积截取 `y_full[d : d + N]`（$d = (M-1)/2$）实现精确整数群延迟补偿；`apply_fir_filter(..., causal=False)` 使用对称反射填充（`np.pad(..., mode="reflect")`）减轻端部瞬态。实测零延迟对齐互相关滞后为 `0 samples`，因果 FIR 级联滞后 `920 samples`（2.56 s）。 | 见 [src/convolution.py](src/convolution.py)、[src/filters.py](src/filters.py)、`exp3` 与 `exp7`。 |
| **8. 双向 IIR 实际频响与显示一致性** | **已修复增强并 PASS** | `_stage_freq_response` 对零相位 `sosfiltfilt` 取 `|H(f)|^2`，使 `-3 dB` 单程截止频率对应 `-6.02 dB`；实测 `0.5 / 10 / 40 / 80 Hz` 正弦通过 `apply_filter_cascade(..., family="iir")` 的稳态增益（`-6.02, -0.00, -6.03, -43.59 dB`）与显示响应（`-6.63, -0.00, -6.02, -43.57 dB`）一致（仅 0.5 Hz 因 `worN=4096` 栅格间距存在微差，已将默认 `worN` 提升至 `8192` 并增加极短信号 `sosfiltfilt` 长度保护）。 | 见 [src/filters.py](src/filters.py) 与新增测试 `test_zero_phase_iir_actual_response_matches_displayed`。 |
| **9. R 峰一对一匹配与 TP/FP/FN 计算** | **PASS（已核验）** | `match_rpeaks` 在 $\pm 100\text{ ms}$（$\pm 36\text{ samples}$）内按时间差从小到大全局贪心一对一匹配，使用 `used_det` / `used_ref` 集合严格禁止一峰多配，TP/FP/FN 恒等于匹配对数、未匹配检测峰与漏检参考峰。 | 见 [src/rpeak_detector.py](src/rpeak_detector.py) 与 `tests/test_rpeak_and_hr.py`。 |
| **10. GUI 指标计算范围（可视窗口 vs 完整片段）** | **已修复并 PASS** | **Round 1 模糊点**：GUI 原未说明指标基于整段 60 s 还是当前 8 s 可视窗口。现已在右侧指标卡顶部实时显示 `Scope: Full Analysis Segment (0–60 s, 21600 pts) | Viewport: X.X–Y.Y s`；4 项核心指标与 TP/FP/FN 基于完整分析片段，而 `Viewport Inst. HR` 明确基于当前可视窗口内检测到的 R 峰实时计算（不足 2 峰时显示 `N/A (<2 peaks in view)`）。 | 见 [gui/app.py](gui/app.py) `_update_viewport_metrics` 与截图 `gui_workspace_latest.png`。 |
| **11. 精度截断误表述为“完全消除噪声”** | **已修复并 PASS** | **Round 1 缺陷**：`exp1` 使用 `round(..., 6)`、`exp2` 使用 `round(..., 8)`，将 `8.44e-10`、`1.96e-15` 等极小残余能量截断成 `0.0`，导致文档误述为“衰减至 `0.0` / 彻底消除”。实际未截断值分别为：`FIR HP+LP` 50 Hz 残余 `8.4355e-10`（抑制 `62.91 dB`），`FIR HP+LP+BS` 为 `1.9637e-15`（抑制 `119.24 dB`），`IIR HP+LP+BS` 为 `1.1241e-09`（抑制 `61.66 dB`）。 | `exp1` 与 `exp2` CSV 改用科学计数法（`%.4e`）并新增 `*_suppression_db` 列；所有文档与结论已更正。 |

---

## 二、R 峰检测性能检查与局限性如实说明

### 1. 对 Record 113 与 Record 106 误检根因的实证纠正
- **Record 113（Test，0–60 s）**：共 58 个心搏（`57 N + 1 a`）。原始基线检测器产生 **`FP = 56`**（`F1 = 0.6744`，HR 误差 `56.36 BPM`）。实测所有 FP 均位于前一个 R 峰之后 `286–356 ms`（超出 `250 ms` 不应期），峰高 `0.48–0.62 * P99`，半高全宽（FWHM）达 **`92.2–143.2 ms`**（中位数 `112.0 ms`），而真实 R 峰 FWHM 仅为 **`19.0–22.8 ms`**——确认为高大宽阔 T 波误检。
- **Record 106（Test，0–60 s）**：**纠正 Round 1 错误归因**——Round 1 曾将 106 的 11 个 FP 归因于“频繁 PVC 宽大畸形波群”，但核查 `dataset_manifest.csv` 与 `.atr` 标注后发现，`106 [0–60 s]` 全部 **67 个参考心搏均为 `N`（正常窦性心搏）**，并无 PVC 标注（PVC 主要出现在 `60 s` 之后：`60–120 s` 含 21 个 `V`，`120–180 s` 含 38 个 `V`）。`106 [0–60 s]` 的 11–12 个 FP 位于前峰后 `264–286 ms`，FWHM 为 **`89.9–123.7 ms`**，同样是显著 T 波误检（真 R 峰 FWHM 仅 `21.8–30.7 ms`）。已修正 `src/config.py` 中 `RECORD_NOTES["106"]`。

### 2. 开发集确定的简单物理改进规则（无测试集调参）
仅依据 **Dev 集（`100, 101, 105`）** 统计：所有开发集心搏（含 `105` 的 4 个 PVC）经滤波后 FWHM 范围为 **`19.4–46.0 ms`**。根据经典生理学先验（正常 QRS 时限窄于复极 T 波），在现有 `scipy.signal.find_peaks` 调用中仅增加单一物理宽度上限 **`max_peak_width_ms = 100.0 ms`**（`rel_height=0.5`，相对 Dev 最大 FWHM 保留 $>2\times$ 安全裕量，未引入复杂算法，也未使用任何测试集调参）。

### 3. 核心集（0–60 s）与未触碰离线时间留出确认集对比
- **核心集 `0–60 s`（Mixed 5 dB，Seed 42）**（注：`Test_7 [0–60 s]` 在本轮诊断中已被查看，属事后对照）：
  - **Dev-3**：Baseline F1 = `1.0000` → Width-100 ms F1 = `1.0000`（HR MAE 保持 `0.00 BPM`）。
  - **Test-7（事后）**：Baseline F1 = `0.9390`（HR MAE `9.819 BPM`）→ Width-100 ms F1 = `0.9916`（HR MAE `0.731 BPM`）。其中 `Rec 113` FP 由 `56 → 3`（F1 `0.6744 → 0.9748`，HR 误差 `56.36 → 3.06 BPM`）；`Rec 106 [0–60 s]` FP 由 `11 → 1`（F1 `0.9241 → 0.9926`）；`Rec 106 [60–120 s]`（含 21 个 PVC）F1 由 `0.9589 → 0.9929`；`Rec 106 [120–180 s]`（含 38 个 PVC）F1 由 `0.9200 → 0.9650`（注：其中 5 个宽 QRS PVC 因 FWHM 接近 90–98 ms 与局部波形叠加发生漏检 `FN = 5`）。
- **离线时间留出确认集（同一批 10 条 30 分钟本地记录的未触碰后续时间窗，未经任何参数调优）**：
  - **`600–660 s`**：`Dev_3` 保持 `0.9980 → 0.9980`；`Test_7` 由 `0.9466`（HR MAE `9.129 BPM`）提升至 **`0.9964`**（HR MAE `0.444 BPM`），零回归。
  - **`1200–1260 s`**：`Test_7` 由 `0.8318`（HR MAE `16.070 BPM`）提升至 **`0.9181`**（HR MAE `6.314 BPM`）；但 **`Dev 105 [1200–1260 s]`** 暴露真实边界局限——该段存在剧烈肌电/运动伪差与宽畸形心搏，基线与 100 ms 宽度门限均发生显著漏检（Baseline `F1=0.7419, FP=27, FN=21`，Width-100 ms `F1=0.6980, FP=7, FN=38`），`Rec 108 [1200–1260 s]` 极低幅宽 QRS 亦存在 `FN=35`。
- **未完成的跨患者独立确认（诚实声明）**：计划从 PhysioNet 下载 4 条全新 MIT-BIH 记录（`112, 117, 123, 209`）作跨患者独立验证，但受本地网络/代理 TLS 限制（`SSLEOFError` / 握手超时）无法下载新数据，因此**不声称跨新患者的独立泛化验证已通过**，标记为 `PENDING CONFIRMATION`；GUI 已提供 `Max Peak Width Guard` 开关供教学演示对比启用/关闭差异。

---

## 三、SNR 异常现象验证（Exp 7 无人工噪声对照实验）

针对 `Exp 5` 在高输入 SNR（`20 dB`）下出现负 SNR Improvement（All-10 均值 `-9.638 dB`）的现象，在 `experiments/exp7_snr_control_analysis.py` 中对 10 条记录进行了 **零人工噪声参考信号直接滤波对照** 与 **线性误差功率分解**（利用 FIR 线性特性 $H(x+v) - x = [H(x) - x] + H(v)$），分别汇总 Dev-3 与 Test-7：

| 数据子集 | 输入人工噪声 SNR | 零噪声直接滤波 Output SNR (HP+LP+BS) | 零噪声单级 HP Output SNR | 零噪声单级 LP / BS Output SNR | 人工噪声真实抑制量 $\text{Supp}(v)$ | 功率比 $\frac{P(H(x)-x)}{P(v)}$ | 相对原始参考 SNR Gain | 相对滤波参考 Output SNR |
|---|---|---|---|---|---|---|---|---|
| **Dev_3** | `20.0 dB` | `11.868 dB` | `12.337 dB` | `22.302 / 30.306 dB` | **`+22.940 dB`** | `7.954` | `-8.137 dB` | `42.518 dB` |
| **Dev_3** | `10.0 dB` | `11.868 dB` | `12.337 dB` | `22.302 / 30.306 dB` | **`+22.940 dB`** | `0.796` | `+1.823 dB` | `32.518 dB` |
| **Dev_3** | `0.0 dB` | `11.868 dB` | `12.337 dB` | `22.302 / 30.306 dB` | **`+22.940 dB`** | `0.080` | `+11.456 dB` | `22.518 dB` |
| **Test_7** | `20.0 dB` | `9.719 dB` | `9.915 dB` | `25.687 / 34.549 dB` | **`+22.940 dB`** | `14.074` | `-10.281 dB` | `42.159 dB` |
| **Test_7** | `10.0 dB` | `9.719 dB` | `9.915 dB` | `25.687 / 34.549 dB` | **`+22.940 dB`** | `1.408` | `-0.300 dB` | `32.159 dB` |
| **Test_7** | `0.0 dB` | `9.719 dB` | `9.915 dB` | `22.687 / 34.549 dB` | **`+22.940 dB`** | `0.141` | `+9.487 dB` | `22.159 dB` |

**实证因果判断（4 点严格区分）**：
1. **人工噪声抑制效果**：FIR 级联在全部记录与全部 SNR 下均稳定将人工混合噪声抑制 **`+22.94 dB`**（残余噪声功率仅为输入噪声的 `0.51%`）。
2. **原始参考 ECG 自带低频漂移变化（主因）**：零人工噪声直接滤波时，总变化几乎完全由 **0.5 Hz 高通滤波**贡献（Dev-3 单级 HP `12.337 dB` vs 全级联 `11.868 dB`；Test-7 单级 HP `9.915 dB` vs 全级联 `9.719 dB`，其中 `Rec 115` 自身自然漂移导致单级 HP Output SNR 仅 `5.403 dB`）。在 `20 dB` 微弱加噪下，被 HP 移除的“原始参考自带低频成分功率”达到人工噪声功率的 **`7.95x`（Dev-3）** 与 **`14.07x`（Test-7）**，因此以未滤波原始参考为分母计算的 SNR 必然为负。
3. **滤波器波形失真（次要贡献）**：`40 Hz LP` 对极陡 QRS 高频边沿的平滑导致零噪声 Output SNR 为 `22.30 dB`（Dev-3）与 `25.69 dB`（Test-7）；`50 Hz BS` 仅影响 `30.31 / 34.55 dB`。
4. **延迟对齐与边界效应**：零延迟互相关验证所有 10 条记录的 `lag_aligned_samples = 0`（因果模式为 `920`），排除延迟错位原因；`np.pad(..., mode="reflect")` 下整体内部 RMSE（Dev `0.055 mV` / Test `0.114 mV`）与两端 5 s 边缘 RMSE（Dev `0.077 mV` / Test `0.117 mV`）总体接近，但在低幅漂移记录 `Rec 108` 上边缘效应较明显（边缘 RMSE `0.188 mV` vs 内部 `0.058 mV`）。

---

## 四、GUI 视觉优化与验证说明

- **视觉与可用性改进**：加载正常比例无衬线字体（`Segoe UI` / 回退 `DejaVu Sans`），统一工程浅灰白卡片样式，转义全部 `&` 为 `&&` 消除下划线助记符，降低 PyQtGraph 网格透明度（`alpha=0.14`）并隐藏上/右轴脊与科学计数前缀，突出展示 4 项核心 KPI 卡片，显式标注 `Recorded ECG Playback (MIT-BIH)` 及指标作用域（`Full Analysis Segment` vs `Viewport Inst. HR`）。
- **新增标签页**：
  - `Convolution Analysis`：实时连接 `src.convolution` 对当前带噪 ECG 执行时域卷积 vs 零填充 FFT 卷积，显示误差曲线、实际耗时（ms）、加速比、`N_fft` 与群延迟。
  - `Experiment Results`：直接读取 `results/tables/exp5_snr_robustness_summary.csv`、`exp2_filter_comparison.csv` 与 `exp7_snr_control_summary.csv` 展示真实曲线与表格。
- **验证边界声明**：已通过 `tests/test_gui.py` 在 Qt `offscreen` 模式下完成全部 6 预设联动、滑块/复选框、极端参数（`-5 dB`、`0.85` 高阈值）、窗口缩放（`1280×760` / `1520×920`）、回放定时器与 3 标签页自动化检验，并对 4 张最新截图进行了目视检查；**真实物理显示器上的鼠标拖拽与连续交互体验仍标记为 `PENDING CONFIRMATION`（未执行人工桌面操作）**。

---

## 五、最终复验资产索引

- **自动化测试日志**：[results/logs/pytest_results.log](results/logs/pytest_results.log)（`32 passed in 9.82s`）
- **实验运行日志**：[results/logs/experiments_run.log](results/logs/experiments_run.log)（Exp 1–7 全部成功，耗时 `13.69 s`）
- **实验表格**：[results/tables/](results/tables/) 下共 10 份 CSV + 7 份 JSON（含新增 `exp4_temporal_confirmation.csv`、`exp7_snr_control_*.csv`）
- **实验图表**：[results/figures/](results/figures/) 下 `fig01`–`fig13` 共 26 个文件（PNG 300 DPI + SVG）
- **GUI 最新截图**：
  - [results/logs/gui_workspace_latest.png](results/logs/gui_workspace_latest.png)（同步更新 [results/logs/gui_offscreen_preview.png](results/logs/gui_offscreen_preview.png)）
  - [results/logs/gui_convolution_tab.png](results/logs/gui_convolution_tab.png)
  - [results/logs/gui_experiments_tab.png](results/logs/gui_experiments_tab.png)
