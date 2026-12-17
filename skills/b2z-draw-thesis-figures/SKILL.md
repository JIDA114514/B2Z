---
name: b2z-draw-thesis-figures
description: 为 B2Z 中文论文绘制 Matplotlib 或 TikZ 矢量图，编排和检查 LaTeX 三线表、分组表头与数值对齐，用 pdftoppm 验收正文图表。
---

# 中文论文图表编排与视觉验收

仅处理表格时，先按“中文矢量图”第 1 步核对证据，再按“正文表格”执行。图表均须检查编译后的正文页。

直接引用文献图表时在正文及图表题右上角标注文献序号。图表在紧邻前文引出，居中且题与图表同页。图在题上，表在题下。题用五号，单行居中，多行两端对齐、左右各缩进四字。图表用单倍行距。图题前 6 后 12 磅，表题前 12 后 6 磅。附注置于图题或表格下方，五号顶格，前后各 6 磅。正文可用 `\floatnote{...}`。表体含 `tabular*` 用五号，单行行高约 0.6 cm，三线表外线 1.5 磅、内线 0.75 磅。逐项写清条件，禁用“同上”“同左”。

## 正文表格

1. **先确定比较对象。** 逐列核对指标、单位、分母和分组依据。区分单轮与合并、首次尝试与计划尝试内、模型与实测、在线与离线。表题放在表上方，保留原有标签和交叉引用。表下注明特殊配置、符号和统计范围。未测或无此项留空，未发现用“…”并按需在表注说明。实测零值照录，零成功的单位成本写 `N/A`。
2. **按内容选择对齐方式。** 数据表的表头、短分类字段、编号和计数居中。连续数值按小数点对齐，同列精度一致时可右对齐，用 `\multicolumn{1}{c}{...}` 单独居中表头。均值与标准差的 `±`、正负号和有效数字应纵向对齐，可用 `\phantom{0}` 预留数字宽度或采用已有的数值列工具。保留来源精度。长文本比较表用定宽、左对齐、可换行的 m 列，单元格上下居中。
3. **让分组与比较方向一致。** 用模板已有的 `booktabs` 三线表，不加竖线。相邻多行共用的工作点、策略或配置可用 `\multirow` 垂直居中。大组间用 `\midrule`，子组间用 `\cmidrule(lr){起列-止列}`，避开仍在跨行的单元格。多级表头用 `\multicolumn` 跨列标明共同单位或分母，子列标明区组或指标。只有确实共享同一值的相邻行才合并。
4. **拆开需要逐列比较的数值。** 区组计数各占等宽子列，合并结果独立成列。观测数与 P95、配对差均值与置信区间分别列示。单一比例可保留分子/分母。参照[第三章](../../thesis/chapter/c3.tex)表 3-6、3-8、3-9 和[第四章](../../thesis/chapter/c4.tex)表 4-3 至 4-7。紧凑表按自然宽度居中，宽表可用 `tabular*` 配合 `\linewidth`、`\extracolsep{\fill}` 和定宽 `w{c}{...}` 子列。优先精简重复表头、调整列间距和行距，避免整体缩放导致字号过小。
5. **核验数据和版面。** 拆列或合并后按原行的工作点、策略、模式和区组逐项回对数值、单位、符号、脚注及缺失标记。按[工程编译流程](../b2z-verify-references-build/SKILL.md)生成正文 PDF，使用下文第 4 步的 `pdftoppm` 命令查看受影响页。检查表头归属、数字对齐、横线范围、表注换行、版心和分页，确认无溢出、错列或裁切。交付时列出调整的表号、数据核对结果及已检查的 PDF 页码。

## 中文矢量图

