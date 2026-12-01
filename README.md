# 足球联赛战术分析 Agent

由Codex理解任务并选择分析配置，Python工具执行数据检查、战术因子分析、K-means聚类、动作PCA、球队与球员案例、报告生成和产物校验。可在本地离线运行默认案例，无需API Key。

## 快速运行

使用Python 3.10及以上创建独立环境：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/football_agent.py plan --config configs/premier-league.json
.venv/bin/python scripts/football_agent.py run --config configs/premier-league.json --output reports/premier-league-2016-2025
.venv/bin/python scripts/football_agent.py verify reports/premier-league-2016-2025
```

默认读取仓库3份真实归档CSV：英超2016–2017至2024–2025，共9赛季、180个球队赛季观测。球队案例为曼联与曼城，球员案例为哈兰德。每次使用新的输出目录。模型以选定联赛全体球队为参照群体。

## Agent工作流

`AGENTS.md` 与 `SKILL.md` 提供任务理解、工具选择、结果检查和交付规则。命令行提供可审计的确定性工具链；自然语言任务由Codex映射为JSON配置，命令行本身不连接语言模型。

| 命令 | 行为 |
| --- | --- |
| `plan --config ...` | 校验配置、文件是否存在，列出步骤和网络需求 |
| `run --config ... --output ...` | 执行分析、生成执行日志、检查产物后发布 |
| `verify <报告目录>` | 独立检查SHA256、样本覆盖与模型附件 |

成功状态为 `ok`；有模型不可用等限制时为 `completed_with_limits`；失败返回非零退出码并保存日志。已有报告禁止覆盖。底层入口 `scripts/football_report.py` 仍可兼容调用。

## 输出

| 产物 | 内容 |
| --- | --- |
| `report.html`、`report.md`、`figures/` | 图表内嵌HTML、可编辑报告和SVG/PNG图表 |
| `teams.csv`、`players.csv`、`player_cases.csv` | 实际使用的数据与案例 |
| `factor_*.csv`、`cluster_*.csv`、`action_*.csv` | 载荷、得分、聚类中心、占比与动作指数 |
| `analysis.json` | 模型可用状态、缺失处理和诊断 |
| `agent_trace.jsonl` | 配置、读取、建模、报告与完成事件 |
| `validation.json`、`manifest.json` | 校验结果、来源、版本和文件摘要 |
| `config.resolved.json` | 本次解析后的参数 |

数据不足的模型不生成相应附件，报告说明原因。失败日志位于输出父目录的 `agent-failures/`。

## 修改分析任务

复制 `configs/premier-league.json`，设置联赛、完整赛季、球队、球员与可选事件。数据相对路径以配置所在目录为准，脚本可从任意目录调用。

支持英超、西甲、德甲、意甲、法甲。归档只属于英超；其他联赛和范围使用真实CSV、保存的HTML或在线来源。`configs/custom-league.json` 为需要提供CSV的配置示例。参考 [数据约定](references/data-contract.md)、[方法约定](references/analysis-methods.md) 与 [报告规范](references/report-standard.md)。来源返回403/429时停止。

## 扩展至2025–2026

已使用保存的FBref实测数据接入20支球队、每队38场，合并后为10赛季、200个球队赛季观测。默认9赛季归档保持独立。

新增赛季整季缺少“场均赢得点球数”：原12项风格指标与8项动作指标的模型会报告不可用。另提供显式剔除此项的配置，按11项风格指标与7项动作指标对全部赛季重新拟合：

```bash
.venv/bin/python scripts/football_agent.py plan --config data/season-extension-2025-2026/config.reduced.json
.venv/bin/python scripts/football_agent.py run --config data/season-extension-2025-2026/config.reduced.json --output reports/premier-league-through-2026
.venv/bin/python scripts/football_agent.py verify reports/premier-league-through-2026
```

此方案不填补整季缺失，状态保留为 `completed_with_limits`，并明确列出被剔除指标。严格保留原指标时使用同目录的 `config.strict.json`。原始数据指纹与导入说明见该目录的 `import-manifest.json`，详细验证见 [2025–2026接入验证](docs/SEASON_2025_2026_VALIDATION.md)。

## 验证与复用

```bash
.venv/bin/python -m unittest discover -s tests -v
```

`tools/package_skill.py --output <新目录>` 可按显式清单打包运行入口、配置、说明和3份归档CSV。历史数值附件保留用于对照，当前任务始终从输入重新计算。清理清单见 [docs/cleanup-manifest.json](docs/cleanup-manifest.json)，检查结果见 [docs/REVIEW.md](docs/REVIEW.md)。
