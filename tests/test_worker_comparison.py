"""Offline comparison orchestration. No game cache or performance thresholds."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import config
import gc_probe
from tests.test_parallel_world import sample
from tests.test_static_world import disk_fixture


def trial(workers, wall=10000):
    coverage = dict(gc_probe.WORLD_BASELINE,
                    empty_scenery=10, gil=int(getattr(sys, '_is_gil_enabled', lambda: True)()))
    metrics = dict(wall=wall, terrain=wall * .6, scenery=wall * .3,
                   rss=(300 + workers) << 20, peak=(330 + workers) << 20, private=400 << 20,
                   collections=12, pause=140, longest=26, outstanding=workers * 2)
    for phase in ('terrain', 'scenery'):
        for key in ('busy', 'cpu', 'wait', 'merge', 'publish'):
            metrics[f'{phase}_{key}'] = 50
    return dict(workers=workers, pid=123, coverage=coverage, detail='details', metrics=metrics)


class WorkerComparisonTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(config, 'LOGS_DIR', self.root))
        self.args = ['--cache', str(self.root), '--compare-workers']

    def compare(self, *options, expected=0):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(gc_probe.world_main(self.args + list(options)), expected)
        report, = self.root.glob('gc-world-*.txt')
        self.assertTrue(report.name.startswith('gc-world-compare-'))
        self.assertIn(str(report), output.getvalue())
        return report.read_text(encoding='utf-8'), output.getvalue()

    def test_fresh_interpreters_same_cache_one_report(self):
        references = disk_fixture(self.root, sample())
        launch = subprocess.run
        counts = []

        def fixture_child(command, **kwargs):
            self.assertEqual(command[0], sys.executable)
            self.assertEqual(command[command.index('--cache') + 1], str(self.root))
            counts.append(int(command[command.index('--workers') + 1]))
            script = command.index(str(Path(gc_probe.__file__).resolve()))
            command[script:script+1] = ['-c', f'''
import config, gc_probe
config.GAME_CACHE["referenceHashes"] = {references!r}
raise SystemExit(gc_probe.main())
''']
            return launch(command, **kwargs)

        with (patch('subprocess.run', fixture_child),
              patch.object(gc_probe, 'WORLD_BASELINE', dict(archive5=6, ready_squares=5, world_ready=1))):
            report, output = self.compare()
        self.assertEqual(counts, [0, 1, 2, 4, 6, 8, 12])
        self.assertEqual(report.count('pid='), 7)
        for key in ('walls', 'below_ground', 'decoded_locs', 'masks_sha256', 'water_sha256', 'scenery_sha256'):
            values = [item for item in report.split() if item.startswith(key + '=')]
            self.assertEqual(len(values), 7, key)
            self.assertEqual(len(set(values)), 1, key)
        for field in ('GC generations_', 'terrain coordinator ms', 'scenery coordinator ms',
                      'Exclusive ms', 'retained MiB'):
            self.assertEqual(report.count(field), 7)
        for field in ('busy_pct=', 'cpu_pct='):
            self.assertEqual(report.count(field), 12)
        self.assertIn('Production worker comparison', report)
        for field in ('speedup', 'terrain_s', 'scenery_s', 'private_MiB', 'max_gc_ms',
                      'Median worker utilisation', 'wait_ms', 'merge_ms', 'publish_ms'):
            self.assertIn(field, report)
        self.assertIn('Fastest valid', output)
        self.assertNotIn('coordinator ms', output)

    def test_launchers_import_without_diagnostics(self):
        script = '''
import sys
sys.modules['gc_probe'] = None
import start, main, web.__main__, game_server
'''
        result = subprocess.run([sys.executable, '-c', script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_invalid_control_stops_without_ranking_or_child_reports(self):
        report, output = self.compare(expected=1)  # Real child, empty cache.
        self.assertIn('No ranking', output)
        self.assertIn('FileNotFoundError', report)
        self.assertNotIn('Fastest valid', report)

    def test_coverage_hashes_baseline_and_job_bounds(self):
        control = trial(0)['coverage']
        for key in control:
            with self.subTest(field=key):
                result = trial(2)
                del result['coverage'][key]
                self.assertIn(key, ' '.join(gc_probe.trial_errors(result, 2, control)))
        for key, bad in [('masks_sha256', '1' * 64), ('water_sha256', ''), ('scenery_sha256', 'bad'),
                         ('water_sha256', '1' * 64), ('scenery_sha256', '2' * 64),
                         ('world_ready', 0), ('failed', 1), ('incomplete', 1)]:
            result = trial(0)
            result['coverage'][key] = bad
            self.assertIn(key, ' '.join(gc_probe.trial_errors(result, 0, None)))
        result = trial(4)
        result['metrics']['outstanding'] = 9
        self.assertIn('outstanding', ' '.join(gc_probe.trial_errors(result, 4, control)))

    def test_reverse_rounds_median_invalid_repeat_and_child_failure(self):
        calls = []

        def run(directory, n):
            index = calls.count(n)
            calls.append(n)
            if n == 8 and index == 0:
                raise RuntimeError('child crashed')
            wall = {0: [28000, 30000, 61000], 4: [9900, 10000, 40000]}.get(n, [12000] * 3)
            result = trial(n, 1000 if n == 12 else wall[index])
            if n == 12 and index == 1:
                result['coverage'].update(water_sha256='f' * 64, empty_scenery=11)
            return result

        with patch.object(gc_probe, 'run_trial', run):
            report, output = self.compare('--repeat', '3', expected=1)
        order = list(gc_probe.WORKER_COUNTS)
        self.assertEqual(calls, order + order[::-1] + order)
        self.assertIn('empty_scenery expected 10, got 11', report)
        self.assertIn('water_sha256 expected ' + gc_probe.WORLD_BASELINE['water_sha256'] + ', got ' + 'f' * 64, report)
        self.assertIn('child crashed', report)
        self.assertIn('Excluded workers (invalid or incomplete): 8, 12', output)
        self.assertIn('Fastest valid: workers=4, 10.000 s, 3.00x sequential', output)
        table = report.split('max_gc_ms jobs\n')[1].split('\n\n')[0]
        self.assertEqual([int(line.split()[0]) for line in table.splitlines()], [4, 1, 2, 6, 0])
        self.assertIn('304.00 (+4.00) MiB', output)
        self.assertIn('4->6 -1.000 slower', output)

    def test_repeated_control_disagreement_withholds_ranking(self):
        runs = [trial(n) for n in (*gc_probe.WORKER_COUNTS, *reversed(gc_probe.WORKER_COUNTS))]
        runs[-1]['coverage']['scenery_sha256'] = 'c' * 64
        with patch.object(gc_probe, 'run_trial', side_effect=runs):
            report, output = self.compare('--repeat', '2', expected=1)
        self.assertIn('scenery_sha256 expected', report)
        self.assertIn('No ranking', output)
        self.assertNotIn('Fastest valid', output)

    def test_interruption_retains_a_single_partial_report(self):
        with (patch.object(gc_probe, 'run_trial', side_effect=[trial(0), KeyboardInterrupt]),
              redirect_stderr(StringIO())):
            report, output = self.compare(expected=130)
        self.assertIn('PASS 10.000 s', report)
        self.assertIn('ABORTED KeyboardInterrupt', report)
        self.assertNotIn('Fastest valid', output)

    def test_options_are_separate_from_individual_runs(self):
        for args in (self.args + ['--workers', '0'], self.args + ['--collision-runs', '2'],
                     self.args + ['--repeat', '0'], self.args[:-1] + ['--repeat', '1']):
            with self.subTest(args=args), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                gc_probe.world_main(args)
        self.assertFalse(list(self.root.iterdir()))
