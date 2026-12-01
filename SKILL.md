---
name: football-tactical-report
description: 根据联赛、完整赛季、球队和球员配置，执行可审计的足球数据读取、质量检查、战术因子分析、动作PCA及案例分析。用于足球分析Agent任务、更新赛季范围和重复生成含来源与图表的分析报告。
---

# 足球联赛战术分析 Agent

将用户目标转为配置，调用本目录中的Python工具完成计划、执行和校验。默认使用英超归档；支持西甲、德甲、意甲和法甲的真实CSV、已保存HTML或在线来源。

## 工作流

1. 确定联赛、起止完整赛季、球队、球员与可选事件。参考 `configs/premier-league.json` 与 [数据约定](references/data-contract.md)，将新任务配置单独保存。日期范围无法对应整季时先确认。
2. 阅读 [方法约定](references/analysis-methods.md) 和 [报告规范](references/report-standard.md)。选择Python 3.10及以上环境，安装 `requirements.txt`。
3. 执行 `python <项目>/scripts/football_agent.py plan --config <配置>`；检查所需文件、数据来源和分析步骤。归档只覆盖英超2016–2017至2024–2025，其他范围提供实际数据。
4. 执行 `python <项目>/scripts/football_agent.py run --config <配置> --output <新目录>`。输入路径相对于配置目录，输出路径相对于当前工作目录。保留 `agent_trace.jsonl`、`analysis.json`、`validation.json` 和 `manifest.json`。
5. 执行 `python <项目>/scripts/football_agent.py verify <报告目录>`，查看HTML与图表。核对样本、模型可用状态和球员覆盖后交付报告及附件；模型不可用时说明原因。

## 处理边界

- 在所选联赛与赛季的全部可用球队上建模；球队和球员选择用于案例展示。更换样本后重新拟合并解释载荷及聚类编号。
- 显式映射名称别名；主键重复、数值无穷或完整赛季缺失时停止。排行榜缺失不补零；转会分队与多队合计行避免重复相加。
- 数据或样本不足时保留描述报告与模型不可用原因。`completed_with_limits` 表示报告可交付但存在明确限制；校验失败返回非零退出码。
- 事件前后差异只用于描述；球员空间作用需要录像、事件或追踪数据。动作指数与实际联赛积分分列。
- 在线403/429立即停止。失败日志位于输出父目录的 `agent-failures/`，不自动反复请求。
- 输入不改写、既有报告不覆盖。默认交付HTML、Markdown、CSV与图表；另有Word/PDF要求时基于本次报告制作并检查。

## 示例

- 分析英超2016–2017至2024–2025，球队为曼联与曼城，球员为哈兰德。
- 使用提供的西甲CSV，分析2022–2023至2024–2025的巴萨与皇马。
- 更新赛季配置，生成新报告并校验全部产物。
