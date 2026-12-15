# B2Z 论文技能

| 任务 | 技能源文件 |
| --- | --- |
| 扩写或修订硕士章节 | [b2z-draft-thesis-section](b2z-draft-thesis-section/SKILL.md) |
| 审稿视角的贡献、证据与一致性审核 | [b2z-audit-paper-claims](b2z-audit-paper-claims/SKILL.md) |
| 中文矢量图、LaTeX 表格与正文页视觉验收 | [b2z-draw-thesis-figures](b2z-draw-thesis-figures/SKILL.md) |
| 参考文献、PDF 外链及工程构建 | [b2z-verify-references-build](b2z-verify-references-build/SKILL.md) |

四个目录中的 `SKILL.md` 是随 Git 同步的工作流程。项目范围以 [AGENTS.md](../AGENTS.md) 为准。不同模型、子 agent 或会话应收到相同的任务范围、稿件路径、证据批次和所需交付物。例如：

> 读取 `skills/b2z-audit-paper-claims/SKILL.md`，从审稿人角度核对 `thesis/chapter/c4.tex` 的贡献与证据，依据 P5 和 Run 2801–2809 的独立诊断，仅输出审计意见。

## 本机注册

如需原生发现，从仓库根目录运行对应客户端的注册命令。Ubuntu 使用 `python3`，Windows 11 在 RadioConda Prompt 或相应环境已激活的 PowerShell 使用 `python`。注册脚本只依赖 Python 标准库，并统一以 UTF-8（LF）写入真实文件，无需 Windows 符号链接权限，也避免 Antigravity 跳过目录符号链接或 CRLF frontmatter 解析异常。

| 客户端 | 写入目录 | Ubuntu | Windows 11 |
| --- | --- | --- | --- |
| Antigravity CLI (`agy`) / IDE (`antigravity.exe`) | `.agents/skills/` | `python3 skills/register.py agy` | `python skills/register.py antigravity`（或 `agy`） |
| Antigravity IDE 旧版兼容（仅扫描 `.agent/skills/` 时） | `.agent/skills/` | `python3 skills/register.py antigravity-legacy` | `python skills/register.py antigravity-legacy` |
| Codex | `.agents/skills/` | `python3 skills/register.py codex` | `python skills/register.py codex` |
| Claude Code | `.claude/skills/` | `python3 skills/register.py claude` | `python skills/register.py claude` |

说明与验收：

- `agy`、`antigravity` 与 `codex` 共用 `.agents/skills/`，在同一工作树内只需注册一次即可同时供 Codex、Ubuntu 下的 `agy` 和 Windows 11 下的现代 `antigravity.exe` 使用。
- 可追加 `--check` 预览写入/清理路径，或追加 `--clean` 仅清理脚本生成的受管入口（不会触碰未托管文件）。**注意**：由于 `agy`、`antigravity` 与 `codex` 共享 `.agents/skills/`，执行 `agy --clean`（或 `antigravity --clean`、`codex --clean`）会同时移除该工作树中所有依赖 `.agents/skills/` 的应用（如 Codex、Ubuntu `agy`、Windows `antigravity.exe`）的 B2Z 技能入口；若仅清理旧版目录，请执行 `antigravity-legacy --clean`（仅作用于 `.agent/skills/`，不影响 `.agents/skills/` 与 `.claude/skills/`）。从旧版 `.agent/skills/` 切换回标准 `.agents/skills/` 时，先运行 `antigravity-legacy --clean` 再运行 `agy`/`antigravity`，避免出现重复条目。
- 注册与清理必须在目标工作树内部运行：脚本会校验当前工作目录、源文件及全部目标路径均位于当前工作树内，并拒绝穿越符号链接或 Windows 目录联接，避免越过当前工作树写入或删除外部目录及其他工作树的文件。
- **Ubuntu `agy` 验收**：在当前仓库根目录启动 `agy`（已打开会话可执行 `/skills reload`），运行 `/skills` 确认列出四个 `b2z-*` 技能；CLI 也会自动注册为 `/b2z-draft-thesis-section` 等斜杠命令。
- **Windows 11 `antigravity.exe` 验收**：将 B2Z 仓库根目录作为工作区打开，在右侧代理面板的 **Customizations** 菜单查看已加载的四个 `b2z-*` 技能（必要时重载窗口）。若所用 `antigravity.exe` 版本尚未启用 `.agents/skills/`，改用 `antigravity-legacy`；若个别版本忽略 Git 忽略项或处于只读环境，可直接在提示词中按上方示例读取 `skills/b2z-*/SKILL.md`。
- 入口仅作用于当前工作树（不写入 `~/.gemini/config/skills/` 或 `~/.gemini/antigravity-cli/skills/` 全局目录），确保主分支与返修工作树各自使用所在检出版本的源文件。Git 拉取后正文更新立即体现在源文件中；技能名称或简介更新后重新运行本机注册。

[Agent Skills 格式](https://agentskills.io/specification) · [Antigravity Skills 文档](https://antigravity.google/docs/skills) · [Codex 发现规则](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills) · [Claude Code 技能加载](https://code.claude.com/docs/en/skills#choose-where-skills-load)
