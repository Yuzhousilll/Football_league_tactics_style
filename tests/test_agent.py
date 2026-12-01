import hashlib
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'tools'))
from football_agent import execute, plan
from tactical.validation import verify_report
from package_skill import package


class Agent(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def config(self, **changes):
        c = json.loads((ROOT / 'configs/premier-league.json').read_text())
        c['source']['root'] = str(ROOT)
        c.update(changes)
        path = self.base / 'config.json'
        path.write_text(json.dumps(c), encoding='utf-8')
        return path

    def test_plan_is_offline_and_has_no_report_side_effects(self):
        result = plan(self.config())
        self.assertFalse(result['network_required'])
        self.assertEqual(len(result['config']['seasons']), 9)
        self.assertEqual(len(result['local_inputs']), 3)
        self.assertEqual(list(self.base.iterdir()), [self.base / 'config.json'])

    def test_missing_source_stops_before_execution(self):
        with self.assertRaisesRegex(ValueError, '缺少输入'):
            plan(self.config(source={'mode': 'csv', 'teams_csv': 'absent.csv'}))

    def test_real_agent_validates_and_detects_tampering(self):
        inputs = [ROOT / name for name in ['all_stats.csv', 'all_top_stats.csv', 'style_metrics_all.csv']]
        before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs]
        output = self.base / 'report'
        result = execute(self.config(), output)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['validation']['team_rows'], 180)
        stages = [json.loads(line)['stage'] for line in (output / 'agent_trace.jsonl').read_text().splitlines()]
        self.assertEqual(stages[0], 'configuration')
        self.assertEqual(stages[-1], 'validated')
        manifest = json.loads((output / 'manifest.json').read_text())
        self.assertNotIn('thesis', manifest)
        self.assertEqual(manifest['methods']['version'], '1.0')
        self.assertIn('Football_league_tactics_style', manifest['source_repository'])
        self.assertNotIn('论文', (output / 'report.md').read_text())
        self.assertEqual(before, [hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs])
        (output / 'action_scores.csv').write_text('tampered', encoding='utf-8')
        verification = verify_report(output)
        self.assertEqual(verification['status'], 'failed')
        self.assertTrue(any('action_scores.csv' in e for e in verification['errors']))

    def test_one_season_delivers_explicit_model_limits(self):
        config = self.config(season_start='2024-2025', season_end='2024-2025', event=None)
        output = self.base / 'short'
        result = execute(config, output)
        self.assertEqual(result['status'], 'completed_with_limits')
        self.assertEqual(result['models']['style'], 'unavailable')
        self.assertEqual(result['models']['action'], 'unavailable')
        self.assertFalse((output / 'factor_scores.csv').exists())
        self.assertTrue((output / 'report.html').is_file())
        self.assertEqual(verify_report(output)['errors'], [])

    def test_failure_preserves_trace_and_leaves_no_partial_report(self):
        config = self.config(players=['Unknown Player'], event=None)
        output = self.base / 'bad'
        with self.assertRaisesRegex(ValueError, '失败日志'):
            execute(config, output)
        self.assertFalse(output.exists())
        self.assertFalse(list(self.base.glob('.football-report-*')))
        logs = list((self.base / 'agent-failures').glob('*.json'))
        self.assertEqual(len(logs), 1)
        failure = json.loads(logs[0].read_text())
        self.assertEqual(failure['status'], 'failed')
        self.assertEqual(failure['events'][0]['stage'], 'configuration')

    def test_package_runs_from_another_directory(self):
        target, archive = package(self.base / 'package')
        self.assertTrue(Path(archive).is_file())
        self.assertFalse((target / 'scripts/import_thesis.py').exists())
        self.assertFalse((target / 'references/thesis-profile.json').exists())
        self.assertTrue((target / 'scripts/football_agent.py').is_file())
        process = subprocess.run([sys.executable, str(target / 'scripts/football_agent.py'), 'run',
                                  '--config', str(target / 'configs/premier-league.json'),
                                  '--output', str(self.base / 'packaged-report')],
                                 cwd=self.base, capture_output=True, text=True, check=True)
        result = json.loads(process.stdout)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['team_rows'], 180)
        expanded = subprocess.run([sys.executable, str(target / 'scripts/football_agent.py'), 'run',
                                  '--config', str(target / 'data/season-extension-2025-2026/config.reduced.json'),
                                  '--output', str(self.base / 'packaged-2026-report')],
                                 cwd=self.base, capture_output=True, text=True, check=True)
        expanded_result = json.loads(expanded.stdout)
        self.assertEqual(expanded_result['team_rows'], 200)
        self.assertEqual(expanded_result['models']['style'], 'ok')
        self.assertEqual(expanded_result['status'], 'completed_with_limits')


if __name__ == '__main__':
    unittest.main()
