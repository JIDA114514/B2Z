# 硕士论文 LaTeX 工程

《基于单一硬件底座的异构无线通信技术研究》的编辑入口为 [main_multifile.tex](main_multifile.tex)。正文按章存放在 `chapter/`，双语摘要和缩略词表放在 `misc/`，参考文献维护在 `reference.bib`。按正文表格查找 Run 编号和数据文件，请参阅[实验记录与结果溯源](../doc/thesis/experiment_evidence_index.md)。章节安排及新增实验见[硕士论文大纲](../doc/thesis/master_thesis_outline_20261130.md)，既有 UC1/C3 实测结果见 [P5 冻结报告](../doc/results/uc1_p5_frozen_results_20261124.md)，新增 M1 时间间距与 M2 接入代价/受控吞吐定稿结果见[阶段④ M1 与 M2 统一实验报告](../doc/thesis/phase4_m1_m2_results_20261208.md)，M4 固定时间信标与 L2 受控扰动回放定稿结果见[阶段④/⑤ M4 与 L2 结果报告](../doc/thesis/phase4_m4_l2_results_20261208.md)。

第 5.4.3 节在正式结果后引用[信标更新与超时规则消融](../doc/thesis/m4_beacon_ablation_20261217.md)。同一批信标实录上的更新消融解释了建链等待与任务覆盖的关系，真实无信标记录仅用于核对建链和放行。

## 编译

需要 XeLaTeX、latexmk 和 BibTeX。本机以 TeX Live 2025 验证。在 Linux 上，从模板的[字体包](https://gitlab.com/Xmagus/fonts/-/archive/thesis/fonts-thesis.zip)取出 `fzsong.ttf`、`fzhei.ttf`、`times.ttf`、`timesbd.ttf`、`timesi.ttf` 和 `timesbi.ttf`，放在 `thesis/` 根目录。这些字体是本地编译依赖，由 Git 忽略。

从仓库根目录运行以下命令。

```bash
cd thesis
latexmk -outdir=build/draft -interaction=nonstopmode -halt-on-error main_multifile.tex
```

PDF 统一生成于唯一构建目录 `thesis/build/draft/main_multifile.pdf`（后续所有编译与预览均以 `thesis/build/draft` 为唯一入口，不再在 `thesis/build/` 下创建并行子目录）。封面暂用 `master`，学位类别及待确认字段按个人材料核对后填写。M1/M2 与 M4/L2 定稿数据均已齐备（M3 默认跳过），可用于全六章正文扩写与图表绘制。

## 模板来源

本工程使用王稳维护的 [ThesisUESTC 0.9](https://github.com/x-magus/ThesisUESTC)。类文件与 BibTeX 样式保留上游版权和维护声明，采用 [LaTeX Project Public License 1.3 或后续版本](https://www.latex-project.org/lppl/)。
