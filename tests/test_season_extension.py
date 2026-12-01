import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from football_agent import execute
from tactical.analysis import style_model, action_model
from tactical.config import load_config
from tactical.data import archive, team_metrics
from tactical.validation import verify_report
from extend_archive import extend

SEASON_DATA=ROOT/'data/season-extension-2025-2026'


class SeasonExtension(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out=Path(self.temp.name)

    def test_current_and_legacy_keeper_field_names(self):
        result=pd.DataFrame({'team':['A'],'games':['38'],'goals_for':['70'],'goals_against':['30'],'points':['80']})
        for cs,sota in [('gk_clean_sheets','gk_shots_on_target_against'),('clean_sheets','shots_on_target_against')]:
            frame=team_metrics({'results_overall':result,'stats_squads_keeper_for':
                pd.DataFrame({'team':['A'],cs:['19'],sota:['114']})})
            self.assertEqual(frame.clean_sheet_pct.iloc[0],.5)
            self.assertEqual(frame.shots_on_target_against_per_match.iloc[0],3)

    def test_whole_season_gap_cannot_be_hidden_by_global_threshold(self):
        c=load_config(ROOT/'configs/premier-league.json')
        teams,_,_,_=archive(c)
        teams.loc[teams.Season=='2024-2025','penalties_won_per_match']=np.nan
        self.assertLess(teams.penalties_won_per_match.isna().mean(),c['model']['missing_threshold'])
        status,scores=style_model(teams,c,self.out)
        self.assertEqual(status['status'],'unavailable')
        self.assertIn('整季',status['reason'])
        self.assertIsNone(scores)

    def test_real_new_season_coverage_and_strict_model_limit(self):
        c=load_config(SEASON_DATA/'config.strict.json')
        teams=pd.read_csv(SEASON_DATA/'teams.csv')
        added=teams[teams.Season=='2025-2026']
        self.assertEqual(len(added),20)
        self.assertTrue(added.MP.eq(38).all())
        self.assertEqual(added.set_index('Squad').loc['Arsenal','points'],85)
        self.assertEqual(added.set_index('Squad').loc['Manchester City','GF'],77)
        self.assertFalse(added[['clean_sheet_pct','shots_on_target_against_per_match']].isna().any().any())
        self.assertTrue(added.penalties_won_per_match.isna().all())
        for model in [style_model,action_model]:
            status,scores=model(teams,c,self.out)
            self.assertEqual(status['status'],'unavailable')
            self.assertIn('2025-2026',status['reason'])
            self.assertIsNone(scores)

    def test_explicit_reduced_model_recomputes_all_200_rows(self):
        result=execute(SEASON_DATA/'config.reduced.json',self.out/'report')
        self.assertEqual(result['team_rows'],200)
        self.assertEqual(result['player_case_rows'],4)
        self.assertEqual(result['status'],'completed_with_limits')
        self.assertEqual(result['models']['style'],'ok')
        self.assertEqual(result['models']['action'],'ok')
        analysis=json.loads((self.out/'report/analysis.json').read_text())
        self.assertEqual(len(analysis['style']['variables']),11)
        self.assertEqual(len(analysis['action']['variables']),7)
        self.assertEqual(analysis['style']['imputed_cells'],0)
        self.assertEqual(analysis['action']['imputed_cells'],0)
        self.assertEqual(analysis['style']['n'],200)
        self.assertEqual(analysis['action']['n'],200)
        players=pd.read_csv(self.out/'report/player_cases.csv')
        self.assertEqual(players.Goals.tolist(),[36,27,22,27])
        manifest=json.loads((self.out/'report/manifest.json').read_text())
        self.assertTrue(any(x['kind']=='import_metadata' for x in manifest['inputs']))
        self.assertEqual(verify_report(self.out/'report')['errors'],[])
        self.assertIn('风格模型使用11项指标',(self.out/'report/report.md').read_text())

    def test_unknown_or_excessive_variable_exclusions_rejected(self):
        for excluded in [['PKatt'],['penalties_won_per_match']*2]:
            c=json.loads((ROOT/'configs/premier-league.json').read_text())
            c['model']['exclude_variables']=excluded
            path=self.out/'bad.json';path.write_text(json.dumps(c))
            with self.assertRaisesRegex(ValueError,'exclude_variables'):
                load_config(path)

    def test_partial_season_and_mismatched_season_are_rejected(self):
        for source_season,matches,reason in [('2025-2026',37,'完整英超'),('2024-2025',38,'赛季与请求不一致')]:
            rows=''.join(f'<tr><th data-stat="team">Fixture {i}</th><td data-stat="games">{matches}</td>'
                         '<td data-stat="goals_for">10</td><td data-stat="goals_against">10</td></tr>' for i in range(20))
            page=self.out/'fixture.html'
            page.write_text(f'<table id="results{source_season}91_overall"><tbody>{rows}</tbody></table>')
            with self.assertRaisesRegex(ValueError,reason):
                extend(ROOT/'configs/premier-league.json','2025-2026',page,self.out/'unused.csv',self.out/'bad-import')
            self.assertFalse((self.out/'bad-import').exists())


if __name__=='__main__':
    unittest.main()
