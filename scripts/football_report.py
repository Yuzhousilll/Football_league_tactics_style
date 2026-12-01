#!/usr/bin/env python3
"""Run the reusable football report from any working directory."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

os.environ.setdefault('MPLCONFIGDIR',str(Path(tempfile.gettempdir())/'football-report-matplotlib'))
from tactical.config import load_config, public_config, STYLE, ACTION, model_variables
from tactical.data import load_data
from tactical.analysis import style_model, action_model, points_model, player_cases, event_comparison
from tactical.report import build_report
from tactical.validation import verify_report

ROOT=Path(__file__).resolve().parents[1]


def write_json(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')


def run(config, output, on_event=None):
    c=load_config(config)
    target=Path(output).expanduser().resolve()
    if target.exists():
        raise ValueError(f'输出目录已存在，请使用新目录以保留历史报告：{target}')
    target.parent.mkdir(parents=True,exist_ok=True)
    working=Path(tempfile.mkdtemp(prefix='.football-report-',dir=target.parent))
    def event(stage, **details):
        record={'time':datetime.now(timezone.utc).isoformat(),'stage':stage,**details}
        with (working/'agent_trace.jsonl').open('a',encoding='utf-8') as log:
            log.write(json.dumps(record,ensure_ascii=False,allow_nan=False)+'\n')
        if on_event:
            on_event(record)
    try:
        event('configuration',league=c['league'],seasons=c['seasons'],source_mode=c['source']['mode'])
        teams,players,provenance,notes=load_data(c,working)
        event('data',status='ok',team_rows=len(teams),player_rows=len(players))
        for record in provenance:
            source_path=Path(record['path'])
            if source_path.is_relative_to(working):
                record['path']=str(target/source_path.relative_to(working))
        teams.to_csv(working/'teams.csv',index=False,encoding='utf-8-sig')
        players.to_csv(working/'players.csv',index=False,encoding='utf-8-sig')
        summary={}
        summary['style'],styles=style_model(teams,c,working)
        event('style',status=summary['style']['status'])
        summary['action'],actions=action_model(teams,c,working)
        event('action',status=summary['action']['status'])
        summary['players'],cases=player_cases(players,teams,c,working)
        event('players',status=summary['players']['status'])
        summary['event']=event_comparison(teams,c,working)
        event('event',status=summary['event']['status'])
        summary['points']=points_model(teams,c,working) if c['model'].get('points_extension',False) else {'status':'not_requested','reason':'积分回顾扩展未启用'}
        event('points',status=summary['points']['status'])
        methods=json.loads((ROOT/'references'/'method-profile.json').read_text(encoding='utf-8'))
        methods['active_variables']={'style':model_variables(c,STYLE),'action':model_variables(c,ACTION)}
        methods['excluded_variables']=c['model'].get('exclude_variables',[])
        methods['statement']=f'本次使用{len(methods["active_variables"]["style"])}项风格指标和{len(methods["active_variables"]["action"])}项动作指标，按当前样本重新计算。'
        build_report(c,teams,styles,actions,cases,summary,provenance,notes,methods,working)
        event('report',status='ok')
        write_json(working/'analysis.json',summary)
        write_json(working/'config.resolved.json',public_config(c))
        event('ready_for_validation',models={k:v['status'] for k,v in summary.items()})
        manifest={'project':'足球联赛战术分析 Agent','created_at':datetime.now(timezone.utc).isoformat(),
          'source_repository':'https://github.com/Yuzhousilll/Football_league_tactics_style',
          'versions':{p:importlib.metadata.version(p) for p in ['pandas','numpy','scipy','scikit-learn','matplotlib']},
          'inputs':provenance,'methods':methods,
          'runtime':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'scripts'/'football_report.py',ROOT/'scripts'/'football_agent.py',*sorted((ROOT/'scripts'/'tactical').glob('*.py'))]},
          'outputs':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in working.iterdir() if p.is_file()},
          'figures':{str(p.relative_to(working)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (working/'figures').iterdir()}}
        write_json(working/'manifest.json',manifest)
        validation=verify_report(working,check_inputs=False)
        if validation['status']=='failed':
            raise ValueError('报告校验失败：'+'；'.join(validation['errors']))
        event('validated',status=validation['status'])
        write_json(working/'validation.json',validation)
        manifest['outputs']['validation.json']=hashlib.sha256((working/'validation.json').read_bytes()).hexdigest()
        manifest['outputs']['agent_trace.jsonl']=hashlib.sha256((working/'agent_trace.jsonl').read_bytes()).hexdigest()
        write_json(working/'manifest.json',manifest)
        working.rename(target)
    except BaseException:
        shutil.rmtree(working)
        raise
    return {'output':str(target),'team_rows':len(teams),'player_case_rows':len(cases),'models':{k:v['status'] for k,v in summary.items()}}


def main():
    parser=argparse.ArgumentParser(description='英超多赛季数据采集与战术分析（支持切换联赛）')
    parser.add_argument('--config',required=True,help='JSON 参数文件；相对数据路径相对于该配置文件')
    parser.add_argument('--output',required=True,help='新的报告输出目录，不覆盖已有报告')
    args=parser.parse_args()
    try:
        print(json.dumps(run(args.config,args.output),ensure_ascii=False,indent=2))
    except (ValueError,KeyError,OSError) as exc:
        print(f'报告未生成：{exc}',file=sys.stderr)
        return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
