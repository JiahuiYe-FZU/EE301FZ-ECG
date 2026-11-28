# EE301FZ ECG — 最终交付与发布验收报告 (`RELEASE_DELIVERY_REPORT.md`)

**软件名称**：`ECG Signal Processing Lab`  
**可执行文件**：`ECG_Signal_Processing_Lab.exe`（`onedir` 独立分发包：`EE301FZ_ECG_Windows_x64_v1.0.0.zip`）  
**交付日期**：2026-11-28

---

## 1. GitHub 仓库与 Release 核心信息

| 项目 | 实测验证结果 |
|---|---|
| **GitHub 账号** | `JiahuiYe-FZU`（说明：原请求中 `JiahuiYeFZU` 在 GitHub 返回 404 不存在，经用户明确确认切换使用本机已授权的账号 `JiahuiYe-FZU`） |
| **仓库真实地址** | `https://github.com/JiahuiYe-FZU/EE301FZ-ECG` |
| **仓库可见性** | `PUBLIC`（`"isPrivate": false`，已按用户明确授权由 `PRIVATE` 切换为公开仓库） |
| **主分支与代码提交 Hash** | `main`（Release `v1.0.0` 对应 commit：`a90b0672f4099efc4a8430b3e73cba215eb557f6`；初始提交：`7821a39d250d195c761704d5ada7a3a3901cdae8`） |
| **Release 真实地址** | `https://github.com/JiahuiYe-FZU/EE301FZ-ECG/releases/tag/v1.0.0` |
| **Release 标题** | `ECG Signal Processing Lab v1.0.0` |
| **Windows 软件直接下载地址** | `https://github.com/JiahuiYe-FZU/EE301FZ-ECG/releases/download/v1.0.0/EE301FZ_ECG_Windows_x64_v1.0.0.zip` |
| **压缩包大小** | `231,024,646` bytes（`220.32 MB`） |
| **SHA-256 校验值** | `7F0BC6E860A88512F20D5A8ADBAA9F26C6BE1D8E1D55CAFFE487BFA12DF8F8B3`（已从 GitHub Release 重新下载并逐字节比对一致） |

---

## 2. 最新 GUI 截图与回退范围说明

### 最新 GUI 截图
- 仓库内路径：[assets/gui_preview.png](assets/gui_preview.png)（同步保存于 [results/logs/gui_offscreen_preview.png](results/logs/gui_offscreen_preview.png)）
- 远程核验地址：`https://github.com/JiahuiYe-FZU/EE301FZ-ECG/blob/main/assets/gui_preview.png`（`275,742` bytes，可正常访问并在 `README.md` 内嵌渲染）

![ECG Signal Processing Lab GUI](assets/gui_preview.png)

### GUI 回退范围
1. **恢复 Round 1 经典三栏布局与视觉风格**：
   - 取消 Round 2 的多标签页（`Convolution Analysis` / `Experiment Results`）、顶部 4 张 KPI 卡片及自定义 QSS 卡片样式，恢复 Round 1 原生 Qt 控件外观、窗口默认比例（`1520 × 920`）、三栏分割比例（`[330, 680, 510]`）、顶部 `#F8FAFC` / `#CBD5E1` 标题栏与 `#EFF6FF` 教学声明徽章。
   - 保留左侧 4 组参数面板、中间 3 幅纵向联动的 ECG 波形图（`#1F4E79` 原始参考、`#D95F02` 加噪信号、`#1B9E77` 滤波结果 + `#10B981` 绿三角检测 R 峰 + `#475569` 灰圈参考心搏）、右侧 Hann 窗单边 FFT 频谱图、滤波器级联频率响应图（`#7570B3`）及 `Real-Time DSP & Evaluation Metrics` 2×4 指标网格。
