"""Run Python_RS with compact phase and cyclic GC timing on either revision-243 branch.
Place this file alongside main.py in the checkout you want to measure.

    py -V:3.15t gc_probe.py web --cache cache

All arguments after main/web go to that launcher. Stop with Ctrl+C. Share
only the timestamped gc-*.txt file at the printed path. No GC tuning.
Times are elapsed milliseconds, including waits, summed over all players.
"other" includes cycle events, loop overhead and phases peaking below 0.05 ms.
"login" times the tick login queue, not the network handshake or RSA.

The five longest individual rebuilds are already included in buildArea.
jump = pending teleport movement block (including some scripted moves and ladders).
normal/instance = rebuild packet type. decoded/attempts = terrain decodes / calls
to load_square for previously unloaded squares. Missing data can skip decoding.
packet/send = construct/send rebuild. zones/npc = visibility resets.
scan/square = load_area/load_square overhead excluding timed subcalls.
read/unpack/split = cache group read (possibly cached), decompress and split.
terrain/tiles = terrain decoding/application. locs/place = scenery decoding and
placement including collision and indexes. defs = definitions. rest = other work.
Login initialization and client rendering are outside this breakdown.
"""
import asyncio
from collections import Counter
from contextlib import ExitStack
from functools import wraps
from inspect import iscoroutinefunction
from threading import get_ident
from datetime import datetime
import gc
from math import ceil
import os
from pathlib import Path
from queue import SimpleQueue
import sys
from time import perf_counter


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


class BuildAreas:
    """Nested detail only inside synchronous PlayerBuildAreaProcessor.process."""
    def __init__(self, phases, cycle):
        from api.npc.npc_info import NpcInfoState
        from engine.map import map_loader
        from engine.process import player_build_area_processor as area

        self.phases = phases
        self.counts = Counter()
        self.slowest = []
        self.row = None
        processor = cycle.post_tick_process.build_area
        loader = processor.map_loader

        def wrap(owner, method, name):
            original = getattr(owner, method)

            @wraps(original)
            def timed(*args, **kwargs):
                row = self.row
                if row is None or not phases.active():
                    return original(*args, **kwargs)
                if name in ('normal', 'instance'):
                    row['kind'] = name
                elif name == 'square':
                    row['attempts'] += 1
                elif name == 'terrain':
                    row['decoded'] += 1
                # Subtract children from their parent, keeping the outer buildArea
                # column unchanged. Never instrument the per-tile or per-loc loops.
                parent = self.parent
                self.parent = name
                start = perf_counter()
                try:
                    return original(*args, **kwargs)
                finally:
                    ms = (perf_counter() - start) * 1000
                    self.parent = parent
                    row[name] += ms
                    row[parent] -= ms

            phases.replace(owner, method, timed)

        wrap(area, 'rebuild_normal', 'normal')
        wrap(area, 'rebuild_region', 'instance')
        wrap(area, 'send_packet', 'send')
        wrap(area, 'reset_visible_zones', 'zones')
        wrap(NpcInfoState, 'reset', 'npc')
        wrap(loader, 'load_area', 'scan')
        wrap(loader, 'load_square', 'square')
        wrap(loader._cache, 'read_group', 'read')
        wrap(map_loader, 'decompress', 'unpack')
        wrap(map_loader, 'split_group_files', 'split')
        wrap(map_loader, 'decode_terrain', 'terrain')
        wrap(loader, '_apply_terrain', 'tiles')
        wrap(map_loader, 'decode_locs', 'locs')
        wrap(loader, '_apply_locs', 'place')
        wrap(map_loader, 'load_loc_types', 'defs')

        process = processor.process

        @wraps(process)
        def measured(session):
            if not phases.active() or self.row is not None:
                return process(session)
            jump = getattr(session.player_info_state, 'pending_teleport', None) is not None
            self.parent = 'rest'
            self.row = row = Counter()
            start = perf_counter()
            try:
                result = process(session)
            finally:
                self.row = None
            duration = (perf_counter() - start) * 1000
            if 'kind' in row:
                row['rest'] += duration
                kind = row['kind']
                row['packet'] = row[kind]
                flag = ('jump' if jump else 'other') + '/' + kind
                self.counts[flag] += 1
                self.slowest.append((duration, cycle.tick, start, flag, row))
                self.slowest.sort(key=lambda entry: entry[0], reverse=True)
                del self.slowest[5:]
            elif jump:
                self.counts['jump/noRebuild'] += 1
            return result

        phases.replace(processor, 'process', measured)

    def lines(self, origin):
        counts = ' '.join(f'{k}={n}' for k, n in sorted(self.counts.items()))
        yield 'buildArea events ' + (counts or 'none')
        if not self.slowest:
            return
        keys = 'packet send zones npc scan square read unpack split terrain tiles locs place defs rest'.split()
        # Omit zero columns across the retained events, keeping the header aligned.
        keys = [k for k in keys if any(row[k] >= 0.005 for *_, row in self.slowest)]
        yield 'buildArea ms per rebuild: tick sec flag decoded/attempts total | ' + ' '.join(keys)
        for ms, tick, start, flag, row in self.slowest:
            values = ' '.join(compact(max(0, row[k])) for k in keys)
            yield (f'{tick} {start-origin:.1f} {flag} {row["decoded"]}/{row["attempts"]} '
                   f'{ms:.2f} | {values}')


