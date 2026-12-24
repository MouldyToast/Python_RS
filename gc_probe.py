"""Run Python_RS normally with a compact cyclic GC and game tick report.

    python gc_probe.py main --cache cache --revision 243
    python gc_probe.py web --cache cache

All arguments after main/web go to that launcher. Stop with Ctrl+C. Share
only the timestamped gc-*.txt file under rsprox-py/logs. No GC tuning.
"""
from collections import Counter
from datetime import datetime
import gc
from math import ceil
import os
from pathlib import Path
from queue import SimpleQueue
import sys
from time import monotonic


class Metric:
    """Nearest-rank percentiles in 0.1 ms bins, with an exact maximum."""
    def __init__(self):
        self.bins = Counter()
        self.peak = self.total = 0.0
        self.n = 0

    def add(self, value):
        self.bins[min(round(value * 10), 10001)] += 1
        self.peak = max(self.peak, value)
        self.total += value
        self.n += 1

    def percentile(self, p):
        left = ceil(self.n * p / 100)
        for bucket in sorted(self.bins):
            left -= self.bins[bucket]
            if left <= 0:
                return '>1000' if bucket == 10001 else f'{bucket / 10:.1f}'
        return '-'

    def summary(self):
        if not self.n:
            return '-'
        return '/'.join([self.percentile(p) for p in (50, 95, 99)] + [f'{self.peak:.2f}'])


