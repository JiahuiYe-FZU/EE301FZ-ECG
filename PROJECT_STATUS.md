# EE301FZ_ECG 项目状态跟踪 (PROJECT STATUS)

**官方选题**：5. ECG Denoising and Heart Rate Detection  
**当前阶段**：Round 2 — 技术审计、缺陷修复、对照验证与 GUI 升级完成  
**项目定位**：本科 Signals and Systems 课程小组项目（经典 DSP 方法，透明可解释，不涉及医学诊断与课程报告撰写）

---

## 阶段进度概览

| 阶段 | 内容 | 状态 | 实证结果 |
|---|---|---|---|
| Round 1 (Step 1–8) | 数据下载、DSP 管线、6 项基础实验、初始 GUI 与 27 项测试 | 已完成 | 全部基础管线与 27 项基础测试建立 |
| Round 2 — 核心审计修复 | 移除 `?` 误入、区分 FIR taps 与 order、修正小能量 `0.0` 截断、校验双向 IIR 频响 | 已完成 | 见 [FINAL_TECHNICAL_AUDIT.md](FINAL_TECHNICAL_AUDIT.md) |
| Round 2 — R 峰性能与对照 | 分析 113/106 T 波误检、引入 Dev 确定的 `100 ms` 宽度门限、开展离线时间留出确认 | 已完成（在线新记录待确认） | Test-7 `5 dB` F1 `0.9390 → 0.9916`；`600–660 s` `0.9964`；在线下载受 TLS 限制未执行 |
| Round 2 — SNR 对照实验 (Exp 7) | 零人工噪声直接滤波对照与线性功率分解（Dev-3 / Test-7 分列） | 已完成 | 证实人工噪声抑制 `+22.94 dB`，`20 dB` 负增益源自原始参考自带低频漂移 |
| Round 2 — GUI 升级 | 现代浅色工程风、标准无衬线字体、4 项 KPI 高亮、作用域标注与双新标签页 | 已完成（桌面人工交互待确认） | 离屏渲染与 4 张最新截图验证通过 |
| Round 2 — 最终复验 | 7 项实验（13.69 s）+ 32 项 pytest（9.82 s）+ CSV/图表一致性 + 文档交付 | 已完成 | [results/logs/pytest_results.log](results/logs/pytest_results.log) 32/32 PASSED |

---

## 工作区保护核验
- 原有文件 `EE301FZ Group Project Handbook (2026-27) (1).pdf` 与 `report temple.docx` 保持原样，未被修改或删除。
