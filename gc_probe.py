"""Run Python_RS with compact phase and cyclic GC timing on either revision-243 branch.
Place this file alongside main.py in the checkout you want to measure.

    py -V:3.15t gc_probe.py web --cache cache
    py -V:3.15t gc_probe.py world --cache cache

world runs the revision-243 loader offline once and writes gc-world-*.txt.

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


def process_memory():
    """Return a sampler for current RSS, peak RSS and private commit, in bytes."""
    if sys.platform == 'win32':
        import ctypes as c
        from ctypes import wintypes as w

        class Counters(c.Structure):
            # PROCESS_MEMORY_COUNTERS_EX, including pointer-sized fields on Win64.
            _fields_ = [('cb', w.DWORD), ('PageFaultCount', w.DWORD)] + [
                (name, c.c_size_t) for name in (
                    'PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage',
                    'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
                    'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage',
                    'PrivateUsage')]

        kernel = c.WinDLL('kernel32', use_last_error=True)
        kernel.GetCurrentProcess.restype = w.HANDLE
        handle = kernel.GetCurrentProcess()
        query = kernel.K32GetProcessMemoryInfo
        query.argtypes = [w.HANDLE, c.POINTER(Counters), w.DWORD]
        query.restype = w.BOOL
        info = Counters()
        info.cb = c.sizeof(info)

        def sample():
            if not query(handle, c.byref(info), info.cb):
                raise c.WinError(c.get_last_error())
            return info.WorkingSetSize, info.PeakWorkingSetSize, info.PrivateUsage

        return sample

    def sample():
        values = {}
        if sys.platform.startswith('linux'):
            for line in Path('/proc/self/status').read_text().splitlines():
                key, _, value = line.partition(':')
                if key in ('VmRSS', 'VmHWM'):
                    values[key] = int(value.split()[0]) * 1024
        return values.get('VmRSS'), values.get('VmHWM'), None

    return sample


class WorldIssue(Exception):
    """A single archive entry that cannot be counted as a prepared square."""


class WorldProbe:
    """One sequential loader. Keep timings and counts, never decoded buffers."""
    columns = 'read unpack split terrain tiles locs place defs checks rest'.split()

    def __init__(self):
        self.phases = Phases()
        self.totals = Counter()
        self.counts = Counter()
        self.crcs = {}
        self.xs, self.zs = set(), set()
        self.durations = []
        self.slowest = []
        self.failures = []
        self.gc_pause = Metric()
        self.generations = Counter()
        self.gc_start = None

    def collect(self, phase, info):
        now = perf_counter()
        if phase == 'start':
            self.gc_start = now
        elif self.gc_start is not None:
            self.gc_pause.add((now - self.gc_start) * 1000)
            self.gc_start = None
            self.generations[info['generation']] += 1
            self.counts['collected'] += info['collected']
            self.counts['uncollectable'] += info['uncollectable']

    def begin(self):
        p = self.phases
        p.times = Counter()
        p.current = 'rest'
        self.step = 'selection'
        self.start = p.since = perf_counter()

    def finish(self):
        self.phases.switch('rest')
        elapsed = (self.phases.since - self.start) * 1000
        self.totals.update(self.phases.times)
        return elapsed

    def hook(self, owner, method, name, check=None):
        original = getattr(owner, method)
        p = self.phases

        @wraps(original)
        def timed(*args, **kwargs):
            self.step = name
            parent = p.switch(name)
            try:
                result = original(*args, **kwargs)
                if check:
                    p.switch('checks')
                    check(result, *args, **kwargs)
                return result
            finally:
                p.switch(parent)

        p.replace(owner, method, timed)

    def attach(self, cache):
        from api.cache import cache_store
        from engine.map import map_loader

        # The report captures failures, including short reads, without flooding stderr.
        for logger in (cache_store.logger, map_loader.logger):
            self.phases.replace(logger, 'disabled', True)
        self.hook(cache, 'read_group', 'read', self.check_read)
        self.hook(cache_store, 'decompress', 'unpack', self.check_reference)
        self.hook(map_loader, 'decompress', 'unpack', self.check_unpack)
        self.hook(map_loader, 'split_group_files', 'split', self.check_files)
        self.hook(map_loader, 'load_loc_types', 'defs')
        self.hook(map_loader, 'decode_terrain', 'terrain')
        self.hook(map_loader, 'decode_locs', 'locs')
        self.loader = loader = map_loader.GameMapLoader(cache)
        self.hook(loader, '_apply_terrain', 'tiles', self.terrain_applied)
        self.hook(loader, '_apply_locs', 'place', self.locs_applied)
        loader._ensure_loc_types()

    def check_reference(self, data, raw):
        """The map loader verifies archive 5 CRCs. Also check archive 2 here."""
        from struct import unpack_from
        from api.cache.cache_store import read_smart2or4

        if not data or len(data) < 8 or data[0] != 7 or data[5] != 4:
            raise ValueError(f'Unsupported reference layout in 255/{self.archive}')
        if self.archive == 5:
            return
        count, pos = read_smart2or4(data, 6)
        ids = []
        group = 0
        for _ in range(count):
            delta, pos = read_smart2or4(data, pos)
            group += delta
            ids.append(group)
        for group, crc in zip(ids, unpack_from(f'>{count}I', data, pos)):
            self.crcs[self.archive, group] = crc

    def check_read(self, raw, archive, group):
        from api.cache.cache_store import container_size
        from zlib import crc32

        if archive == 255:
            from hashlib import sha256
            from config import GAME_CACHE
            if not raw or sha256(raw).hexdigest() != GAME_CACHE['referenceHashes'][str(group)]:
                raise ValueError(f'Missing or mismatched reference 255/{group}, expected cache 2796')
            self.archive = group
            return
        if raw is None:
            raise WorldIssue('missing_group', f'cannot read {archive}/{group}')
        if len(raw) < 5:
            raise WorldIssue('malformed', 'short container')
        if raw[0] not in (0, 1, 2):
            raise WorldIssue('unsupported', f'compression={raw[0]}')
        if archive == 5:
            return  # read_map_buffer checks the container and group CRC
        end = container_size(raw)
        if len(raw) - end not in (0, 2) or crc32(memoryview(raw)[:end]) != self.crcs[archive, group]:
            raise WorldIssue('malformed', f'container length or CRC mismatch {archive}/{group}')

    @staticmethod
    def check_unpack(data, raw):
        expected = int.from_bytes(raw[5:9] if raw[0] else raw[1:5], 'big')
        if data is None or len(data) != expected:
            raise WorldIssue('malformed', 'decompression or size mismatch')

    def check_files(self, files, data, ids):
        from engine.routefinder.collision_flags import LEVEL_COUNT, MAP_SQUARE_SIZE

        if not files or len(files) != len(ids):
            raise WorldIssue('malformed', 'invalid file table')
        if len(ids) > 1:
            trailer = 1 + 4 * len(ids) * data[-1]
            if sum(map(len, files.values())) + trailer != len(data):
                raise WorldIssue('malformed', 'split size mismatch')
        if self.group is None:  # Location definitions, not a map.
            return
        if len(ids) == 38 and all(len(f) == 3 for f in files.values()):
            raise WorldIssue('non_map', '38 three-byte files')
        if len(files[0]) < LEVEL_COUNT * MAP_SQUARE_SIZE ** 2 * 2:
            raise WorldIssue('malformed', 'short terrain')
        locs = files[1]
        if locs in (b'', b'\x00'):
            self.counts['empty_scenery'] += 1
            self.empty = True
        elif not locs.endswith(b'\x00\x00'):
            raise WorldIssue('malformed', 'unterminated scenery')

    def terrain_applied(self, count, *args):
        self.counts['terrain_applied'] += 1
        self.counts['terrain_tiles'] += count
        self.terrain_done = True

    def locs_applied(self, result, decoded, collision, square):
        from engine.map.map_loader import _bridge_level

        count, missing = result
        tiles, locs = decoded.tiles, decoded.locs
        self.counts['scenery_applied'] += 1
        if not locs:
            self.counts['empty_scenery'] += 1
            self.empty = True
        self.counts['decoded_locs'] += len(locs)
        if missing:
            self.counts['missing_definitions'] += missing
            raise WorldIssue('incomplete', f'{missing} missing location definitions')
        self.counts['placements'] += count
        # Count actual placements, including repeated keys. Only inspect bridge
        # exclusions if the production loader skipped something.
        wall_shapes = (0, 1, 2, 3, 9)
        if count == len(locs):
            self.counts['walls'] += sum(loc[4] in wall_shapes for loc in locs)
        else:
            self.counts['below_ground'] += len(locs) - count
            self.counts['walls'] += sum(
                shape in wall_shapes and _bridge_level(tiles, x, z, level) >= 0
                for _, x, z, level, shape, _ in locs)
        self.scenery_done = True

    def square(self, group, ids):
        import struct
        from api.instances.instance_region import in_instance_area
        from engine.routefinder.collision_flags import MAP_SQUARE_SIZE

        self.group = group
        mx, mz = divmod(group, 256)
        self.terrain_done = self.scenery_done = self.empty = False
        c = self.counts
        c['terrain_file'] += 0 in ids
        c['scenery_file'] += 1 in ids
        c['paired'] += 0 in ids and 1 in ids
        self.begin()
        reason = ''
        try:
            if not 0 <= group <= 0xffff:
                raise WorldIssue('unsupported', 'outside packed coordinates')
            if in_instance_area(mx * MAP_SQUARE_SIZE):
                raise WorldIssue('instance', 'reserved coordinates')
            if 0 not in ids or 1 not in ids:
                raise WorldIssue('missing_file', f'terrain={0 in ids} scenery={1 in ids}')
            self.loader.load_square(mx, mz)
            if not (self.loader.is_square_ready(mx, mz) and self.terrain_done
                    and (self.scenery_done or self.empty)):
                raise WorldIssue('incomplete', 'loader returned before completion')
            status = 'ok'
        except WorldIssue as exc:
            status, reason = exc.args
        except (IndexError, KeyError, ValueError, OSError, OverflowError, struct.error) as exc:
            status, reason = 'malformed', f'{type(exc).__name__}: {exc}'
        elapsed = self.finish() - self.phases.times['checks']
        c[status] += 1
        if status == 'ok':
            self.xs.add(mx)
            self.zs.add(mz)
            self.durations.append(elapsed)
            self.slowest.append((elapsed, group))
            self.slowest.sort(reverse=True)
            del self.slowest[10:]
        else:
            if status != 'non_map' and self.loader.is_square_ready(mx, mz):
                c['marked_without_completion'] += 1
            if status in ('instance', 'non_map', 'unsupported'):
                c['skipped'] += 1
            else:
                c['failed'] += 1
                if len(self.failures) < 10:
                    self.failures.append(group)
        detail = 'empty' if self.empty else ''
        if reason:
            detail = f'{self.step} {reason}'
        times = ' '.join(f'{self.phases.times[k]:.4f}' for k in self.columns)
        return f'{group} {mx} {mz} {status} {elapsed:.4f} {times} {detail}'.rstrip()

    def snapshot(self, label):
        rss, peak, private = self.memory()
        if label == 'initial':
            self.initial = rss

        def mib(value):
            return '-' if value is None else f'{value / 1048576:.2f}'

        growth = rss - self.initial if rss is not None and self.initial is not None else None
        line = (f'{label} MiB rss={mib(rss)} peak_rss={mib(peak)} '
                f'growth={mib(growth)} private_commit={mib(private)}')
        if hasattr(self, 'loader'):
            line += (f' zones={self.loader.collision.zone_count} '
                     f'placements={self.counts["placements"]} raw={mib(self.cache._group_cache_bytes)}')
        return line

    def summary(self, elapsed):
        loader, cache, c = self.loader, self.cache, self.counts
        squares = loader._loc_squares
        water = loader._water_tiles
        yield (f'archive5={len(loader._maps_index.group_file_ids)} valid_static={c["ok"]} '
               f'decoded={c["ok"]} skipped={c["skipped"]} failed={c["failed"]}')
        yield ' '.join(f'{k}={c[k]}' for k in (
            'terrain_file', 'scenery_file', 'paired', 'terrain_applied', 'scenery_applied',
            'empty_scenery', 'non_map',
            'instance', 'unsupported', 'missing_file', 'missing_group', 'malformed',
            'incomplete', 'marked_without_completion'))
        yield f'ready_squares={len(loader._loaded_squares)}'
        if self.failures:
            yield 'First failed group IDs ' + ' '.join(map(str, self.failures))
        yield (f'wall_ms={elapsed:.2f} setup_ms={self.setup:.2f} '
               f'loader_ms={sum(self.totals.values()) - self.totals["checks"]:.2f} '
               f'outside_timers_ms={elapsed - sum(self.totals.values()):.2f}')
        yield 'Exclusive ms ' + ' '.join(f'{k}={self.totals[k]:.3f}' for k in self.columns)
        if self.durations:
            from statistics import median
            yield (f'Valid square bounds mx={min(self.xs)}..{max(self.xs)} '
                   f'mz={min(self.zs)}..{max(self.zs)}')
            d = self.durations
            d.sort()
            yield (f'Success ms min={d[0]:.3f} median={median(d):.3f} '
                   f'p95={d[ceil(len(d)*.95)-1]:.3f} p99={d[ceil(len(d)*.99)-1]:.3f} max={d[-1]:.3f}')
            yield 'Slowest group=ms ' + ' '.join(f'{g}={ms:.2f}' for ms, g in self.slowest)
        yield (f'zones={loader.collision.zone_count} terrain_tiles={c["terrain_tiles"]} '
               f'loc_types={len(loader._loc_types)} decoded_locs={c["decoded_locs"]} '
               f'placements={c["placements"]} walls={c["walls"]}')
        yield (f'static_locs={len(loader.static_locs)} loc_angles={len(loader.loc_angles)} '
               f'loc_squares={len(squares)} indexed_keys={sum(len(s.records) for s in squares.values())} '
               f'water_bitsets={len(water)} water_payload_bytes={sum(map(len, water.values()))}')
        yield (f'raw_groups={len(cache._group_cache)} raw_payload_bytes={cache._group_cache_bytes} '
               f'budget_bytes={cache.group_cache_budget} hits={cache.group_cache_hits} '
               f'misses={cache.group_cache_misses}')
        yield (f'below_ground={c["below_ground"]} missing_definitions={c["missing_definitions"]} '
               f'repeated_keys={c["placements"] - len(loader.loc_angles)} '
               f'repeated_wall_keys={c["walls"] - len(loader.static_locs)}')
        # Inspect buffer sizes after the retained sample. No object graph walk.
        records = zones = walls = buffers = 0
        for square in squares.values():
            records += len(square.records) * square.records.itemsize
            walls += len(square.walls) * square.walls.itemsize
            buffers += sys.getsizeof(square.records) + sys.getsizeof(square.walls)
            for offsets in square.zones.values():
                zones += len(offsets) * offsets.itemsize
                buffers += sys.getsizeof(offsets)
        yield (f'scenery_zones={sum(len(s.zones) for s in squares.values())} '
               f'record_bytes={records} zone_offset_bytes={zones} wall_offset_bytes={walls} '
               f'packed_payload_bytes={records + zones + walls}')
        yield (f'Shallow estimates in bytes arrays_with_capacity={buffers} '
               f'square_dict={sys.getsizeof(squares)} '
               f'zone_dicts={sum(sys.getsizeof(s.zones) for s in squares.values())} '
               f'collision_dict={sys.getsizeof(loader.collision._zones)} '
               f'water_dict={sys.getsizeof(water)} raw_dict={sys.getsizeof(cache._group_cache)}')
        yield (f'GC generations_0/1/2={"/".join(str(self.generations[g]) for g in range(3))} '
               f'collected={c["collected"]} uncollectable={c["uncollectable"]} '
               f'pause_total_ms={self.gc_pause.total:.3f} max_ms={self.gc_pause.peak:.3f} '
               '(overlaps wall time)')

    def run(self, directory, report):
        from api.cache.cache_store import CacheStore
        from api.instances.instance_region import INSTANCE_AREA_MIN_X
        from config import CACHE_ID, CURRENT_REVISION

        def show(line):
            print(line, file=report, flush=True)
            print(line, flush=True)

        self.memory = process_memory()
        gil = getattr(sys, '_is_gil_enabled', lambda: True)()
        show(f'Python_RS world revision={CURRENT_REVISION} cache={CACHE_ID} {sys.platform} '
             f'{sys.version.split()[0]} GIL={int(gil)} GC={gc.isenabled()} thresholds={gc.get_threshold()}')
        show(f'Static tile x=0..{INSTANCE_AREA_MIN_X-1} instance x={INSTANCE_AREA_MIN_X}..16383 '
             'z=0..16383 planes=0..3')
        show(self.snapshot('initial'))
        self.group = None
        with self.phases.restore as cleanup:
            gc.callbacks.append(self.collect)
            cleanup.callback(gc.callbacks.remove, self.collect)
            self.begin()
            start = self.start
            self.cache = CacheStore(directory)
            cleanup.callback(self.cache.close)
            self.attach(self.cache)
            groups = self.loader._maps_index.group_file_ids
            if not groups:
                raise ValueError('Empty maps index')
            self.setup = self.finish()
            show(self.snapshot(f'setup groups={len(groups)}'))
            layouts = Counter(tuple(ids) for ids in groups.values())
            for ids, n in layouts.items():
                print(f'Index files={ids} groups={n}', file=report)
            del layouts
            show('Setup exclusive ms ' + ' '.join(
                f'{k}={self.phases.times[k]:.3f}' for k in self.columns))
            print('group mx mz status loader_ms', *self.columns, 'detail', file=report)
            for i, group in enumerate(sorted(groups), 1):
                print(self.square(group, groups[group]), file=report)
                if i % 200 == 0:
                    show(self.snapshot(f'{i}/{len(groups)} failed={self.counts["failed"]}'))
            elapsed = (perf_counter() - start) * 1000
        # Hooks and file handles released. The actual world and cache are still live.
        self.crcs.clear()
        show(self.snapshot('retained'))
        for line in self.summary(elapsed):
            show(line)
        return int(bool(self.counts['failed'] or self.counts['unsupported'] or not self.durations))


def world_main(argv):
    import argparse
    from config import LOGS_DIR

    parser = argparse.ArgumentParser(prog='gc_probe.py world',
                                     description='Sequential offline static map diagnostic')
    parser.add_argument('--cache', type=Path, required=True)
    args = parser.parse_args(argv)
    path = Path(LOGS_DIR) / f'gc-world-{datetime.now():%Y%m%d-%H%M%S-%f}-{os.getpid()}.txt'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as report:
        print(f'World report: {path}', flush=True)
        try:
            result = WorldProbe().run(args.cache, report)
        except (KeyboardInterrupt, Exception) as exc:
            message = f'ABORTED {type(exc).__name__}: {exc}'
            print(message, file=report)
            print(message, file=sys.stderr)
            return 130 if isinstance(exc, KeyboardInterrupt) else 1
    print(f'World report: {path}')
    return result


def main():
    if sys.argv[1:2] == ['world']:
        return world_main(sys.argv[2:])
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