class Probe:
    def __init__(self, mode, path):
        self.mode, self.path = mode, path
        self.events = SimpleQueue()
        self.origin = self.previous = self.gc_start = None
        self.interval, self.work, self.pause = Metric(), Metric(), Metric()
        self.with_gc, self.without_gc = Metric(), Metric()
        self.generations, self.sites = Counter(), Counter()
        self.reclaimed = self.uncollectable = self.long_gc = 0
        self.slow = self.slow_gc = self.late = self.late_gc = 0
        self.in_work = 0.0
        self.worst, self.longest, self.delays = [], [], []
        self.pending = None
        self.next_save = 0
        self.elapsed = 0

    def collect(self, phase, info):
        stamp = monotonic()
        if phase == 'start':
            self.gc_start = stamp
            return
        if self.gc_start is None:
            return
        try:
            frame = sys._getframe(1).f_code
            site = os.path.basename(frame.co_filename)[:40] + '.' + frame.co_name[:40]
        except ValueError:
            site = 'unknown'
        self.events.put((self.gc_start, stamp, info['generation'], info['collected'],
                         info['uncollectable'], site))
        self.gc_start = None

    def record(self, start, end, tick):
        if self.origin is None:
            self.origin = start
        self.elapsed = end - self.origin
        self.thresholds = gc.get_threshold()
        self.enabled = gc.isenabled()
        work = (end - start) * 1000
        gap_gc = work_gc = 0.0
        while not self.events.empty():
            a, b, gen, collected, bad, site = self.events.get()
            duration = (b - a) * 1000
            self.pause.add(duration)
            self.generations[gen] += 1
            self.sites[site] += 1
            self.reclaimed += collected
            self.uncollectable += bad
            self.long_gc += duration >= 10
            work_gc += max(0, min(end, b) - max(start, a)) * 1000
            gap_gc += max(0, min(start, b) - max(self.origin, a)) * 1000
            self.longest = sorted(self.longest + [(duration, a-self.origin, gen, site)],
                                  reverse=True)[:3]
        self.work.add(work)
        self.in_work += work_gc
        (self.with_gc if work_gc else self.without_gc).add(work)
        self.slow += work >= 50
        self.slow_gc += work >= 50 and work_gc > 0
        interval = 0 if self.previous is None else (start - self.previous) * 1000
        if self.previous is not None:
            self.interval.add(interval)
            self.late += interval >= 625
            # A start-to-start interval contains the previous cycle plus its idle gap.
            overlap = gap_gc + self.prev_gc
            self.late_gc += interval >= 625 and overlap > 0
            if interval >= 625:
                delay = (interval, tick, start - self.origin, overlap)
                self.delays = sorted(self.delays + [delay], reverse=True)[:3]
        self.previous, self.prev_gc = start, work_gc
        self.worst = sorted(self.worst + [(work, tick, start-self.origin, work_gc)],
                            reverse=True)[:5]

    def report(self, state):
        gil = getattr(sys, '_is_gil_enabled', lambda: True)()
        lines = [
            f'Python_RS GC v1 {self.mode} {sys.platform} {sys.version.split()[0]} '
            f'GIL={int(gil)} enabled={int(self.enabled)} thresholds={self.thresholds}',
            f'{state} seconds={self.elapsed:.1f} ticks={self.work.n} target=600ms '
            'times_ms=p50/p95/p99/max',
            f'interval={self.interval.summary()} work={self.work.summary()}',
            f'work_with_GC({self.with_gc.n})={self.with_gc.summary()} '
            f'without_GC({self.without_gc.n})={self.without_gc.summary()}',
            f'work>=50ms={self.slow} overlapping_GC={self.slow_gc} '
            f'interval>=625ms={self.late} overlapping_GC={self.late_gc}',
            f'GC generations_0/1/2={"/".join(str(self.generations[g]) for g in range(3))} '
            f'pause={self.pause.summary()} >=10ms={self.long_gc} '
            f'total_ms={self.pause.total:.2f} during_work_ms={self.in_work:.2f} '
            f'collected={self.reclaimed} uncollectable={self.uncollectable}',
            'GC trigger counts ' + (', '.join(f'{k}={v}' for k,v in self.sites.most_common(5)) or '-'),
            'Largest GC (elapsed_s gen ms trigger)',
            *(f'{t:.1f} {g} {d:.3f} {site}' for d,t,g,site in self.longest),
            'Longest cycles (elapsed_s tick work_ms GC_overlap_ms)',
            *(f'{t:.1f} {i} {w:.2f} {g:.2f}' for w,i,t,g in self.worst),
        ]
        if self.delays:
            lines.append('Late starts (elapsed_s tick interval_ms GC_overlap_ms)')
            lines.extend(f'{t:.1f} {i} {d:.2f} {g:.2f}' for d, i, t, g in self.delays)
        return '\n'.join(lines) + '\n'

    def save(self, text):
        tmp = self.path.with_suffix('.tmp')
        try:
            tmp.write_text(text, encoding='utf-8')
            tmp.replace(self.path)
        except OSError as exc:
            print(f'GC report write failed: {exc}', file=sys.stderr)

    def install(self, cycle):
        original = cycle.run_cycle

        def remove():
            cycle.run_cycle = original
            if self.collect in gc.callbacks:
                gc.callbacks.remove(self.collect)
            if self.work.n:
                if self.pending:
                    self.pending.result()
                self.save(self.report('final'))
                print(f'GC report: {self.path}')

        async def measured(server):
            if self.origin is None:
                gc.callbacks.append(self.collect)
            start = monotonic()
            await original(server)
            self.record(start, monotonic(), server.tick)
            if self.elapsed >= self.next_save and (not self.pending or self.pending.done()):
                self.next_save = self.elapsed + 30
                self.pending = self.writer.submit(self.save, self.report('running'))
        cycle.run_cycle = measured
        return remove


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ('main', 'web'):
        print(__doc__)
        return 0 if sys.argv[1:] in ([], ['-h'], ['--help']) else 2
    mode = sys.argv.pop(1)
    if mode == 'web':
        from web.__main__ import main as launch
    else:
        from main import main as launch
    from concurrent.futures import ThreadPoolExecutor
    from config import LOGS_DIR
    from engine.game_cycle import GameCycle

    path = Path(LOGS_DIR) / f'gc-{mode}-{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}.txt'
    path.parent.mkdir(parents=True, exist_ok=True)
    probe = Probe(mode, path)
    print(f'GC report: {path}', flush=True)
    with ThreadPoolExecutor(max_workers=1) as probe.writer:
        remove = probe.install(GameCycle)
        try:
            launch()
        finally:
            remove()
    return 0


if __name__ == '__main__':
    sys.exit(main())