class Phases:
    """Time only the active game-cycle task. Charge nested calls to the innermost phase."""
    def __init__(self):
        self.restore = ExitStack()
        self.task = None
        self.metrics = {}

    def switch(self, name):
        now = perf_counter()
        previous = self.current
        self.times[previous] += (now - self.since) * 1000
        self.current = name
        self.since = now
        return previous

    def active(self):
        # A worker thread or unrelated login task must not affect the cycle.
        return (self.task is not None and get_ident() == self.thread
                and asyncio.current_task() is self.task)

    def hook(self, obj, method, label):
        if obj is None:
            return
        original = getattr(obj, method)
        if label not in self.metrics:
            self.metrics[label] = Metric()

        @wraps(original)
        def sync(*args, **kwargs):
            if not self.active():
                return original(*args, **kwargs)
            previous = self.switch(label)
            try:
                return original(*args, **kwargs)
            finally:
                self.switch(previous)

        @wraps(original)
        async def asynchronous(*args, **kwargs):
            if not self.active():
                return await original(*args, **kwargs)
            previous = self.switch(label)
            try:
                return await original(*args, **kwargs)
            finally:
                self.switch(previous)

        self.replace(obj, method, asynchronous if iscoroutinefunction(original) else sync)

    def replace(self, obj, method, wrapper):
        own = method in vars(obj)
        original = getattr(obj, method)
        setattr(obj, method, wrapper)
        if own:
            self.restore.callback(setattr, obj, method, original)
        else:
            self.restore.callback(delattr, obj, method)

    def attach(self, cycle):
        from engine import game_cycle
        from engine.process import player_post_tick_process as output

        post = cycle.post_tick_process
        npc = cycle.npc_world
        combat = cycle.combat_system
        instances = cycle.world.instance_manager
        self.hook(cycle.loc_world, 'begin_cycle', 'world')
        self.hook(npc, 'process_world_main', 'world')
        self.hook(cycle.player_shuffle, 'process', 'shuffle')
        self.hook(cycle.player_shuffle, 'active_players', 'shuffle')
        self.hook(cycle.input_process, 'process', 'input')
        self.hook(cycle.route_request_process, 'process', 'route')
        self.hook(combat, 'pending_npcs', 'npcCombat')
        self.hook(npc, 'process_tick', 'npc')
        self.hook(combat, 'process_npc_main', 'npcCombat')
        self.hook(game_cycle, 'process_controllers', 'controllers')
        for method in ('create', 'create_server_owned'):
            self.hook(instances, method, 'instanceCreate')
        for method in ('join', 'finalize_entry', 'swap_region', 'leave', 'destroy'):
            self.hook(instances, method, 'instance')
        self.hook(cycle.main_process, 'process', 'player')
        self.hook(combat, 'process_player_combat_queue', 'playerCombat')
        self.hook(combat, 'process_tick', 'playerCombat')
        if cycle.boat_tick is not None:
            self.hook(cycle, 'boat_tick', 'boat')
        self.hook(cycle.logout_process, 'process', 'logout')
        self.hook(cycle.login_process, 'process', 'login')
        self.hook(cycle.world_post_tick_process, 'process', 'worldPost')
        self.hook(npc, 'prepare_updates', 'npcPrep')
        self.hook(npc, 'post_tick', 'npcClean')
        self.hook(post, 'update_protocol_info', 'playerPrep')
        self.builds = BuildAreas(self, cycle)
        self.hook(post.build_area, 'process', 'buildArea')
        self.hook(post, 'process_post_tick', 'send')
        self.hook(output, 'encode_npc_info_for', 'npcEncode')
        self.hook(output, 'build_tick_packets', 'playerPackets')
        self.hook(output, 'build_worldentity_packets', 'entityPackets')
        self.hook(post.zone_processor, 'process', 'zones')
        self.hook(post, 'clean_up_pending_updates', 'cleanup')
        self.hook(post, 'finalize_post_tick', 'cleanup')
        self.metrics['other'] = Metric()

    async def run(self, original, cycle):
        self.times = dict.fromkeys(self.metrics, 0.0)
        self.current = 'other'
        self.thread = get_ident()
        self.task = asyncio.current_task()
        start = self.since = perf_counter()
        try:
            await original(cycle)
        finally:
            end = perf_counter()
            self.task = None
        self.times['other'] += (end - self.since) * 1000
        for label, ms in self.times.items():
            self.metrics[label].add(ms)
        return start, end, self.times