2. **在保持旧版视觉风格的前提下合理接入新增功能**：
   - 在 `3. Digital Filter Controls` 的 `Filter Family` 下拉框接入 `FIR (FFT Zero-Delay Conv)`、`FIR (Time-Domain Conv)` 与 `Butterworth IIR (Zero-Phase)`（修复 PySide6 下拉 `userData` 匹配问题，切换 Preset 时可准确复位）。
   - 在 `4. R-Peak Detection Parameters` 中沿用原生复选框与滑块行接入 `Max Peak Width Guard (T-wave Filter)` 开关与 `40–200 ms` 宽度阈值滑块（默认开启 `100 ms`）。
   - 保留标准无衬线字体注册（`Segoe UI` / `Arial`）、转义 `&&` 去除多余下划线、并微调右侧指标网格字号与列宽以消除文本右边缘截断。
   - 适配 PyInstaller 打包路径（`src/config.py` 新增 `get_resource_root()`，自动解析 `sys._MEIPASS` 与 `assets/`），新增窗口图标 `assets/ecg_lab.ico`。

---

## 3. 核心算法保留与无回退验证

所有核心 DSP 模块（`src/noise.py`、`src/filters.py`、`src/convolution.py`、`src/rpeak_detector.py`、`src/heart_rate.py`、`src/metrics.py`、`src/spectral.py`、`src/pipeline.py`）与 7 项实验脚本及结果（`results/tables/*.csv`、`results/figures/fig01`–`fig13`）**完整保留，未执行任何算法回退**：

- **18 个官方 MIT-BIH 心搏标注白名单**（已移除 `"?"` `Learning` 标记）：保留并通过 `test_beat_symbols_whitelist_excludes_question_mark`。
- **100 ms 峰宽限制及其开关**：保留并接入 GUI；实测 `Rec 113 [0–60 s]`（`Mixed 5 dB`）关闭宽度保护时 `F1 = 0.6744`（`FP = 56`），开启 `100 ms` 宽度保护后 `F1 = 0.9748`（`FP = 3`），与 Round 2 实验结果一致。
- **时域与频域卷积等价性**：在独立打包 EXE 内实测 Record 100 上 `FIR FFT` 与 `FIR Time-Domain` 最大绝对误差为 `3.3307e-15 mV`（`< 1e-11 mV`）。
- **FIR taps/order 区分与双向 IIR (`|H(f)|^2`) 频响修正**：全部保留并通过自动化测试。
- **SNR 标定与评价指标**：`20 / 10 / 5 / 0 dB` 目标 SNR 标定误差 `< 1e-14 dB`。
- **全量自动化测试结果**：`pytest tests -v` 共 **31 项测试全部通过**（`31 passed in 19.26s`，日志见 [results/logs/pytest_results.log](results/logs/pytest_results.log)）。

---

## 4. Windows 独立软件打包与真实验收测试结果

打包方式：PyInstaller `6.22.3` `onedir` 无控制台窗口模式（`console=False`），配置文件 [ECG_Signal_Processing_Lab.spec](ECG_Signal_Processing_Lab.spec)，一键构建脚本 [build_windows.bat](build_windows.bat)。内置 MIT-BIH 10 条核心记录（`.hea/.dat/.atr`）及 ODC-By 1.0 署名声明（[data/DATA_LICENSE_AND_ATTRIBUTION.md](data/DATA_LICENSE_AND_ATTRIBUTION.md)）。

### 实测验收清单（均针对独立解压后的 `ECG_Signal_Processing_Lab.exe` 执行）

