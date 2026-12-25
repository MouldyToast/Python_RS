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


EXPERIMENTS = ('tools.terrain_stage6', 'tools.scenery_stage7a',
               'tools.merge_candidates', 'tools.decoding_candidates')


def trial(workers, wall=10000):
    coverage = dict(gc_probe.WORLD_BASELINE,
                    empty_scenery=10, gil=int(getattr(sys, '_is_gil_enabled', lambda: True)()))
    metrics = dict(wall=wall, terrain=wall * .6, scenery=wall * .3, decode=10, apply=5,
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

    def fixture_comparison(self):
        references = disk_fixture(self.root, sample())
        launch = subprocess.run
        counts = []

        def fixture_child(command, **kwargs):
            self.assertEqual(command[0], sys.executable)
            self.assertEqual(command[command.index('--cache') + 1], str(self.root))
            counts.append(int(command[command.index('--workers') + 1]))
            # The production sweep must still work after the experiments are removed.
            blocked = ()
            if '--compare-workers' in self.args:
                self.assertEqual(command[command.index('--_trial') + 1], 'standard')
                blocked = EXPERIMENTS
            script = command.index(str(Path(gc_probe.__file__).resolve()))
            command[script:script+1] = ['-c', f'''
import sys
sys.modules.update(dict.fromkeys({blocked!r}))
import config, gc_probe
config.GAME_CACHE["referenceHashes"] = {references!r}
raise SystemExit(gc_probe.main())
''']
            return launch(command, **kwargs)

        with (patch('subprocess.run', fixture_child),
              patch.object(gc_probe, 'WORLD_BASELINE', dict(archive5=6, ready_squares=5, world_ready=1))):
            report, output = self.compare()
        return counts, report, output

    def test_launchers_import_without_diagnostics(self):
        script = f'''
import sys
sys.modules.update(dict.fromkeys({EXPERIMENTS + ('gc_probe',)!r}))
import main, web.__main__, game_server
'''
        result = subprocess.run([sys.executable, '-c', script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_fresh_interpreters_same_cache_one_report(self):
        counts, report, output = self.fixture_comparison()
        self.assertEqual(counts, [0, 1, 2, 4, 6, 8, 12])
        self.assertEqual(report.count('pid='), 7)
        for field in ('scenery_sha256=', 'water_sha256=', 'masks_sha256=', 'GC generations_',
                      'terrain coordinator ms', 'scenery coordinator ms', 'retained MiB'):
            self.assertEqual(report.count(field), 7)
        for field in ('busy_pct=', 'cpu_pct='):
            self.assertEqual(report.count(field), 12)
        self.assertIn('Stage 7E production worker comparison', report)
        for field in ('speedup', 'terrain_s', 'scenery_s', 'private_MiB', 'max_gc_ms',
                      'Median worker utilisation', 'wait_ms', 'merge_ms', 'publish_ms'):
            self.assertIn(field, report)
        self.assertIn('Fastest valid', output)
        self.assertNotIn('coordinator ms', output)

    def test_terrain_comparison_real_children_share_control_and_report(self):
        self.args[-1] = '--compare-terrain'
        counts, report, output = self.fixture_comparison()
        self.assertEqual(counts, [0] * 4 + [4] * 4)
        self.assertEqual(report.count('pid='), 8)
        self.assertIn('decode_ms  apply_ms', report)
        self.assertIn('Stage 7A medians', output)
        for n in (0, 4):
            for name in ('stage6', 'decode', 'apply', 'both'):
                self.assertEqual(report.count(f'workers={n} variant={name}'), 1)
        for key in ('masks_sha256', 'water_sha256', 'scenery_sha256'):
            values = [item for item in report.split() if item.startswith(key + '=')]
            self.assertEqual(len(values), 8)
            self.assertEqual(len(set(values)), 1)

    def test_scenery_runs_ten_real_children_and_reports_each_phase(self):
        self.args[-1] = '--compare-scenery'
        counts, report, output = self.fixture_comparison()
        self.assertEqual(counts, [0] * 5 + [4] * 5)
        self.assertIn('Stage 7B medians versus Stage 7A', output)
        self.assertEqual(report.count('pid='), 10)
        accepted = [line for line in report.splitlines() if line.startswith('PASS ') and line.endswith(' s')]
        self.assertEqual(len(accepted), 10)
        self.assertIn('summed exclusive scenery ms', report)
        self.assertIn('private_MiB', report)
        self.assertIn('busy_%   cpu_%', report)
        self.assertIn('merge_ms  publish_ms', report)
        for n in (0, 4):
            for name in ('stage7a', 'definitions', 'collision', 'index', 'combined'):
                self.assertEqual(report.count(f'workers={n} variant={name}'), 1)
        for key in ('masks_sha256', 'water_sha256', 'scenery_sha256'):
            values = [item for item in report.split() if item.startswith(key + '=')]
            self.assertEqual(len(values), 10)
            self.assertEqual(len(set(values)), 1)

    def test_decoding_children_share_insertion_counts_and_only_split_materialised_work(self):
        self.args[-1] = '--compare-decoding'
        counts, report, output = self.fixture_comparison()
        self.assertEqual(counts, [0] * 5 + [4] * 5)
        self.assertEqual(report.count('pid='), 10)
        self.assertEqual(report.count('decode_and_apply='), 4)
        self.assertEqual(output.count('Fastest valid:'), 2)
        self.assertIn('Stage 7D medians versus Stage 7C', report)
        self.assertTrue(next(self.root.glob('gc-world-*.txt')).name.startswith('gc-world-compare-decoding-'))
        for field in ('walls', 'below_ground', 'decoded_locs', 'masks_sha256', 'water_sha256', 'scenery_sha256'):
            values = [item for item in report.split() if item.startswith(field + '=')]
            self.assertEqual(len(values), 10)
            self.assertEqual(len(set(values)), 1)
        table = report.split('max_gc_ms jobs\n')[1].split('Median worker utilisation')[0]
        rows = [line.split() for line in table.splitlines() if line.strip() and line.split()[0] in ('0', '4')]
        self.assertEqual(len(rows), 10)
        for row in rows:
            self.assertEqual(row[6:8] == ['-', '-'], row[1] in ('streamed', 'fused'))
            self.assertGreater(float(row[8]), 0)
        for key in ('merge_ms', 'publish_ms', 'wait_ms', 'private_MiB', 'max_gc_ms', 'busy_%', 'cpu_%'):
            self.assertIn(key, report)

    def test_decoding_reverses_repeats_and_excludes_one_bad_wall_count(self):
        self.args[-1] = '--compare-decoding'
        calls = []

        def run(directory, n, variant):
            index = calls.count((n, variant))
            calls.append((n, variant))
            wall = 20000 if n == 0 else 8000
            if variant == 'fused':
                wall -= 400 if n == 0 else 200
            result = trial(n, wall)
            if index and variant == 'fused' and n == 4:
                result['coverage']['walls'] -= 1
            return result

        with patch.object(gc_probe, 'run_trial', run):
            report, output = self.compare('--repeat', '2', expected=1)
        self.assertEqual(calls[10:], calls[:10][::-1])
        self.assertIn('walls expected 833473, got 833472', report)
        self.assertIn('workers=4 fused excluded', output)
        self.assertIn('Fastest valid: workers=0 fused, 19.600 s, saved +0.400 s world', output)
        self.assertIn('Fastest valid: workers=4 stage7c, 8.000 s', output)

    def test_merge_comparison_fresh_children_plus_one_structural_pass(self):
        self.args[-1] = '--compare-merge'
        counts, report, output = self.fixture_comparison()
        cases = len(gc_probe.MERGE_VARIANTS)
        self.assertEqual(counts, [0] * cases + [4] * cases + [4])
        self.assertEqual(report.count('pid='), cases * 2 + 1)
        timed, structure = report.split('Stage 7B structural counts')
        for field in ('terrain_merge_ms', 'scenery_merge_ms', 'combined_merge_ms', 'merge_saved_ms',
                      'private_MiB', 'publish_ms', 'wait_ms', 'pause_ms', 'busy_%', 'cpu_%'):
            self.assertIn(field, timed)
        for key in ('masks_sha256', 'water_sha256', 'scenery_sha256'):
            values = [item for item in timed.split() if item.startswith(key + '=')]
            self.assertEqual(len(values), cases * 2)
            self.assertEqual(len(set(values)), 1)
        self.assertNotIn('overlapping=', timed)
        self.assertIn('terrain batches=5 disjoint_batches=5 transferred=4', structure)
        self.assertIn('scenery overlap slots=192 both_zero=184', structure)
        self.assertIn('changed=5 redundant=187 redundant_nonzero=0', structure)
        self.assertNotIn('wall_ms=', structure)
        self.assertEqual(output.count('Fastest valid:'), 2)
        self.assertTrue(next(self.root.glob('gc-world-*.txt')).name.startswith('gc-world-compare-merge-'))

    def test_merge_repeats_rank_world_over_merge_and_exclude_invalid_repeats(self):
        self.args[-1] = '--compare-merge'
        calls = []

        def run(directory, n, variant):
            r = calls.count((n, variant))
            calls.append((n, variant))
            result = trial(n, 10000 if n == 0 else 7000)
            m = result['metrics']
            if variant == 'packed':
                m['wall'] -= 200
                # Median of sums is 60, sum of medians is 100.
                m['terrain_merge'], m['scenery_merge'] = [(10, 50), (50, 10), (60, 60)][r]
                m['private'] += 1024 ** 2
            elif variant == 'skip_zero':
                m.update(terrain_merge=1, scenery_merge=1)
                m['wall'] += 100
            elif variant == 'merge_all':
                m['wall'] -= 400
                if n == 4 and r == 1:
                    result['coverage']['masks_sha256'] = '1' * 64
            return result

        with patch.object(gc_probe, 'run_trial', run):
            report, output = self.compare('--repeat', '3', expected=1)
        order = [(n, v) for n in (0, 4) for v in gc_probe.MERGE_VARIANTS]
        self.assertEqual(calls, order + order[::-1] + order + [(4, 'structure')])
        self.assertIn('workers=4 merge_all excluded', output)
        self.assertIn('masks_sha256 expected', report)
        self.assertIn('Fastest valid: workers=0 merge_all, 9.600 s, saved +0.400 s world', output)
        self.assertIn('Fastest valid: workers=4 packed, 6.800 s, saved +0.200 s world, +40.000 ms merge', output)
        self.assertIn('private 401.00 (+1.00) MiB', output)
        self.assertIn('skip_zero faster merge but slower world', output)

    def test_bad_merge_control_and_structural_hash_are_reported(self):
        self.args[-1] = '--compare-merge'

        def run(directory, n, variant):
            result = trial(n)
            if n == 4 and variant in ('stage7b', 'structure'):
                result['coverage']['water_sha256'] = '2' * 64
            return result

        with patch.object(gc_probe, 'run_trial', run):
            report, output = self.compare(expected=1)
        self.assertIn('workers=4 no comparison', output)
        self.assertNotIn('Fastest valid: workers=4', output)
        self.assertIn('Fastest valid: workers=0', output)
        self.assertEqual(report.count('INVALID - water_sha256 expected'), 2)

    def test_scenery_repeats_compare_matched_controls_and_drop_bad_counts(self):
        self.args[-1] = '--compare-scenery'
        calls = []

        def run(directory, n, variant):
            calls.append((n, variant))
            result = trial(n, (30000 if n == 0 else 15000) - (0 if variant == 'stage7a' else 2000))
            if n == 4 and variant == 'index' and len(calls) > 10:
                result['coverage']['repeated_wall_keys'] -= 1
            return result

        with patch.object(gc_probe, 'run_trial', run):
            report, output = self.compare('--repeat', '2', expected=1)
        self.assertEqual(calls[10:], calls[:10][::-1])
        self.assertIn('repeated_wall_keys expected 197, got 196', report)
        self.assertIn('workers=4 index excluded', report)
        self.assertEqual(output.count('saved +2.000 s world, +0.600 s scenery'), 7)

    def test_terrain_savings_use_matching_workers_and_exclude_failed_repeats(self):
        self.args[-1] = '--compare-terrain'
        calls = []

        def run(directory, n, variant):
            calls.append((n, variant))
            result = trial(n, (30000 if n == 0 else 15000) - (0 if variant == 'stage6' else 2000))
            if n == 4 and variant == 'apply' and len(calls) > 8:
                result['coverage']['scenery_sha256'] = '1' * 64
            return result

        with patch.object(gc_probe, 'run_trial', run):
            report, output = self.compare('--repeat', '2', expected=1)
        self.assertEqual(calls[8:], calls[:8][::-1])
        self.assertIn('workers=4 apply excluded', report)
        self.assertIn('scenery_sha256 expected', report)
        self.assertEqual(output.count('saved +2.000 s world, +1.200 s terrain'), 5)

    def test_terrain_failure_of_four_worker_control_blocks_its_comparisons(self):
        self.args[-1] = '--compare-terrain'
        cases = [trial(n) for n in (0, 4) for _ in range(4)]
        cases[4]['coverage']['water_sha256'] = '0' * 64
        with patch.object(gc_probe, 'run_trial', side_effect=cases):
            report, output = self.compare(expected=1)
        self.assertIn('workers=4 no comparison', report)
        self.assertEqual(output.count('saved +0.000 s world'), 3)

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

        def run(directory, n, variant):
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
        for args in (self.args + ['--compare-decoding'],
                     self.args + ['--compare-merge'], self.args + ['--compare-terrain'], self.args + ['--compare-scenery'],
                     self.args + ['--workers', '0'], self.args + ['--collision-runs', '2'],
                     self.args + ['--repeat', '0'], self.args[:-1] + ['--repeat', '1']):
            with self.subTest(args=args), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                gc_probe.world_main(args)
        self.assertFalse(list(self.root.iterdir()))
