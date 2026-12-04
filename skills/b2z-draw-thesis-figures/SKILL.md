---
name: b2z-draw-thesis-figures
description: 为 B2Z 中文论文绘制数据图或协议图，用 Matplotlib（Windows 的 RadioConda）或 TikZ 生成矢量图，并用 pdftoppm 检查正式插图效果。
---

# 绘制中文矢量图和视觉验收

1. 读 `AGENTS.md`、目标章节及该图要表达的比较。数据图先定位 CSV/JSON、统计口径、单位和分母；协议图先核对设计基准。检查同一图的在线、离线、模型推算及实测系列是否有明确标注。零成功的单位成本标为 N/A。配对区间和点估计按原报告计算或直接读取；避免按像素复制已有图。
2. 数据图可参考 `paper/scripts/` 下的既有绘图脚本（`plot_fig1_layout*.py`、`plot_fig2_p4_tradeoff*.py`、`plot_fig3_ch3_diag.py`），但硕士中文图源码与矢量产物应在 `thesis/` 下独立维护，勿修改主工作树冻结的 `paper/scripts/`；采用 Matplotlib 的非交互后端并输出 PDF。协议结构、包布局和时序示意适合 TikZ，在论文 XeLaTeX 环境中编译。内嵌 TikZ 时复用论文的中文字体设置，在导言区声明实际使用的库；独立生成时验证预览和正文导入后的字体与缩放。`thesis-uestc.cls` A4 版心宽度为 `150 mm`（约 `5.91 in`），按正文 1:1 目标尺寸设计字号、笔画、线型和色彩；视觉层级优先突出主方案与关键对照趋势，同一指标保持编码一致且灰度下可区分，图内及图注仅保留必要的系列名、单位、分母或区间说明，不堆砌长段局限与免责文字（交由正文与讨论章节承接）。源码与论文需要的矢量文件一并维护，栅格预览用于验收。
3. 在实际机器上定位支持所需汉字的字体；由脚本参数指定字体文件或按系统检测后选择。Matplotlib 使用 `findfont(..., fallback_to_default=False)` 或显式 `FontProperties` 验证，设置 `plt.rcParams["axes.unicode_minus"] = False`（或验证所选字体覆盖 `U+2212`）以避免 CJK 字体将负号渲染为缺字方块；导出 PDF 时检查字体嵌入与缺字警告，例如对支持的 TrueType 字体使用 `pdf.fonttype = 42`。确认中文、数字、负号和单位都可读。绝对字体路径、盘符和用户目录作为本机参数。
4. 查看独立矢量图，并将它插入正式正文后重新编译。通过 `pdfinfo` 或 PDF 阅读器确认文档物理页序。在 `thesis/build/` 下已创建的临时预览目录（已被 Git 忽略）内运行以下命令，Ubuntu shell 和 Windows PowerShell 均可使用。将 12 替换为实际物理页码，文件名按本次产物填写。

   ```text
   pdftoppm -f 12 -l 12 -r 160 -png -singlefile "main_multifile.pdf" "page-12"
   ```

   实际打开生成的 PNG。按正文尺寸检查文字、图例、标记、线段、标签重叠、裁切、留白和图注。必要时提高分辨率检查。若缺少 Poppler，报告缺失，并可用本机 PDF 阅读器复核，注明实际采用的方式。

## Python 环境

- Ubuntu 在仓库使用的 Python 环境中执行 `python3` 或当前虚拟环境的 `python`。
- Windows 11 从 RadioConda Prompt 或已初始化并激活对应环境的 PowerShell 执行 `python`，通过 `python --version` 和 `python -m pip show matplotlib` 确认用到正确解释器。已知环境为 Python 3.12.9、NumPy 2.2.3、SciPy 1.15.2、Matplotlib 3.10.1、pandas 2.2.3、Pillow 11.1.0（导入名 `PIL`）。
- 路径用 `pathlib`，源数据从命令参数或源码相对位置解析。运行前单独检查 Poppler 和 XeLaTeX，按 [B2Z 编译流程](../b2z-verify-references-build/SKILL.md)处理对应构建。

交付时列出绘图源、输入数据、矢量产物和已检查的正文页。
