# RepoMeld

[简体中文](./README.md) | [English](./README.en.md)

RepoMeld 清理代码仓库里的 AI/SDD 开发痕迹，例如阶段标记、过程旁白、临时计划和报告。它保留长期有用的工程理由、未完成任务和用户已有改动，并优化在编辑器里阅读的注释。

## 使用

将仓库安装为 repomeld 技能目录。Codex 可放在 .agents/skills/repomeld/，Claude Code 可放在 .claude/skills/repomeld/，OpenCode 可放在 .opencode/skills/repomeld/。其他宿主遵循自己的 SKILL.md 发现规则。宿主支持并且授权委派时，RepoMeld 按模块分配审计和验证工作。也可由主代理顺序执行。

| 意图 | 示例 |
| --- | --- |
| 仓库普查 | 用 RepoMeld 对全仓做候选普查，列出文件、线索和跳过原因。 |
| 只审计 | 用 RepoMeld 审计 apps/api，只出计划。 |
| 授权清理 | 用 RepoMeld 清理 apps/api 的阶段标记和临时文件，允许执行 L0–L2。 |
| 注释优化 | 优化 src 的注释。保留原注释类型，去掉纯排版标签，保留工具读取的内容。 |
| 核对任务 | 用实现和测试核对 TODO。把获准处理的未完成任务归档到维护文档。 |
| 导出与继续 | 导出冻结计划到我指定的路径。下一轮只执行我批准的动作 ID。 |

## 范围、权限与验证

范围支持全仓库、未提交改动、最近提交和指定路径。只审计适用于所有范围。开始时一次性解决尚未明确的范围与权限。无法交互时优先沿用明确指令，其余范围默认未提交改动，缺少写入授权时执行只读审计。

| 级别 | 处理方式 |
| --- | --- |
| L0 / L1 | 清理过程记录，改写和补写注释。在获准范围内执行。 |
| L2 | 删除或移动非运行时产物。先审查内容、引用与项目惯例并保留有用信息。 |
| L3 | 清理运行时死代码。需要明确授权，可按动作 ID 增量执行。 |
| L4 / L5 | 行为或契约变更，超出 RepoMeld 的范围。 |

先审计全部符合条件的文件，按路径核对覆盖，冻结计划后再写入。每个文件只有一个写入者。验收对照启动快照与预期输出，区分暂存区、用户原有改动和本次清理。未完成任务和无法判定的任务默认保留原文及上下文。完成情况的证据和处理授权可分别指定。 [工作流](./SKILL.md) · [计划执行](./references/plan-execution.md) · [端到端示例](./references/worked-example.md)

## 辅助命令

目标仓库的扫描与计划检查脚本使用 Python 3.8+ 标准库。普查的内容命中属于候选线索。输出包括已读、部分扫描和跳过的路径，以及两类候选是否截断。Git 仓库遵循 Git 忽略规则，扫描普通目录时排除路径链接及常见构建目录。

~~~sh
python scripts/repomeld_scan.py /path/to/repo --path apps/api
python scripts/repomeld_guard.py snapshot /path/to/repo
python scripts/repomeld_guard.py expected-files /path/to/plan.json
python scripts/repomeld_guard.py check-plan /path/to/plan.json
python scripts/repomeld_guard.py verify /path/to/plan.json
python scripts/validate_skill.py
uv run --no-project --with jsonschema python scripts/validate_skill.py --full
uv run --no-project --with jsonschema python -m unittest discover -s tests -v
~~~

发布前运行完整校验和回归测试。完整校验使用 jsonschema 检查 Schema 和示例，其他方式可在已安装 jsonschema 的 Python 环境运行同一脚本。 [MIT 许可证](./LICENSE)
