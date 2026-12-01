# 2025–2026赛季接入验证

结论：新增赛季数据可读入并与历史样本合并。保持原12项风格指标和8项动作指标时，两套模型因整季缺少“场均赢得点球数”而不可用；统一剔除此项后，11项风格指标和7项动作指标在10赛季、200个球队赛季观测上完整运行成功。

## 实际数据与范围

本次使用工作目录既有的 `Data/25-26.html` 和 `Data/25-26/top_leaders.csv`，没有重新标记旧赛季数据或将合成数据用于结论。新增20支球队均为38场；合并范围为2016–2017至2025–2026，包含端点共10赛季。

球队积分和进球抽核与[英超官方2025–2026积分榜](https://www.premierleague.com/en/tables/premier-league/2025-26)一致：阿森纳85分，曼城78分、77个进球，曼联71分。原始统计页面为[FBref赛季页](https://fbref.com/en/comps/9/2025-2026/2025-2026-Premier-League-Stats)。本次直接访问返回403，依照停止规则使用既有保存文件。

来源指纹、别名映射、缺失与多队合计行处理见 `data/season-extension-2025-2026/import-manifest.json`。新增球队名称显式映射至历史规范名，避免将同一球队识别为两个对象。球员榜单转换后新增37个球员分队观测，哈兰德新增赛季进球27个、助攻8个。

## 接入发现与处理

| 检查项 | 发现 | 处理 |
| --- | --- | --- |
| 历史归档范围 | 只修改结束赛季会报缺少2025–2026 | 生成独立合并CSV，原3份归档保持只读 |
| 守门员字段 | 保存页面使用 `gk_clean_sheets`、`gk_shots_on_target_against` | 增加新旧字段名兼容；恢复20队零封率和场均被射正 |
| 赢得点球数 | `pens_won` 在20支球队中全部为空 | 保留缺失，不以点球尝试数、进球数、零或历史中位数替代 |
| 缺失校验 | 跨季总体缺失率10%会掩盖新增整季缺测 | 增加按赛季整列缺失检查，严格模型停止并说明原因 |
| 指标调整 | 需要明确区分调整后的模型 | `model.exclude_variables` 显式剔除同一指标，对全部赛季统一重新拟合 |
| 球员转会 | 榜单存在多队合计 | 排除多队合计条目，保留来源实际分队记录 |

## 两种方案实测

| 项目 | 原指标方案 | 明确调整指标的方案 |
| --- | --- | --- |
| 配置 | `config.strict.json` | `config.reduced.json` |
| 数据 | 10赛季、200行 | 10赛季、200行 |
| 风格指标 | 12项；模型不可用 | 11项；3因子，共同方差63.15% |
| 动作指标 | 8项；模型不可用 | 7项；3主成分，累计解释方差81.40% |
| 聚类 | 随风格模型跳过 | 4类，规模44、63、52、41 |
| 模型缺失填补 | 未建模 | 0单元格 |
| 模型丢弃观测 | 未建模 | 0行 |
| 球员与事件案例 | 可用 | 可用；哈兰德4季进球36、27、22、27 |
| 报告文件校验 | 15份通过 | 28份通过 |
| 运行状态 | `completed_with_limits`，两套模型缺失 | `completed_with_limits`，明确记录指标调整 |

调整方案的模型指标集合已变化，解释率和指数应在对应配置下解释。维持原12/8指标口径时，需要另行补齐2025–2026赛季20支球队的真实赢得点球数。

## 运行与复现

直接使用已准备的真实合并数据，无需联网：

```bash
.venv/bin/python scripts/football_agent.py plan --config data/season-extension-2025-2026/config.reduced.json
.venv/bin/python scripts/football_agent.py run --config data/season-extension-2025-2026/config.reduced.json --output reports/through-2026-new-run
.venv/bin/python scripts/football_agent.py verify reports/through-2026-new-run
```

从既有原始文件重做导入，输出使用新目录：

```bash
.venv/bin/python scripts/extend_archive.py --season 2025-2026 --team-html ../Data/25-26.html --leaderboard-csv ../Data/25-26/top_leaders.csv --output data/new-season-import
```

导入器只处理紧接原范围的完整英超赛季，并检查赛季身份、20队、38场及进失球总数平衡。导入默认保留全部原指标，调整指标需在配置中明确填写。打包产物包含合并CSV和两套配置，可从不同工作目录独立运行。

27项测试覆盖旧9赛季数值基准、真实10赛季接入、完整赛季检查、整季缺失阻断、新旧字段、显式指标调整、来源与产物校验及打包后的独立运行。详细记录见 `season-extension-test-results.txt` 和 `season-2025-2026-results.json`。
