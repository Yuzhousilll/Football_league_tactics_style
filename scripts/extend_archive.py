#!/usr/bin/env python3
"""Append a complete EPL season from saved FBref HTML and leaderboard CSV."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

import pandas as pd

from tactical.config import load_config, public_config, season, STYLE, ACTION
from tactical.data import archive, parse_tables, team_metrics, validate_frame, validate_coverage

ROOT = Path(__file__).resolve().parents[1]
TEAM_ALIASES = {'Newcastle': 'Newcastle United', 'West Ham': 'West Ham United',
                'Nottingham': 'Nottingham Forest', 'Tottenham': 'Tottenham Hotspur'}
PLAYER_METRICS = {'Goals': 'Goals', 'Assists': 'Assists', 'Goals/90': 'Goals_per90',
                  'Assists/90': 'Assists_per90', 'Shots Total/90': '每90min射门数'}


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def extend(base_config, new_season, team_html, leaderboard_csv, output):
    c = load_config(base_config)
    new_season = season(new_season)
    if c['league'] != 'premier-league' or c['source']['mode'] != 'archive':
        raise ValueError('当前导入器仅扩展英超archive配置')
    if int(new_season[:4]) != int(c['season_end'][5:]):
        raise ValueError('新增赛季必须紧接基础配置的结束赛季')
    output = Path(output).resolve()
    if output.exists():
        raise ValueError('导入目标已存在，请使用新目录')
    team_html, leaderboard_csv = Path(team_html).resolve(), Path(leaderboard_csv).resolve()
    tables = parse_tables(team_html.read_text(encoding='utf-8'))
    tables = {k:v for k,v in tables.items() if not (k.startswith('results') and not k.endswith('_overall'))}
    results = [k for k in tables if k.startswith('results')]
    if len(results) != 1 or new_season not in results[0].replace('_', '-'):
        raise ValueError('HTML积分表赛季与请求不一致')
    added = team_metrics(tables)
    if len(added) != 20 or not added.MP.eq(38).all():
        raise ValueError('仅接受20支球队、每队38场的完整英超赛季')
    if added.GF.sum() != added.GA.sum():
        raise ValueError('联赛总进球与总失球不平衡')
    added['Squad'] = added.Squad.replace(TEAM_ALIASES)
    added['league'], added['Season'] = c['league'], new_season
    leader = pd.read_csv(leaderboard_csv)
    if not {'metric','player','squad','value'} <= set(leader):
        raise ValueError('球员榜单需要metric/player/squad/value列')
    if leader.duplicated(['metric','player','squad']).any():
        raise ValueError('球员榜单主键重复')
    leader = leader[leader.metric.isin(PLAYER_METRICS)].dropna(subset=['player','squad','value']).copy()
    combined_team = leader.squad.str.fullmatch(r'\d+ squads?', case=False)
    excluded_transfer_rows = int(combined_team.sum())
    leader = leader.loc[~combined_team].copy()
    leader['metric'] = leader.metric.map(PLAYER_METRICS)
    new_players = leader.pivot(index=['player','squad'],columns='metric',values='value').reset_index()
    new_players = new_players.rename(columns={'player':'Player','squad':'Squad'})
    new_players['Squad'] = new_players.Squad.replace(TEAM_ALIASES)
    new_players['league'], new_players['Season'] = c['league'], new_season
    new_players['data_scope'] = 'leaderboard_only'
    if not set(new_players.Squad) <= set(added.Squad):
        raise ValueError('球员榜单含无法映射至本季球队的分队记录')
    history, players, sources, notes = archive(c)
    history, players = validate_frame(history,c), validate_frame(players,c,True)
    keys = ['league','Season','Squad','MP','GF','points']
    columns = keys + list(dict.fromkeys(STYLE + ACTION))
    teams = pd.concat([history[columns], added[columns]],ignore_index=True)
    players = pd.concat([players,new_players],ignore_index=True)
    next_config = public_config(c)
    next_config.pop('seasons',None)
    next_config['season_end'] = new_season
    expected = {f'{y}-{y+1}':20 for y in range(int(c['season_start'][:4]),int(new_season[:4])+1)}
    next_config['source'] = {'mode':'csv','teams_csv':'teams.csv','players_csv':'players.csv',
                             'metadata_json':'import-manifest.json','expected_teams_per_season':expected}
    missing = {x:int(added[x].isna().sum()) for x in dict.fromkeys(STYLE+ACTION) if added[x].isna().any()}
    source_url = f'https://fbref.com/en/comps/9/{new_season}/{new_season}-Premier-League-Stats'
    notes += [f'新增{new_season}来自本地保存的FBref页面与榜单，20支球队均38场；字段缺失：{missing}。',
              f'球队别名显式映射：{TEAM_ALIASES}。',
              f'新增球员榜单排除{excluded_transfer_rows}条多队合计条目；保留分队记录，不把合计行归给单一球队。']
    input_records = [{k:v for k,v in item.items() if k!='path'} | {'filename':Path(item['path']).name} for item in sources]
    input_records += [{'filename':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
                      'kind':'user_saved_fbref','url':source_url} for p in [team_html,leaderboard_csv]]
    metadata = {'season':new_season,'source_url':source_url,'inputs':input_records,
                'added_team_rows':len(added),'added_player_rows':len(new_players),
                'new_season_missing':missing,'excluded_transfer_metric_rows':excluded_transfer_rows,
                'team_aliases':TEAM_ALIASES,'notes':notes}
    output.parent.mkdir(parents=True,exist_ok=True)
    working = Path(tempfile.mkdtemp(prefix='.football-import-',dir=output.parent))
    try:
        dump(working/'config.strict.json',next_config)
        final_c = load_config(working/'config.strict.json')
        teams,players = validate_frame(teams,final_c), validate_frame(players,final_c,True)
        validate_coverage(teams,players,final_c)
        teams.to_csv(working/'teams.csv',index=False,encoding='utf-8-sig')
        players.to_csv(working/'players.csv',index=False,encoding='utf-8-sig')
        dump(working/'import-manifest.json',metadata)
        working.rename(output)
    except BaseException:
        shutil.rmtree(working)
        raise
    return {'output':str(output),'team_rows':len(teams),'added_team_rows':len(added),
            'new_season_missing':missing,'added_player_rows':len(new_players)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-config',default=str(ROOT/'configs/premier-league.json'))
    parser.add_argument('--season',required=True)
    parser.add_argument('--team-html',required=True)
    parser.add_argument('--leaderboard-csv',required=True)
    parser.add_argument('--output',required=True)
    args = parser.parse_args()
    print(json.dumps(extend(args.base_config,args.season,args.team_html,args.leaderboard_csv,args.output),ensure_ascii=False,indent=2))
