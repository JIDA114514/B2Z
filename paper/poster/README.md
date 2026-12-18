# ITCA 2026 线上展示海报

两版均为英文彩色 A1 竖版（594 × 841 mm）。[返回会议论文](../README.md)

| 版本 | 源文件 | 预览 | 展示图片 |
| --- | --- | --- | --- |
| 详细版，已修正表二的 6 ms 分组标签 | [SVG](detailed/poster.svg) | [PDF](detailed/poster.pdf) | [PNG](detailed/226113016482978845+线上参会+吉志学.png) · [JPG](detailed/226113016482978845+线上参会+吉志学.jpg)（300 dpi） |
| 原版，沿用论文插图和区组标记 | [LaTeX](original/poster.tex) | [PDF](original/poster.pdf) | [PNG](original/226113016482978845+线上参会+Zhixue%20Ji.png)（250 dpi） |

详细版沿用中文姓名，原版保留英文署名和原文件名。两版使用相同的论文编号 `226113016482978845`。

## 维护与导出

- 详细版在 `detailed/` 中编辑 SVG，使用 Inter Display 字体。在 Inkscape 中按整页导出，300 dpi 对应 7016 × 9933 像素。表二的 A · 6 ms 覆盖三行，B · 6 ms 覆盖含 LC-X 在内的四行。
- 原版依赖 [论文插图](../figures/)。在 `paper/poster/original/` 下运行以下命令，可将复核产物写到独立目录并保留归档文件。

```sh
latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build poster.tex
pdftoppm -png -r 250 -singlefile build/poster.pdf "build/226113016482978845+线上参会+Zhixue Ji"
```
