---
name: b2z-verify-references-build
description: 核验 B2Z 参考文献的书目信息、最终 PDF 的外链和目标页面，并按照仓库配置在 Ubuntu 或 Windows 11 编译 ThesisUESTC 或会议稿。
---

# 参考文献核验与 PDF 构建

## 选择构建入口

读取 `AGENTS.md` 和对应工程 README，明确是硕士稿还是会议维护稿。[ThesisUESTC 上游](https://github.com/x-magus/ThesisUESTC)用于查模板用法。本仓库的 [thesis/README.md](../../thesis/README.md)、[latexmkrc](../../thesis/latexmkrc)和类文件决定实际入口、编译参数及字体。

1. Ubuntu 可用 `command -v latexmk xelatex bibtex pdfinfo pdftoppm` 查询。Windows PowerShell 用 `Get-Command latexmk,xelatex,bibtex,pdfinfo,pdftoppm`，若选用的 latexmk 发行方式需要 Perl，再检查 `perl`。记录实际工具版本和环境。Python 绘图环境与 TeX、Poppler 命令可用性分别确认。
2. 硕士工程采用 XeLaTeX、latexmk 和 BibTeX。Linux 按仓库说明确认 `thesis/` 内的字体文件。Windows 依当前模板分支验证 SimSun、SimHei 和 Times New Roman。字体不可用时报告实际缺项。
3. 在 Ubuntu 运行 `cd thesis`，或在 Windows PowerShell 运行 `Set-Location thesis`，随后用两端共通的命令。硕士工程的 `thesis/build/` 已精简为**唯一编译输出目录 `thesis/build/draft`**，后续所有日常与交付编译均固定使用 `-outdir=build/draft`（不再在 `thesis/build/` 下另建其他子目录；需确保日志、辅助文件和 PDF 严格对应新一轮全量编译时加 `-g`）：

   ```text
   latexmk -outdir=build/draft -interaction=nonstopmode -halt-on-error main_multifile.tex
   ```

   由项目的 `latexmkrc` 选择实际引擎和多轮依赖（已将 `$pdflatex` 映射为 `xelatex --shell-escape`，不要手动附加 `-xelatex`；强制全量重编可加 `-g`）。已有 LaTeX 插件可帮助诊断；检查它是否沿用仓库配置与依赖，再使用其产物。主工作树的 `paper/` 为冻结只读输入；会议稿修改与构建须在返修工作树（`../B2Z-conf-maint`，分支 `maint/conf-uc1`）按 [paper/README.md](../../paper/README.md) 分别进入 `paper/`（英文主稿）或 `paper/zh/`（中文伴生稿）执行。
4. 确认退出状态、新 PDF 与最终日志。查错字或缺字、未定义的标签或引用、BibTeX 警告和受影响页的溢出；上游 `thesis-uestc.cls` 内封面 `\makecover`（`lines 29--29`）存在已知无害的 `Overfull \hbox (3.35pt)`，正文与三线表须满足零 `Overfull \hbox`、零警告和零缺字。核对页数与目标要求。通过实际查看受影响页确认图、表、参考文献及分页。保留本次 PDF、编译日志和必要的检查记录。

## 核对文献和点击链接

1. 追踪稿件引用键到 `thesis/reference.bib` 或 `paper/refs.bib`，对照出版商、DOI 注册信息或标准组织页面核对标题、作者、出版年、出处和 DOI。区分 DOI 目标页、全文访问权限、仅在摘要中得到的证据。缺 DOI 时可用可核验的官方页面；证据不足时注明缺项。
2. 检查生成的 `.bbl` 和最终 PDF。若安装的 Poppler 支持，运行 `pdfinfo -url "main_multifile.pdf"` 检查 PDF 外链注释。PDF 的可见文本和实际 URI 要分别核对。没有该选项时，用 PDF 阅读器检查实际链接目标；需要时在已安装合适 PDF 库的环境读取链接注释。
3. 对范围内的外链跟随重定向，核对最终页面的作品标识和书目信息。报告链接缺失、截断、转义或拼接错误、跳错作品和联网受限。HTTP 成功状态只证明目标有响应；页面被认证或网络限制阻断时记录实际限制及已核对的 metadata。模板若按要求只显示部分文献的外链，按该要求判断缺失是否属于问题。
4. 链接故障按 `.bib`、生成 `.bbl`、PDF URI、最终落地页的顺序定位。在明确问题来源后修改相应层；重编译后从最终 PDF 复核，并检查参考文献的版面。

交付时列出构建入口、工具版本、PDF 路径、页数、已核查的引用键和链接状态。区分 Ubuntu 与 Windows 实际执行过的验证。