1. 读 `AGENTS.md`、目标章节及该图要表达的比较。数据图先定位 CSV/JSON、统计口径、单位和分母。协议图先核对设计基准。标清在线、离线、模型推算和实测系列。零成功的单位成本标为 N/A。配对区间和点估计按原报告计算或直接读取。参考既有图时按数据重绘。

   - M1 的共参考间距、残差和同次匹配取自 `l1_score/runs.csv`。其中 `paired_tasks` 统计至少有一次同次尝试双侧匹配的任务。K 次内联合解析允许两侧在不同尝试中成功，绘制该指标时读取报告中的联合解析列。[逐轮评分](../../python/experiments/phase4_m1_20261207/l1_score/runs.csv) · [M1 原始报告](../../python/experiments/phase4_m1_20261207/report.md)
   - M2 接入代价取 Run 3141–3143 各自的 `run_result.json`，提交波形读 `score.ledger.submitted_air_us`（每轮总量，按该轮任务数折算为单任务成本），板端生成耗时读 `board_timing.gen_stage_us.median`。[B2Z M1/M2 统一实验报告](../../doc/thesis/phase4_m1_m2_results_20261208.md) · [16 dB 批次数据](../../python/experiments/phase4_m2_hi_sir_20261208/)
   - M2 论文主比较使用 `R0_att16` 的 Run 3141–3170。画最高已确认的稳定吞吐读 `summary.json` 的 `highest_confirmed_points_by_aux_offset_us`，画逐轮扫描和确认读 `runs.csv`，扫描轮为 3144–3155，确认轮为 3156–3170。图中涉及 30 dB 资格、扫描及确认记录时，按其实际 RF 条件标注系列。[确认点](../../python/experiments/phase4_m2_hi_sir_20261208/analysis_m2_final/summary.json) · [逐轮数据](../../python/experiments/phase4_m2_hi_sir_20261208/analysis_m2_final/runs.csv)
   - M4 稀疏时间信标三区组对照（Run 3057–3062，`B4` vs. 无信标）读 `m4_confirmatory_summary.csv`（区分 500/150 µs 与跨侧容差列，保留缺真值上下界，零成功单位成本标 N/A）；L2 受控扰动回放（3058/3059/3062 及 M1 3004/3008/3012）的分段误差、容差—可用率曲线与状态转换分别读 `l2_phase_summary.csv` 与 `l2_state_transitions.csv`，图注显式标明“实录时间戳受控扰动回放”。表 5-5 采用 L2-0 至 L2-4 和密集命令对照。图 5-3(a) 依次列出 L2-0、L2-2、L2-1、L2-4，每行 48 项。绘制 L2-3 容差—可用率曲线时，对每个容差场景只取一条 `run=合并`、`phase=all` 的记录（固定选 `side=ble`），以 `usable / planned` 计算确认可用率，并单列 `unknown_truth`。联合任务分类在两侧记录中重复，汇总以一次计数为准。[M4/L2 结果报告](../../doc/thesis/phase4_m4_l2_results_20261208.md) · [M4 汇总表](../../python/experiments/phase4_m4_20261208/m4_confirmatory_summary.csv) · [L2 分段表](../../python/experiments/phase4_m4_20261208/l2_phase_summary.csv) · [L2 状态序列](../../python/experiments/phase4_m4_20261208/l2_state_transitions.csv)
   - 绘制第 5.4.3 节[信标更新与超时规则消融](../../doc/thesis/m4_beacon_ablation_20261217.md)的表或图时从[分组数据](../../python/experiments/m4_beacon_ablation_20261217/summary.csv)选 `source=B4`、`block=all` 和 `scope=idle`（45 项）。分段另用 `early`（18 项）、`late`（27 项），不与合计行累加。含冷启动的全轮结果单列，分母为 48 项。真实无信标 `silent` 的放行全待核，缺单侧误差记 N/A。各组样本不同时，比较拟合后的预测误差须另核对共同任务和放行状态。