def compact(value):
    return f'{value:.2f}'.rstrip('0').rstrip('.')


def phase_lines(metrics, worst):
    # One shared column header. Fold sub-0.05 ms peaks into other on every row.
    names = [k for k, m in metrics.items() if k != 'other' and m.peak >= 0.05]
    yield 'Exclusive ms (other includes unlisted work, GC overlaps)'
    yield 'tick sec work GC | ' + ' '.join(names + ['other'])
    for work, tick, elapsed, overlap, times in worst:
        values = [times[k] for k in names]
        values.append(max(0, work - sum(values)))
        yield (f'{tick} {elapsed:.1f} {work:.2f} {compact(overlap)} | '
               + ' '.join(map(compact, values)))
    if names:
        for percentile in (50, 95):
            row = ' '.join(metrics[k].percentile(percentile) for k in names)
            yield f'p{percentile} all ticks | {row} -'
        yield 'max all ticks | ' + ' '.join(compact(metrics[k].peak) for k in names) + ' -'


class Probe:
    def __init__(self, mode, path):
        self.mode, self.path = mode, path
        self.phases = Phases()
        self.provider = 'unknown'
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
        stamp = perf_counter()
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

    def record(self, start, end, tick, times):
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
        self.worst = sorted(self.worst + [(work, tick, start-self.origin, work_gc, times)],
                            reverse=True)[:5]

    def report(self, state):
        gil = getattr(sys, '_is_gil_enabled', lambda: True)()
        lines = [
            f'Python_RS GC v3 {self.mode} RSA={self.provider} {sys.platform} {sys.version.split()[0]} '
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
            *phase_lines(self.phases.metrics, self.worst),
            *self.phases.builds.lines(self.origin),
        ]
        if self.pause.n:
            lines.append('GC triggers ' + ', '.join(f'{k}={v}' for k, v in self.sites.most_common(5)))
            lines.append('Largest GC (elapsed_s gen ms trigger)')
            lines.extend(f'{t:.1f} {g} {d:.3f} {site}' for d, t, g, site in self.longest)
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
        from net.crypto import rsa_decrypt_raw
        self.provider = 'pure' if rsa_decrypt_raw.__module__ == 'net.rsa' else 'cryptography'
        original = cycle.run_cycle

        def remove():
            cycle.run_cycle = original
            self.phases.restore.close()
            if self.collect in gc.callbacks:
                gc.callbacks.remove(self.collect)
            if self.work.n:
                if self.pending:
                    self.pending.result()
                self.save(self.report('final'))
                print(f'GC report: {self.path}')

        async def measured(server):
            if self.origin is None:
                self.phases.attach(server)
                gc.callbacks.append(self.collect)
            start, end, times = await self.phases.run(original, server)
            self.record(start, end, server.tick, times)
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
