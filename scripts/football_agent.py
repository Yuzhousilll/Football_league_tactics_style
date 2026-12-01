#!/usr/bin/env python3
"""Auditable tool runner for the Codex football analysis agent; no API key needed."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import uuid

from football_report import run
from tactical.config import load_config, public_config, resolve
from tactical.validation import verify_report


def plan(config):
    c = load_config(config)
    source = c['source']
    paths = []
    if source['mode'] == 'archive':
        paths = [resolve(c, source.get('root', '..')) / name for name in
                 ['style_metrics_all.csv', 'all_stats.csv', 'all_top_stats.csv']]
    elif source['mode'] == 'csv':
        paths = [resolve(c, source['teams_csv'])]
        if source.get('players_csv'):
            paths.append(resolve(c, source['players_csv']))
    elif source['mode'] == 'html':
        paths = [resolve(c, source['team_html'][s]) for s in c['seasons']]
    if source['mode'] in {'html', 'online'}:
        paths += [resolve(c, p) for s, p in source.get('player_html', {}).items() if s in c['seasons']]
    if source.get('metadata_json'):
        paths.append(resolve(c,source['metadata_json']))
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise ValueError('缺少输入文件：' + '、'.join(missing))
    return {'config': public_config(c), 'local_inputs': [str(p) for p in paths],
            'network_required': source['mode'] == 'online',
            'steps': ['校验配置和来源', '读取数据并检查覆盖', '风格因子与聚类', '动作PCA',
                      '球员与事件案例', '可选积分扩展', '生成报告', '校验产物并发布'],
            'executor': 'Codex agent + deterministic Python tools'}


def execute(config, output):
    execution_plan = None
    events = []
    try:
        execution_plan = plan(config)
        result = run(config, output, on_event=events.append)
        result['validation'] = verify_report(output)
        if result['validation']['status'] == 'failed':
            raise ValueError('产物校验失败：' + '；'.join(result['validation']['errors']))
        result['status'] = result['validation']['status']
        return result
    except Exception as exc:
        log_dir = Path(output).expanduser().resolve().parent / 'agent-failures'
        log_dir.mkdir(parents=True, exist_ok=True)
        log = log_dir / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8] + '.json')
        log.write_text(json.dumps({'status': 'failed', 'error': str(exc),
                                  'plan': execution_plan, 'events': events}, ensure_ascii=False, indent=2), encoding='utf-8')
        raise ValueError(f'{exc}；失败日志：{log}') from exc


def main():
    parser = argparse.ArgumentParser(description='足球联赛分析 Agent 工具入口')
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ['plan', 'run']:
        sub = commands.add_parser(name)
        sub.add_argument('--config', required=True)
        if name == 'run':
            sub.add_argument('--output', required=True)
    commands.add_parser('verify').add_argument('output')
    args = parser.parse_args()
    try:
        if args.command == 'plan':
            result = plan(args.config)
        elif args.command == 'run':
            result = execute(args.config, args.output)
        else:
            result = verify_report(args.output)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result.get('status') == 'failed' else 0
    except Exception as exc:
        print(json.dumps({'status': 'failed', 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