2. 数据图可参考 `paper/scripts/` 下的既有绘图脚本（`plot_fig1_layout*.py`、`plot_fig2_p4_tradeoff*.py`、`plot_fig3_ch3_diag.py`），但硕士中文图源码与矢量产物应在 `thesis/` 下独立维护，勿修改主工作树冻结的 `paper/scripts/`；采用 Matplotlib 的非交互后端并输出 PDF。协议结构、包布局和时序示意适合 TikZ，在论文 XeLaTeX 环境中编译。内嵌 TikZ 时复用论文的中文字体设置，在导言区声明实际使用的库；独立生成时验证预览和正文导入后的字体与缩放。`thesis-uestc.cls` A4 版心宽度为 `150 mm`（约 `5.91 in`），按正文 1:1 目标尺寸设计字号、笔画、线型和色彩；视觉层级优先突出主方案与关键对照趋势，同一指标保持编码一致且灰度下可区分，图内及图注仅保留必要的系列名、单位、分母或区间说明，不堆砌长段局限与免责文字（交由正文与讨论章节承接）。源码与论文需要的矢量文件一并维护，栅格预览用于验收。

   - **学校格式要求与项目绘图约定**：
     - **分图序号与分图题位置。** 学校允许序号置于分图下方居中或左上角等位置。本项目统一用左上角。凡包含多面板的 TikZ 框图与 Matplotlib 多子图，图内各分图**左上角仅放纯序号 `(a)`、`(b)`**（不放完整文字分图标题，避免在 Matplotlib `set_title` 或 TikZ 外框顶部写长段分图标题）；各分图标题统一写入同一条 `\caption[主图题]{...}`，排在主图题文字之后，全书统一采用 `主图题。(a) 分图一；(b) 分图二` 格式。
     - **以成稿字号验收。** 依照[学校撰写规范](https://gr.uestc.edu.cn/xiazai/114/3917)第 2.3、2.4 和 2.6 节，图内普通文字与图题均为五号（10.5 pt），包括分图序号、刻度、图例、数据标注和字段名。TikZ 使用 `\small`，Matplotlib 按插入后的物理宽度设置字号。数学上下标按数学排版处理。中文用宋体，英文和数字用 Times New Roman。量符号用斜体，单位用正体，轴题和表头按“量/单位”标注。密集时简化说明、增加图高或改为上下分图。禁止通过全图缩放或局部小字塞入内容。
     - **项目统一色板。** 所有 TikZ 图必须使用 `thesis/pic/figure_palette.tex` 中的 `thesis diagram` 样式与语义色（`figInk #243B53`、`figBLE #2878B5`、`figIEEE #169B88`、`figAccent #E58B32`、`figAlert #CC554E`、`figSlate #485A79` 及对应的 `*Text` 深色文字变体）；后续 Matplotlib 数据图同步复用相同十六进制色号，确保全书视觉风格一致且黑白打印清晰。淡色块填充保持在 `15%–26%` 低饱和区间，浅底辅助文字的深度不低于 `figInk!82`（保证纸质打印锐度）。
     - **项目多面板框图尺寸与垂直间距。** 凡包含 `(a)`/`(b)` 等上下堆叠浅底外框（`band`）的结构图/框架图，统一遵守：
       - 外框样式与宽度：`band/.style={draw=figInk!27, rounded corners=2pt, fill=figInk!3}`，固定宽度 **`144 mm`**（居中 `x=7.2`，左对齐纯序号 `(a)`/`(b)` 置于 `x=0`）；
       - 分图序号至所属外框顶边距离：**`Δ_title = 2.8 mm`（`0.28 cm`）**，即 `y_title = y_box_top + 0.28`（`\small\bfseries, anchor=west`）；
       - 上一面板外框底边至下一面板序号中心距离：**`Δ_panel = 5.8 mm`（`0.58 cm`）**，即 `y_title_next = y_prev_box_bottom - 0.58`（等价于两外框之间垂直间距 `8.6 mm`）；
       - 框内元素最外沿距外框顶/底边框至少留 **`2.0 mm`** 安全边距；图内尽量以简短标签配合工程示意图（波形、符号、门电路、时间轴、状态机等）替代大段文字。
3. 复用 [Matplotlib 字体配置](../../thesis/scripts/thesis_plot_style.py) 与 [TikZ 色板和分图框](../../thesis/pic/figure_palette.tex)。带中文的坐标标题与行内数学表达式混排时，逐项检查实际渲染的字形。若出现缺字占位符，拆开中文与公式，或把变量移到图题说明。在实际机器上定位支持所需汉字的字体；由脚本参数指定字体文件或按系统检测后选择。Matplotlib 使用 `findfont(..., fallback_to_default=False)` 或显式 `FontProperties` 验证，设置 `plt.rcParams["axes.unicode_minus"] = False`（或验证所选字体覆盖 `U+2212`）以避免 CJK 字体将负号渲染为缺字方块；导出 PDF 时检查字体嵌入与缺字警告，例如对支持的 TrueType 字体使用 `pdf.fonttype = 42`。确认中文、数字、负号和单位都可读。绝对字体路径、盘符和用户目录作为本机参数。
4. 查看独立矢量图，并将它插入正式正文后重新编译至唯一构建目录 `thesis/build/draft/`。通过 `pdfinfo` 或 PDF 阅读器确认文档物理页序，随后在 `thesis/build/draft/`（已被 Git 忽略；不再在 `thesis/build/` 下新建其他子目录）内运行以下命令，Ubuntu shell 和 Windows PowerShell 均可使用。将 12 替换为实际物理页码，文件名按本次产物填写，验收后按需清理临时 PNG。

   ```text
   pdftoppm -f 12 -l 12 -r 160 -png -singlefile "main_multifile.pdf" "page-12"
   ```

   实际打开生成的 PNG。用 PDF 文本对象或阅读器的文字属性抽查最终字号，避免只看脚本字号。按正文尺寸检查文字、图例、标记、线段、标签重叠、裁切、留白和图注。必要时提高分辨率检查。若缺少 Poppler，报告缺失，并可用本机 PDF 阅读器复核，注明实际采用的方式。

## Python 环境

- Ubuntu 在仓库使用的 Python 环境中执行 `python3` 或当前虚拟环境的 `python`。
- Windows 11 从 RadioConda Prompt 或已初始化并激活对应环境的 PowerShell 执行 `python`，通过 `python --version` 和 `python -m pip show matplotlib` 确认用到正确解释器。已知环境为 Python 3.12.9、NumPy 2.2.3、SciPy 1.15.2、Matplotlib 3.10.1、pandas 2.2.3、Pillow 11.1.0（导入名 `PIL`）。
- 路径用 `pathlib`，源数据从命令参数或源码相对位置解析。运行前单独检查 Poppler 和 XeLaTeX，按 [B2Z 编译流程](../b2z-verify-references-build/SKILL.md)处理对应构建。

绘图任务交付时列出绘图源、输入数据、矢量产物和已检查的正文页。