| 验收项目 | 测试方法与环境 | 实测结果 |
|---|---|---|
| **移动目录后运行** | 将 `EE301FZ_ECG_Windows_x64_v1.0.0.zip` 解压至项目外临时目录 `%TEMP%\ECG_Lab_Relocated_Test` | **PASS** — 脱离工作区路径正常启动与加载资源 |
| **脱离 Python PATH 运行** | 剥离 `PATH` 为 `C:\Windows\System32;C:\Windows` 后启动 EXE | **PASS** — 无需系统 Python、NumPy、SciPy、WFDB 或 PySide6 |
| **软件正常启动与退出** | 无参数真实桌面启动 `ECG_Signal_Processing_Lab.exe` | **PASS** — `HasExited=False`，`MainWindowHandle=787006`，`MainWindowTitle='ECG Signal Processing Lab'`，无控制台黑框，`CloseMainWindow()` 正常退出 `ExitCode=0` |
| **ECG 记录正常加载** | EXE 内置 `--self-test` 遍历全部 10 条内置记录 | **PASS** — `100, 101, 105, 103, 106, 108, 113, 115, 119, 234` 全部加载成功 |
| **数据回放功能** | EXE 内置触发 `Start` -> `Tick` -> `Pause` -> `Reset` | **PASS** — 定时器激活，视口起点 `0.0 -> 0.1 s -> 0.0 s` 正常推进与复位 |
| **三种噪声正常生成** | EXE 内单独切换 BW / PLI (50/60 Hz) / HF 开关 | **PASS** — 均正常生成非零噪声（`std ≈ 0.0555 mV`） |
| **SNR 滑块工作正常** | EXE 内切换 `20 / 10 / 5 / 0 dB` 并校验实测输入 SNR | **PASS** — 实测 `20.00 / 10.00 / 5.00 / -4.82e-16 dB` |
| **FIR / IIR 滤波与卷积切换** | EXE 内切换 `FIR FFT`、`FIR Time`、`Butterworth IIR` | **PASS** — `FIR FFT vs Time` 差 `3.33e-15 mV`，`IIR F1 = 1.0000` |
| **HP / LP / BS 滤波器切换** | EXE 内分别关闭/开启 HP、LP、BS | **PASS** — 配置同步更新并实时重算波形与频响 |
| **R 峰检测与峰宽限制开关** | EXE 内对 `Rec 113`（5 dB）切换 Width Guard OFF vs ON (100 ms) | **PASS** — OFF: `F1=0.6744 (FP=56)` -> ON: `F1=0.9748 (FP=3)` |
| **平均心率与瞬时心率计算** | EXE 内验证平均 HR 与瞬时 HR 输出 | **PASS** — `Rec 113` 平均 HR `61.08 BPM`，瞬时 HR 数组有效 |
| **FFT 频谱与频率响应显示** | EXE 内切换 3 种 FFT 视图范围并校验 `8192` 点频响曲线，目视检查 EXE 截图 | **PASS** — `[0–180 Hz]`、`[0–5 Hz]`、`[45–65 Hz]` 与 `8192` 点响应正常渲染 |
| **预设演示场景切换** | EXE 内遍历全部 6 个 `DEMO_PRESETS` | **PASS** — 6 个预设均正常切换并保持 `Rec 100` `F1 = 1.0000` |
| **断网/阻断网络运行** | 设置无效代理 `HTTP_PROXY=http://127.0.0.1:1`、`HTTPS_PROXY=http://127.0.0.1:1` 启动 EXE | **PASS** — 完全离线运行，不发起网络请求 |
| **GitHub 仓库与 Release 下载校验** | `gh repo view`、`gh api`、`gh release download v1.0.0` | **PASS** — 下载 `231,024,646` bytes，SHA-256 与本地构建包完全一致 |

---

## 5. 已知局限性与未验证事项（如实记录）

1. **未在第二台物理隔离的纯洁 Windows 机器上实测**：本机磁盘本身安装有 Python 3.13（测试时已将工作目录移至 `%TEMP%` 并将进程 `PATH` 剥离为仅 `C:\Windows\System32;C:\Windows`），受条件限制未在从未安装过 Python 的另一台 Windows 主机上执行二次验证，也未物理拔除宿主机网卡（以阻断代理变量与内置离线数据路径替代）。
2. **GUI 手动鼠标拖拽交互**：本次已通过真实桌面启动与无头自检遍历所有控件，但未通过人工鼠标连续拖拽所有滑块进行长时间主观体验测试。
3. **教学回放边界**：本软件仅用于预录 MIT-BIH 心电信号回放与经典 DSP 教学实验，不适用于实时人体采集或任何医疗诊断；极端运动伪差或超宽畸形 QRS 时段（如 `105 [1200–1260 s]`、`108 [1200–1260 s]`）仍受固定阈值与 100 ms 宽度门限限制可能漏检。
4. **未新增单文件 (`onefile`) EXE**：按任务要求优先提供启动更快、体积与运行更稳定的 `onedir` 分发包（`EE301FZ_ECG_Windows_x64_v1.0.0.zip`），未额外打包 `onefile` 版本。
5. **跨患者在线新记录确认**：受离线环境 TLS 限制，配置中预留的 4 条在线记录（`112, 117, 123, 209`）未下载验证。
