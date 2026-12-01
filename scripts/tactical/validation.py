"""Validate published artifacts independently of the analysis execution."""
import hashlib
import json
from pathlib import Path

import pandas as pd

REQUIRED = ['report.html', 'report.md', 'analysis.json', 'config.resolved.json',
            'teams.csv', 'players.csv', 'agent_trace.jsonl']
MODEL_FILES = {
    'style': ['factor_loadings.csv', 'factor_scores.csv', 'factor_trends.csv'],
    'action': ['action_loadings.csv', 'action_scores.csv'],
    'players': ['player_cases.csv'],
    'event': ['event_comparison.csv'],
    'points': ['points_importance.csv', 'points_holdout.csv'],
}


def verify_report(output, check_inputs=True):
    root = Path(output).resolve()
    errors, warnings = [], []
    try:
        manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
        config = json.loads((root / 'config.resolved.json').read_text(encoding='utf-8'))
        analysis = json.loads((root / 'analysis.json').read_text(encoding='utf-8'))
        hashes = {**manifest['outputs'], **manifest['figures']}
        for name in REQUIRED:
            if name not in hashes:
                errors.append(f'校验清单缺少必要产物：{name}')
        for name, expected in hashes.items():
            path = (root / name).resolve()
            if not path.is_relative_to(root):
                errors.append(f'产物路径超出报告目录：{name}')
            elif not path.is_file():
                errors.append(f'产物缺失：{name}')
            elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                errors.append(f'产物校验失败：{name}')
        for key, names in MODEL_FILES.items():
            state = analysis[key]['status']
            allowed = {'ok', 'unavailable'} | ({'not_requested'} if key in {'players', 'event', 'points'} else set())
            if state not in allowed:
                errors.append(f'未知模型状态：{key}={state}')
            if state == 'ok':
                if analysis[key].get('excluded_variables'):
                    warnings.append(f'{key} 显式剔除指标：'+', '.join(analysis[key]['excluded_variables']))
                for name in names:
                    if name not in hashes or not (root / name).is_file():
                        errors.append(f'{key} 声称可用但缺少产物：{name}')
            elif state == 'unavailable':
                warnings.append(f'{key}：{analysis[key].get("reason", "数据不足")}')
        clustering = analysis['style'].get('clustering', {})
        if clustering.get('status') == 'ok':
            for name in ['cluster_centers.csv', 'cluster_shares.csv']:
                if name not in hashes or not (root / name).is_file():
                    errors.append(f'聚类声称可用但缺少产物：{name}')
        elif clustering.get('status') == 'unavailable':
            warnings.append('聚类：' + clustering['reason'])
        teams = pd.read_csv(root / 'teams.csv')
        keys = ['league', 'Season', 'Squad']
        if teams.empty or teams[keys].isna().any().any() or teams.duplicated(keys).any():
            errors.append('球队数据为空、主键缺失或重复')
        if set(teams.league) != {config['league']}:
            errors.append('球队数据联赛与配置不一致')
        if set(teams.Season) != set(config['seasons']):
            errors.append('球队赛季覆盖与配置不一致')
        for s, expected in config['source'].get('expected_teams_per_season', {}).items():
            if s in config['seasons'] and int((teams.Season == s).sum()) != expected:
                errors.append(f'{s} 球队数量与完整性要求不一致')
        for key, filename in [('style', 'factor_scores.csv'), ('action', 'action_scores.csv')]:
            if analysis[key]['status'] == 'ok' and (root / filename).is_file():
                scores = pd.read_csv(root / filename)
                if len(scores) != analysis[key]['n'] or scores.duplicated(keys).any():
                    errors.append(f'{key} 得分行数或主键不一致')
        if check_inputs:
            for record in manifest['inputs']:
                path = Path(record['path'])
                if not path.is_file():
                    warnings.append(f'原始输入当前不可访问：{path.name}；已核对归档产物')
                elif hashlib.sha256(path.read_bytes()).hexdigest() != record['sha256']:
                    errors.append(f'原始输入已变化：{path.name}')
        return {'status': 'failed' if errors else ('completed_with_limits' if warnings else 'ok'),
                'errors': errors, 'warnings': warnings, 'checked_files': len(hashes),
                'team_rows': len(teams), 'seasons': len(config['seasons']),
                'models': {key: value['status'] for key, value in analysis.items()}}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {'status': 'failed', 'errors': [*errors, f'无法完成校验：{exc}'], 'warnings': warnings}
