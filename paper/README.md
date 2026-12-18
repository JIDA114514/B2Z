# B2Z UC1 ITCA 返修稿

英文投稿主稿见 [main.tex](main.tex)，中文伴生稿见 [main_zh.tex](zh/main_zh.tex)。返修增加了图 3 及配套方法、结果与讨论，按原规则与跨尝试离线恢复分别报告 2410 MHz 诊断结果。提交前的四页版本可从归档源码包回查。当前稿按审稿意见组织，篇幅以实际编译产物为准。

- [英文返修 PDF](build/main.pdf) · [中文审阅 PDF](build/zh/main_zh.pdf)
- [英文返修 LaTeX 源码包](ITCA-LaTeX-source.zip)
- [ITCA 2026 线上展示海报](poster/README.md) · [详细版预览](poster/detailed/poster.pdf) · [原版预览](poster/original/poster.pdf)
- [返修方案](../doc/paper/itca_revision_plan_20261201.md) · [P5 冻结结果](../doc/results/uc1_p5_frozen_results_20261124.md) · [原批次分片回放](../python/experiments/itca_revision_20261201_lcx/lcx_report.md) · [补充诊断批次](../python/experiments/itca_revision_20261201_ch3_diag/ch3_diag_report.md)

## 双语项目组织原则（单点维护、互不污染）

```text
paper/
├── figures/                      # [共享] 矢量图 PDF（中英双版共用，不重复存两份）
├── poster/                       # 线上展示海报，含原版和详细版的源文件、预览及导出图片
├── scripts/                      # [共享] 可复现绘图脚本（直接读取冻结 CSV）
├── refs.bib                      # [共享] 唯一已核验参考文献库（单点维护）
├── main.tex                      # [英文投稿主版] pdflatex + IEEEtran
├── sections/                     # [英文投稿章节] 01–06（与 zh/sections/ 同名 1:1 映射）
├── tables/                       # [英文冻结三线表] tab-budget / tab-p4-main / tab-p2-time / tab-p4-supp
├── latexmkrc                     # 英文版编译配置 -> build/main.pdf
├── zh/                           # [中文审阅伴生版] 独立子目录，打包英文投稿时直接排除
│   ├── main_zh.tex               # xelatex + IEEEtran + ctex（Noto Serif CJK SC）
│   ├── latexmkrc                 # 中文版编译配置 -> ../build/zh/main_zh.pdf（共享 ../refs.bib）
│   ├── sections/                 # 01、03–06 五节中文正文（与英文主版对应）
│   └── tables/                   # 中文表头/表注版三线表（数字与 ../tables/ 100% 同步）
└── build/                        # [git-ignored] 编译产物（build/main.pdf 与 build/zh/main_zh.pdf）
```

## 编译命令

```bash
# 英文主版（pdflatex -> paper/build/main.pdf）
cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex

# 中文伴生版（xelatex -> paper/build/zh/main_zh.pdf）
cd paper/zh && latexmk -xelatex -interaction=nonstopmode -halt-on-error main_zh.tex
```

## 英文会议稿结构与文件映射

| 英文文件（`sections/`） | 英文节标题（5 节结构） | 图表锚点 | 说明 |
| --- | --- | --- | --- |
| `01-introduction.tex` | I. Introduction and Related Work | 回链 Sec. II–IV、Figures 1–2、Tables 1–2 | 合并引言与相关工作（原 `02-related-work.tex` 保留备查） |
| `03-protocol-design.tex` | II. Co-Packaged Protocol and Baselines | **Figure 1** (`*-4p.pdf`) + **Table 1** (`tab-budget.tex`) | 包含成本公式 `(1)–(2)`、确定性偏置与 `C3` 隔离 |
| `04-prototype-methodology.tex` | III. Prototype and Evaluation Methodology | — | 双链 SDR 台架、预注册矩阵与四项审计规则 |
| `05-evaluation.tex` | IV. Empirical Results | **Table 2**、**Figures 2–3** | 有线验证、原批次 3,600 项任务、跨尝试离线恢复、独立诊断批次 900 项任务及本侧断馈恢复 |
| `06-discussion-conclusion.tex` | V. Discussion, Limitations, and Conclusion | — | 四项有效性边界、结论与后续工作 |

## 统一宏与写作硬性红线（中英双版共同遵守）

- **术语宏**：`\proto` (`UC1`)、`\fragproto` (`C3`)、`\modejc` (`JC`)、`\modesc` (`SC`)、`\modelc` (`LC`)、`\ble` (`BLE`)、`\stdfour` (`IEEE 802.15.4`)；`BlueBee` 专指 Jiang et al. SenSys 2017 前作。
- **严禁越界表述**：不写 `"first"`；不对跨零 `df=2` 区间宣称统计显著，不对 `JC vs SC` 宣称等效；`JC vs LC` 始终声明 ch3 vs ch39 封装+信道配置级边界；截止期按 `2,730/3,600 unknown + 870/3,600 not_decoded` 列报；波形成本明确为提交设计波形代理时长；时间残差仅限本侧 IQ 采样域留出预测，不与 X-Sync 跨设备同步精度排名。

## 推进顺序

- [x] Stage-1 英文框架、冻结三线表与 2 张矢量图
- [x] 中文伴生版完整正文生成、两轮审计修订与 XeLaTeX 编译验证
- [x] 按中文版展开英文投稿正文初稿及内容审计修订（`paper/sections/`）
- [x] 按 `ITCA_Templates/` 完成 IEEE Conference 排版适配并实排收敛至常规 **4.0 页**（`build/main.pdf`）
- [x] 将 4 页英文主版（摘要润色、引言过渡优化、去内部代号 `P4/H1`、WiCast DOI 刷新）1:1 同步至中文伴生版（`build/zh/main_zh.pdf`，4 页编译通过）
- [x] 完成第 II–V 节中英双版论证聚焦、去工程路径名、集中时钟边界与清理旧 6 页中文模板（双版均稳定 4 页）
- [x] 集成图 3 与新增证据，完成四条意见的正文回应和双语同步
- [ ] 投稿前终检作者信息与通讯邮箱（如有基金资助再启用 `\IEEEoverridecommandlockouts`）
