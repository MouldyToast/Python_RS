"""Profile revision-243 startup and gameplay with phase and cyclic GC timing.

    py -V:3.15t gc_probe.py web --cache cache
    py -V:3.15t gc_probe.py world --cache cache
    py -V:3.15t gc_probe.py world --cache cache --compare-decoding # optional --repeat 3
    py -V:3.15t gc_probe.py world --cache cache --compare-merge    # optional --repeat 3
    py -V:3.15t gc_probe.py world --cache cache --compare-scenery
    py -V:3.15t gc_probe.py world --cache cache --compare-terrain
    py -V:3.15t gc_probe.py world --cache cache --compare-workers  # optional --repeat 3

world runs production static world preparation offline and writes gc-world-*.txt.
Use --workers 0 for direct sequential loading or --workers N for N worker threads.
Append --collision-runs 5 for repeated collision checks after the retained sample.

All arguments after main/web go to that launcher. Stop with Ctrl+C. Share
only the timestamped gc-*.txt file at the printed path. No GC tuning.
Times are elapsed milliseconds, including waits, summed over all players.
"other" includes cycle events, loop overhead and phases peaking below 0.05 ms.
"login" times the tick login queue, not the network handshake or RSA.

The five longest individual rebuilds are already included in buildArea.
jump = pending teleport movement block (including some scripted moves and ladders).
normal/instance = rebuild packet type. decoded/attempts = terrain decodes / calls
to load_square. Both should be zero in a prepared world.
packet/send = construct/send rebuild. zones/npc = visibility resets.
scan/square = load_area/load_square overhead excluding timed subcalls.
read/unpack/split = cache group read (possibly cached), decompress and split.
terrain/tiles = terrain decoding/application. locs/place = scenery decoding and
placement including collision and indexes. defs = definitions. rest = other work.
The static map counters cover all calls after the first cycle starts,
including login and work outside rebuilds. Client rendering is separate.
"""
import asyncio
from collections import Counter
from contextlib import ExitStack, contextmanager
from functools import wraps
from inspect import iscoroutinefunction
from threading import get_ident, local
from datetime import datetime
import gc
from math import ceil
import os
from pathlib import Path
from queue import SimpleQueue
import sys
from time import perf_counter, thread_time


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
    """Count map calls throughout play and time nested work during rebuilds."""
    map_calls = ('scan', 'square', 'terrain', 'tiles', 'locs', 'place')

    def __init__(self, phases, cycle):
        from api.npc.npc_info import NpcInfoState
        from engine.map import map_loader
        from engine.process import player_build_area_processor as area

        self.phases = phases
        self.counts = Counter()
        self.maps = Counter()
        self.slowest = []
        self.row = None
        processor = cycle.post_tick_process.build_area
        loader = processor.map_loader

        def wrap(owner, method, name):
            original = getattr(owner, method)
            count_map_call = name in self.map_calls

            @wraps(original)
            def timed(*args, **kwargs):
                if count_map_call:
                    self.maps[name] += 1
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
        yield 'static map calls since first tick ' + ' '.join(
            f'{k}={self.maps[k]}' for k in self.map_calls)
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
        self.world_workers = getattr(cycle.world, 'world_workers', 'unknown')
        self.world_worker_source = getattr(cycle.world, 'world_worker_source', 'unknown')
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
            f'Static world preparation workers={self.phases.world_workers} source={self.phases.world_worker_source}',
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


STAGE5_MASKS = 'c165cb6ea62c61baa8be185859dcca5564f9f10300a9dd022b72cc9c7d17328c'


def collision_storage(collision, *, compare_stage5=False, coverage=None):
    """Account for live zone storage after sampling RSS. Also works on Stage 4."""
    from array import array
    from hashlib import sha256
    from struct import Struct, calcsize
    from engine.routefinder import collision_flags

    zones = collision._zones
    count = len(zones)
    width = collision.ZONE_TILE_COUNT
    pointer = calcsize('P')
    list_bytes = sys.getsizeof([0] * width)
    packed = array('I', [0]) * width
    packed_bytes = sys.getsizeof(packed)
    # Hash allocation and every mask in a fixed order. Signed 64-bit fields
    # distinguish -1 from positive 0xffffffff on both implementations.
    record = Struct(f'<I{width}q')
    digest = sha256()
    keys = containers = arrays = payload = 0
    # Sample at most 1024 zones. Exclude module constants and interpreter
    # singletons, and count repeated references by identity only once.
    constants = {id(v) for v in vars(collision_flags).values() if type(v) is int}
    stride = max(1, ceil(count / 1024))
    sampled = sampled_bytes = 0
    seen = set()
    for n, key in enumerate(sorted(zones)):
        zone = zones[key]
        digest.update(record.pack(key, *zone))
        keys += sys.getsizeof(key)
        containers += sys.getsizeof(zone)
        if isinstance(zone, array):
            arrays += 1
            payload += zone.itemsize * len(zone)
        elif n % stride == 0:
            sampled += 1
            for mask in zone:
                identity = id(mask)
                # Re-parsing a cached integer returns the same object even on
                # interpreters with a different small-integer cache range.
                if identity not in constants and identity not in seen and int(str(mask)) is not mask:
                    seen.add(identity)
                    sampled_bytes += sys.getsizeof(mask)

    lists = count - arrays
    occupants = collision._occupants
    if coverage is not None:
        coverage.update(positions=count * width, array_I_zones=arrays, list_zones=lists,
                        array_element_bytes=packed.itemsize, occupancy_tiles=len(occupants),
                        masks_sha256=digest.hexdigest())
    yield (f'Collision zones={count} positions={count * width} array_I_zones={arrays} '
           f'list_zones={lists} array_element_bytes={packed.itemsize} pointer_bytes={pointer} '
           f'masks_sha256={digest.hexdigest()}')
    if compare_stage5:
        matches = digest.hexdigest() == STAGE5_MASKS
        yield f'stage5_masks_match={int(matches)} expected={STAGE5_MASKS}'
        if not matches:
            raise ValueError('Full-world collision differs from the Stage 5 sequential baseline')
    yield (f'Collision shallow bytes dict={sys.getsizeof(zones)} keys={keys} '
           f'zone_containers={containers} packed_payload={payload} '
           f'list_slots={lists * width * pointer} '
           f'dict_keys_containers={sys.getsizeof(zones) + keys + containers}')
    yield (f'Collision estimates bytes list_per_zone={list_bytes} array_per_zone={packed_bytes} '
           f'all_lists={list_bytes * count} all_arrays={packed_bytes * count} '
           f'container_saving={(list_bytes - packed_bytes) * count}')
    if sampled:
        yield (f'List mask estimate sample_zones={sampled} distinct_objects={len(seen)} '
               f'sample_bytes={sampled_bytes} projected_bytes={round(sampled_bytes * lists / sampled)} '
               '(excludes cached ints and flag constants, sharing outside sample unknown)')
    yield (f'Occupancy tiles={len(occupants)} shallow_bytes dict={sys.getsizeof(occupants)} '
           f'keys_counts={sum(sys.getsizeof(k) + sys.getsizeof(v) for k, v in occupants.items())}')


def collision_workloads(collision):
    """Build identical cache 2796 workloads outside timers. Never edit the world."""
    from engine.game.step_validator import can_travel
    from engine.routefinder.collision_flags import LOC
    from engine.routefinder.route_finding import find_route

    # 32x32 around Lumbridge and Prifddinas. Mix cardinal and diagonal steps.
    points = [(cx + dx, cz + dz, 0) for cx, cz in ((3222, 3218), (3239, 6076))
              for dx in range(-16, 16) for dz in range(-16, 16)]
    directions = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))
    steps = [(level, x, z, *directions[i % 8]) for i, (x, z, level) in enumerate(points)]
    scratch = type(collision)()
    for point in points:
        scratch.set(*point, collision.get_static(*point) & ~LOC)

    def reads():
        return [collision.get(*point) for point in points]

    def writes():
        for x, z, level in points:
            scratch.add(x, z, level, LOC)
            scratch.remove(x, z, level, LOC)

    def written_masks():
        return [scratch.get_static(*point) for point in points]

    yield 'read', len(points), 100, reads, None
    yield 'add_remove', 2 * len(points), 30, writes, written_masks
    for size in (1, 2, 3):
        def moves(size=size):
            return [can_travel(collision, level, x, z, dx, dz, size)
                    for level, x, z, dx, dz in steps]
        yield f'step_size_{size}', len(steps), 20, moves, None

    # Production BFS has a size-one source. The last two cases differ only
    # in whether a fallback is permitted at the blocked destination.
    for name, x, z, near, repetitions in (
            ('short', 3226, 3219, False, 200),
            ('long', 3225, 3250, False, 8),
            ('blocked', 3255, 3220, False, 3),
            ('alternative', 3255, 3220, True, 3)):
        def route(x=x, z=z, near=near):
            return find_route(collision, 0, 3222, 3218, x, z, move_near=near)
        yield name, 1, repetitions, route, None


def collision_timings(collision, runs):
    """Keep warm-up, result checks and reporting outside each timed batch."""
    from hashlib import sha256
    from statistics import median

    for name, units, repetitions, work, inspect_result in collision_workloads(collision):
        initial = inspect_result() if inspect_result else None
        expected = work()
        if inspect_result:
            expected = inspect_result()
            if expected != initial:
                raise ValueError(f'{name} changed scratch masks')
        times = []
        for _ in range(runs):
            start = perf_counter()
            for _ in range(repetitions):
                result = work()
            times.append(perf_counter() - start)
            if (inspect_result() if inspect_result else result) != expected:
                raise ValueError(f'Inconsistent collision result for {name}')
        seconds = median(times)
        count = units * repetitions
        detail = (f'waypoints={expected[0]} alternative={expected[1]} success={expected[2]}'
                  if units == 1 else f'sum={sum(expected)}')
        yield (f'Workload {name} ops_per_run={count} runs={runs} '
               f'elapsed_ms={",".join(f"{t * 1000:.3f}" for t in times)} '
               f'median_ms={seconds * 1000:.3f} median_ops_s={count / seconds:.1f} '
               f'result_sha256={sha256(repr(expected).encode()).hexdigest()} {detail}')


def world_digests(loader, *, coverage=None):
    """Include publication order, packed geometry, zone references and water."""
    from hashlib import sha256
    from struct import pack

    scenery, water = sha256(), sha256()
    for (mx, mz), square in loader._loc_squares.items():
        scenery.update(pack('<BBIII', mx, mz, len(square.records), len(square.walls), len(square.zones)))
        scenery.update(square.records)
        scenery.update(square.walls)
        for zone, offsets in square.zones.items():
            scenery.update(pack('<BI', zone, len(offsets)))
            scenery.update(offsets)
    for (mx, mz), bits in loader._water_tiles.items():
        water.update(pack('<BBI', mx, mz, len(bits)))
        water.update(bits)
    if coverage is not None:
        coverage.update(scenery_sha256=scenery.hexdigest(), water_sha256=water.hexdigest())
    return f'scenery_sha256={scenery.hexdigest()} water_sha256={water.hexdigest()}'


class SquareProbe:
    """One thread owns the timers and counters until the future completes."""
    def __init__(self):
        self.phases = Phases()
        self.counts = Counter()
        self.issue = 'malformed'
        self.empty = self.terrain_done = self.scenery_done = False
        self.thread = None

    def begin(self):
        p = self.phases
        p.times = Counter()
        p.current = 'rest'
        self.step = 'selection'
        self.start = p.since = perf_counter()

    def scenery_decoded(self, locs, *args):
        self.counts['decoded_locs'] += len(locs)
        if not locs:
            self.counts['empty_scenery'] += 1
            self.empty = True

    def terrain_applied(self, count, *args):
        self.counts['terrain_applied'] += 1
        self.counts['terrain_tiles'] += count
        self.terrain_done = True

    def locs_applied(self, result, key, bridges, locs, collision, square, lookup):
        from engine.map.map_loader import _resolve_level

        count, missing = result
        self.counts['scenery_applied'] += 1
        if missing:
            self.counts['missing_definitions'] += missing
            self.issue = 'incomplete'
            return
        self.counts['placements'] += count
        # Count actual placements, including repeated keys. Only inspect bridge
        # exclusions if the production loader skipped something.
        wall_shapes = (0, 1, 2, 3, 9)
        if count == len(locs):
            self.counts['walls'] += sum(loc[4] in wall_shapes for loc in locs)
        else:
            self.counts['below_ground'] += len(locs) - count
            self.counts['walls'] += sum(
                shape in wall_shapes and _resolve_level(bridges, x, z, level) >= 0
                for _, x, z, level, shape, _ in locs)
        self.scenery_done = True


class WorldProbe(SquareProbe):
    """One coordinator. Keep timings and counts, never decoded buffers."""
    columns = 'read unpack split terrain tiles locs place defs merge publish wait checks rest'.split()

    def __init__(self):
        super().__init__()
        self.active = local()
        self.jobs = {}
        self.high_water = 0
        self.worker_times = Counter()
        self.busy = Counter()
        self.cpu = Counter()
        self.tasks = Counter()
        self.totals = Counter()
        self.partial = {}
        self.pass_ms = Counter()
        self.merge_profile = None
        self.decoding_variant = None
        self.coordinator = {'terrain': Counter(), 'scenery': Counter()}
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

    def finish(self):
        self.phases.switch('rest')
        elapsed = (self.phases.since - self.start) * 1000
        self.totals.update(self.phases.times)
        return elapsed

    def hook(self, owner, method, name, check=None):
        original = getattr(owner, method)

        @wraps(original)
        def timed(*args, **kwargs):
            probe = getattr(self.active, 'probe', self)
            probe.step = name
            p = probe.phases
            parent = p.switch(name)
            try:
                result = original(*args, **kwargs)
                if check:
                    p.switch('checks')
                    check(probe, result, *args, **kwargs)
                return result
            finally:
                p.switch(parent)

        self.phases.replace(owner, method, timed)

    def attach(self, cache):
        from api.cache import cache_store
        from engine.map import map_loader

        # The report captures failures, including short reads, without flooding stderr.
        for logger in (cache_store.logger, map_loader.logger):
            self.phases.replace(logger, 'disabled', True)
        self.hook(cache, 'read_group', 'read', WorldProbe.check_read)
        self.hook(cache_store, 'decompress', 'unpack')
        self.hook(map_loader, 'decompress', 'unpack')
        self.hook(map_loader, 'split_group_files', 'split')
        self.hook(map_loader, 'load_loc_types', 'defs')
        self.hook(map_loader, 'decode_terrain', 'terrain')
        decoded, applied = WorldProbe.scenery_decoded, WorldProbe.locs_applied
        if self.decoding_variant:
            from tools import decoding_candidates as decoding
            # The same insertion counter replaces the materialised-list scan
            # for every Stage 7D case, including the production control.
            self.phases.replace(map_loader, 'ZoneLocMap', decoding.CountedSquare)
            decoded, applied = decoding.check_empty, decoding.check_applied
        self.hook(map_loader, '_decode_scenery', 'locs', decoded)
        self.loader = loader = map_loader.GameMapLoader(cache)
        self.hook(loader, '_apply_terrain', 'tiles', WorldProbe.terrain_applied)
        self.hook(loader, '_apply_locs', 'place', applied)

        if self.merge_profile is not None:
            from tools.merge_candidates import count_merge

            merge = loader.collision.merge_static

            def inspect_merge(staged):
                # measured_jobs records terrain elapsed only after the last
                # ordered terrain result, before the first scenery job.
                phase = 'scenery' if 'terrain' in self.pass_ms else 'terrain'
                count_merge(self.merge_profile[phase], loader.collision, staged)
                merge(staged)

            self.phases.replace(loader.collision, 'merge_static', inspect_merge)
        self.hook(loader.collision, 'merge_static', 'merge')
        self.hook(loader, '_complete_square', 'publish')

    def check_read(self, raw, archive, group):
        # Classify errors without pre-empting production validation.
        if archive == 5:
            if raw is None:
                self.issue = 'missing_group'
            elif len(raw) >= 5 and raw[0] not in (0, 1, 2):
                self.issue = 'unsupported'

    def measure_jobs(self, report, show):
        from engine.map import map_loader

        loader = self.loader
        jobs = loader._jobs
        submit = loader._submit

        def measured_jobs(groups, pool, workers, pending=None):
            phase = 'terrain' if pending is None else 'scenery'
            if pending is None:
                self.setup = self.finish()
                show(self.snapshot(f'setup groups={len(groups)}'))
                show('Setup exclusive ms ' + ' '.join(
                    f'{k}={self.phases.times[k]:.3f}' for k in self.columns))
                print('group mx mz status loader_ms', *self.columns, 'detail', file=report)
            start = perf_counter()
            yield from jobs(groups, pool, workers, pending)
            self.pass_ms[phase] = (perf_counter() - start) * 1000

        def measured_submit(pool, group, pending):
            # Install the worker's private counter before submit, since
            # the task can start before the coordinator gets its future.
            job = SquareProbe()
            self.jobs[group] = job
            self.high_water = max(self.high_water, len(self.jobs))
            self.issue = 'malformed'
            self.begin()
            future = submit(pool, group, pending)
            self.finish()
            job.inputs = self.phases.times
            job.read_issue = self.issue
            job.read_step = self.step
            return future

        def wrap_build(build, terrain):
            def measured(source, *args):
                mx, mz = (source.mx, source.mz) if terrain else source
                job = self.jobs[(mx << 8) | mz]
                self.active.probe = job
                job.thread = get_ident()
                job.begin()
                start_cpu = thread_time()
                try:
                    return build(source, *args)
                finally:
                    job.cpu_ms = (thread_time() - start_cpu) * 1000
                    job.phases.switch('rest')
                    del self.active.probe
            return measured

        self.phases.replace(loader, '_jobs', measured_jobs)
        self.phases.replace(loader, '_submit', measured_submit)
        self.phases.replace(map_loader, '_build_terrain', wrap_build(map_loader._build_terrain, True))
        self.phases.replace(map_loader, '_build_scenery', wrap_build(map_loader._build_scenery, False))

    def collect_job(self, phase, group):
        job = self.jobs.pop(group)
        times = job.inputs
        self.issue = job.read_issue
        self.step = job.read_step
        if job.thread is not None:
            key = phase, job.thread
            self.busy[key] += sum(job.phases.times.values())
            self.cpu[key] += job.cpu_ms
            self.tasks[key] += 1
            self.worker_times.update(job.phases.times)
            times.update(job.phases.times)
            self.counts.update(job.counts)
            self.terrain_done = job.terrain_done
            self.scenery_done = job.scenery_done
            self.empty = job.empty
            self.issue = job.issue
            self.step = job.step
        return times

    def measure_pass(self, phase, report, show):
        """Time the production coordinator's two visits, retaining only numeric totals."""
        from api.instances.instance_region import in_instance_area
        from engine.routefinder.collision_flags import MAP_SQUARE_SIZE

        terrain = phase == 'terrain'
        method = '_prepare_' + phase
        original = getattr(self.loader, method)
        groups = self.loader._maps_index.group_file_ids
        visited = 0

        @wraps(original)
        def measured(group, *args):
            nonlocal visited
            self.group = group
            mx, mz = divmod(group, 256)
            ids = groups[group]
            self.issue = 'malformed'
            self.empty = False
            if terrain:
                self.terrain_done = False
                self.counts['terrain_file'] += 0 in ids
                self.counts['scenery_file'] += 1 in ids
                self.counts['paired'] += 0 in ids and 1 in ids
            else:
                earlier = self.partial.pop(group)
                self.scenery_done = False

            status, reason = 'ok', ''
            self.begin()
            work = None
            try:
                if self.workers:
                    self.phases.switch('wait')
                    try:
                        result = original(group, *args)
                    finally:
                        self.phases.switch('rest')
                        # On an interrupt a worker can still be running.
                        if args[-1].done():
                            work = self.collect_job(phase, group)
                else:
                    result = original(group, *args)
                if terrain:
                    if result is None:
                        status = 'instance' if in_instance_area(mx * MAP_SQUARE_SIZE) else 'non_map'
                    elif self.terrain_done:
                        status = 'pending'
                    else:
                        self.issue = 'incomplete'
                        raise ValueError('terrain was not applied')
                elif not (self.loader.is_square_ready(mx, mz) and (self.scenery_done or self.empty)):
                    self.issue = 'incomplete'
                    raise ValueError('loader returned before completion')
                return result
            except (ValueError, OSError) as exc:
                status = self.issue
                if not 0 <= group <= 0xffff:
                    status = 'unsupported'
                elif 0 not in ids or 1 not in ids:
                    status = 'missing_file'
                reason = str(exc)
                raise
            except BaseException:
                status = 'interrupted'
                raise
            finally:
                self.finish()
                times = self.phases.times
                if work is not None:
                    times.update(work)
                for name in ('read', 'unpack', 'split', 'merge', 'publish', 'wait'):
                    self.coordinator[phase][name] += times[name]
                if status == 'pending':
                    self.partial[group] = times
                elif status != 'interrupted':
                    if not terrain:
                        times.update(earlier)
                    self.record(report, group, status, reason, times)
                visited += 1
                if visited % 500 == 0 or (terrain and visited == len(groups)) or (
                        not terrain and not self.partial):
                    show(self.snapshot(f'{phase} {visited} failed={self.counts["failed"]}'))

        self.phases.replace(self.loader, method, measured)

    def record(self, report, group, status, reason, times):
        mx, mz = divmod(group, 256)
        c = self.counts
        elapsed = sum(times.values()) - times['checks'] - times['wait']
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
        values = ' '.join(f'{times[k]:.4f}' for k in self.columns)
        print(f'{group} {mx} {mz} {status} {elapsed:.4f} {values} {detail}'.rstrip(), file=report)

    def snapshot(self, label):
        rss, peak, private = self.memory()
        if label == 'initial':
            self.initial = rss
        elif label == 'retained':
            self.retained = rss, peak, private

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
        # Share the exact counters printed by individual runs with the comparison.
        self.coverage = {}

        def fields(**values):
            self.coverage.update(values)
            return ' '.join(f'{k}={v}' for k, v in values.items())

        yield fields(archive5=len(loader._maps_index.group_file_ids), valid_static=c['ok'],
                     decoded=c['ok'], skipped=c['skipped'], failed=c['failed'])
        yield fields(**{k: c[k] for k in (
            'terrain_file', 'scenery_file', 'paired', 'terrain_applied', 'scenery_applied',
            'empty_scenery', 'non_map', 'instance', 'unsupported', 'missing_file', 'missing_group',
            'malformed', 'incomplete', 'marked_without_completion')})
        yield (fields(ready_squares=len(loader._loaded_squares), world_ready=int(loader.world_ready))
               + f' terrain_pass_ms={self.pass_ms["terrain"]:.2f} scenery_pass_ms={self.pass_ms["scenery"]:.2f}')
        if self.failures:
            yield 'First failed group IDs ' + ' '.join(map(str, self.failures))
        yield (f'wall_ms={elapsed:.2f} setup_ms={self.setup:.2f} '
               f'loader_ms={sum(self.totals.values()) - self.totals["checks"]:.2f} '
               f'outside_timers_ms={elapsed - sum(self.totals.values()):.2f}')
        combined = self.totals + self.worker_times
        columns = self.columns
        if self.decoding_variant in DEFERRED_DECODERS:
            combined['decode_and_apply'] = combined['locs'] + combined['place']
            columns = [k for k in columns if k not in ('locs', 'place')] + ['decode_and_apply']
        yield 'Exclusive ms ' + ' '.join(f'{k}={combined[k]:.3f}' for k in columns)
        self.phase_metrics = {}
        for phase, costs in self.coordinator.items():
            for key in ('wait', 'merge', 'publish'):
                self.phase_metrics[f'{phase}_{key}'] = costs[key]
            yield f'{phase} coordinator ms ' + ' '.join(f'{k}={v:.3f}' for k, v in costs.items())
        if self.workers:
            yield (f'Parallel observed_max_in_flight={self.high_water} '
                   'Exclusive times sum overlapping work. Pass times are elapsed wall ms.')
            for phase in ('terrain', 'scenery'):
                keys = [k for k in self.tasks if k[0] == phase]
                wall = self.pass_ms[phase]
                busy = sum(self.busy[k] for k in keys)
                cpu = sum(self.cpu[k] for k in keys)
                capacity = wall * self.workers
                busy_pct = 100 * busy / capacity if capacity else 0
                cpu_pct = 100 * cpu / capacity if capacity else 0
                self.phase_metrics[f'{phase}_busy'] = busy_pct
                self.phase_metrics[f'{phase}_cpu'] = cpu_pct
                yield (f'{phase} threads={len(keys)} jobs={sum(self.tasks[k] for k in keys)} '
                       f'jobs_per_thread={sorted(self.tasks[k] for k in keys)} '
                       f'busy_ms={busy:.2f} cpu_ms={cpu:.2f} '
                       f'busy_pct={busy_pct:.1f} cpu_pct={cpu_pct:.1f}')
        if self.durations:
            from statistics import median
            yield (f'Valid square bounds mx={min(self.xs)}..{max(self.xs)} '
                   f'mz={min(self.zs)}..{max(self.zs)}')
            d = self.durations
            d.sort()
            yield (f'Success ms min={d[0]:.3f} median={median(d):.3f} '
                   f'p95={d[ceil(len(d)*.95)-1]:.3f} p99={d[ceil(len(d)*.99)-1]:.3f} max={d[-1]:.3f}')
            yield 'Slowest group=ms ' + ' '.join(f'{g}={ms:.2f}' for ms, g in self.slowest)
        yield fields(zones=loader.collision.zone_count, terrain_tiles=c['terrain_tiles'],
                     loc_types=len(loader._loc_types), decoded_locs=c['decoded_locs'],
                     placements=c['placements'], walls=c['walls'])
        yield fields(static_locs=len(loader.static_locs), loc_angles=len(loader.loc_angles),
                     loc_squares=len(squares), indexed_keys=sum(len(s.records) for s in squares.values()),
                     water_bitsets=len(water), water_payload_bytes=sum(map(len, water.values())))
        yield (f'raw_groups={len(cache._group_cache)} raw_payload_bytes={cache._group_cache_bytes} '
               f'budget_bytes={cache.group_cache_budget} hits={cache.group_cache_hits} '
               f'misses={cache.group_cache_misses}')
        yield fields(below_ground=c['below_ground'], missing_definitions=c['missing_definitions'],
                     repeated_keys=c['placements'] - len(loader.loc_angles),
                     repeated_wall_keys=c['walls'] - len(loader.static_locs))
        # Inspect buffer sizes after the retained sample. No object graph walk.
        records = zones = walls = buffers = 0
        for square in squares.values():
            records += len(square.records) * square.records.itemsize
            walls += len(square.walls) * square.walls.itemsize
            buffers += sys.getsizeof(square.records) + sys.getsizeof(square.walls)
            for offsets in square.zones.values():
                zones += len(offsets) * offsets.itemsize
                buffers += sys.getsizeof(offsets)
        yield fields(scenery_zones=sum(len(s.zones) for s in squares.values()),
                     record_bytes=records, zone_offset_bytes=zones, wall_offset_bytes=walls,
                     packed_payload_bytes=records + zones + walls)
        yield (f'Shallow estimates in bytes arrays_with_capacity={buffers} '
               f'square_dict={sys.getsizeof(squares)} '
               f'zone_dicts={sum(sys.getsizeof(s.zones) for s in squares.values())} '
               f'collision_dict={sys.getsizeof(loader.collision._zones)} '
               f'water_dict={sys.getsizeof(water)} raw_dict={sys.getsizeof(cache._group_cache)}')
        yield (f'GC generations_0/1/2={"/".join(str(self.generations[g]) for g in range(3))} '
               f'collected={c["collected"]} uncollectable={c["uncollectable"]} '
               f'pause_total_ms={self.gc_pause.total:.3f} max_ms={self.gc_pause.peak:.3f} '
               '(overlaps wall time)')

    def run(self, directory, report, collision_runs=0, workers=0):
        from api.cache.cache_store import CacheStore
        from engine.map.map_loader import JOBS_PER_WORKER, WorldPreparationError
        from api.instances.instance_region import INSTANCE_AREA_MIN_X
        from config import CACHE_ID, CURRENT_REVISION

        def show(line):
            print(line, file=report, flush=True)
            print(line, flush=True)

        self.workers = workers
        self.memory = process_memory()
        gil = getattr(sys, '_is_gil_enabled', lambda: True)()
        show(f'Python_RS world revision={CURRENT_REVISION} cache={CACHE_ID} {sys.platform} '
             f'{sys.version.split()[0]} GIL={int(gil)} GC={gc.isenabled()} thresholds={gc.get_threshold()}')
        show(f'workers={workers} in_flight_limit={workers * JOBS_PER_WORKER} '
             f'logical_cpus={os.cpu_count()}')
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
            for ids, n in Counter(tuple(ids) for ids in groups.values()).items():
                print(f'Index files={ids} groups={n}', file=report)
            self.measure_jobs(report, show)
            self.measure_pass('terrain', report, show)
            self.measure_pass('scenery', report, show)
            try:
                self.loader.prepare_world(workers=workers)
            except WorldPreparationError as exc:
                if self.group is None:
                    raise ValueError(str(exc)) from exc
                show(f'Preparation failed: {exc}')
            elapsed = (perf_counter() - start) * 1000
        self.elapsed = elapsed
        self.partial.clear()
        show(self.snapshot('retained'))
        for line in self.summary(elapsed):
            show(line)
        if not self.loader.world_ready or not self.durations:
            return 1
        show(world_digests(self.loader, coverage=self.coverage))
        full = CACHE_ID == 2796 and len(groups) == 2964
        for line in collision_storage(self.loader.collision, compare_stage5=full, coverage=self.coverage):
            show(line)
        if collision_runs:
            for line in collision_timings(self.loader.collision, collision_runs):
                show(line)
        return 0


WORKER_COUNTS = (0, 1, 2, 4, 6, 8, 12)
PHASE_WORKERS = (0, 4)
TERRAIN_VARIANTS = ('stage6', 'decode', 'apply', 'both')
SCENERY_VARIANTS = ('stage7a', 'definitions', 'collision', 'index', 'combined')
MERGE_VARIANTS = ('stage7b', 'skip_zero', 'packed', 'packed_zero', 'disjoint', 'merge_all')

DEFERRED_DECODERS = ('streamed', 'fused')
DECODING_VARIANTS = ('stage7c', 'cursor', 'grouped', *DEFERRED_DECODERS)

# Guard the control itself against a partial or incorrect revision-243 cache.
WORLD_BASELINE = dict(
    revision=243, cache=2796, archive5=2964, world_ready=1, valid_static=2963,
    decoded=2963, ready_squares=2963, failed=0, incomplete=0, missing_file=0,
    missing_group=0, malformed=0, unsupported=0, marked_without_completion=0,
    missing_definitions=0, zones=256587, array_I_zones=256587, list_zones=0,
    array_element_bytes=4, positions=16421568, terrain_tiles=13016341,
    loc_types=63934, decoded_locs=5069551, placements=4997782, loc_angles=4997024,
    walls=833473, static_locs=833276, scenery_zones=176899, water_bitsets=1662,
    below_ground=71769, repeated_keys=758, repeated_wall_keys=197,
    masks_sha256=STAGE5_MASKS,
    scenery_sha256='6322405a9c9071c41430033dda2cfb6da185d0acae6585fbc980cf58ba753e6c',
    water_sha256='48472478e0012fe24c736d81a1a6a9b3294626bee826b2f3cf1263879d91ed96')


@contextmanager
def preparation_variant(variant):
    """Install before the common probe hooks and restore after all workers join."""
    if variant == 'standard':
        yield
        return
    from engine.map import map_loader

    loader = map_loader.GameMapLoader
    with ExitStack() as restore:
        def replace(owner, name, value):
            # Preserve staticmethod descriptors when restoring the class.
            restore.callback(setattr, owner, name, vars(owner)[name])
            setattr(owner, name, value)

        if variant in TERRAIN_VARIANTS:
            from tools import terrain_stage6
            if variant in ('stage6', 'apply'):
                replace(map_loader, 'decode_terrain', terrain_stage6.decode_terrain)
            if variant in ('stage6', 'decode'):
                replace(loader, '_apply_terrain', staticmethod(terrain_stage6.apply_terrain))
        elif variant in DECODING_VARIANTS:
            from tools import decoding_candidates as decoding
            if variant == 'stage7c':
                replace(map_loader, 'decode_locs', decoding.stage7c)
            elif variant != 'cursor':
                decode, apply = decoding.CANDIDATES[variant]
                replace(map_loader, 'decode_locs', decode)
                replace(map_loader, '_stage_locs', decoding.stage_batch)
                replace(loader, '_apply_locs', staticmethod(apply))
        elif variant in MERGE_VARIANTS:
            from tools.merge_candidates import CANDIDATES
            if variant != 'packed_zero':
                replace(map_loader.CollisionFlagMap, 'merge_static', CANDIDATES[variant])
        elif variant in SCENERY_VARIANTS:
            from tools import scenery_stage7a
            from engine.routefinder.loc_collision import toggle_loc
            if variant not in ('definitions', 'combined'):
                replace(loader, '_apply_locs', staticmethod(scenery_stage7a.apply_locs))
            if variant not in ('collision', 'combined'):
                replace(map_loader, 'add_static_loc', toggle_loc)
            if variant not in ('index', 'combined'):
                replace(map_loader.ZoneLocMap, 'add', scenery_stage7a.add_record)
        else:
            raise ValueError(f'Unknown comparison variant {variant}')
        yield


def world_trial(directory, workers, variant='standard'):
    """One child owns the loader. Return summary lines and unrounded measurements."""
    from contextlib import redirect_stdout
    from io import StringIO
    from config import CACHE_ID, CURRENT_REVISION

    probe = WorldProbe()
    if variant in DECODING_VARIANTS:
        probe.decoding_variant = variant
    if variant == 'structure':
        probe.merge_profile = {'terrain': Counter(), 'scenery': Counter()}
    lines = StringIO()
    result = dict(pid=os.getpid(), workers=workers, variant=variant)
    try:
        # Keep the regular per-square instrumentation, discard its large text table.
        with (open(os.devnull, 'w', encoding='utf-8') as sink, redirect_stdout(lines),
              preparation_variant('stage7b' if variant == 'structure' else variant)):
            if probe.run(directory, sink, workers=workers):
                result['error'] = 'World preparation did not complete'
    except Exception as exc:
        result['error'] = f'{type(exc).__name__}: {exc}'
    result['detail'] = lines.getvalue()
    result['coverage'] = dict(getattr(probe, 'coverage', {}), revision=CURRENT_REVISION,
                              cache=CACHE_ID, gil=int(getattr(sys, '_is_gil_enabled', lambda: True)()))
    if 'error' not in result:
        if probe.merge_profile is not None:
            from tools.merge_candidates import structure_lines
            # Keep coverage and hashes. Never present instrumented timings as a trial.
            result['detail'] = '\n'.join(structure_lines(probe.merge_profile))
            result['detail'] += '\n' + ' '.join(f'{k}={v}' for k, v in result['coverage'].items())
            for phase, counts in probe.merge_profile.items():
                if counts['batches'] != result['coverage']['ready_squares']:
                    result['error'] = f'Incomplete structural counts for {phase}: {counts["batches"]} batches'
        rss, peak, private = probe.retained
        exclusive = probe.totals + probe.worker_times
        scenery = variant in SCENERY_VARIANTS or variant in DECODING_VARIANTS
        decode, apply = ('locs', 'place') if scenery else ('terrain', 'tiles')
        result['metrics'] = dict(wall=probe.elapsed, terrain=probe.pass_ms['terrain'],
                                 scenery=probe.pass_ms['scenery'], rss=rss, peak=peak,
                                 decode=exclusive[decode], apply=exclusive[apply],
                                 private=private, collections=probe.gc_pause.n,
                                 pause=probe.gc_pause.total, longest=probe.gc_pause.peak,
                                 outstanding=probe.high_water, **probe.phase_metrics)
    return result


def run_trial(directory, workers, variant='standard'):
    import json
    import subprocess

    command = [sys.executable]
    if hasattr(sys, '_is_gil_enabled'):
        command.extend(['-X', f'gil={int(sys._is_gil_enabled())}'])
    command.extend([str(Path(__file__).resolve()), 'world', '--cache', str(directory),
                    '--workers', str(workers), '--_trial', variant])
    child = subprocess.run(command, capture_output=True)
    stderr = child.stderr.decode(errors='replace')
    if child.returncode:
        raise RuntimeError(f'Child exited {child.returncode} {stderr}')
    result = json.loads(child.stdout)
    if result['variant'] != variant:
        raise ValueError(f'expected variant={variant}, got {result["variant"]}')
    if stderr:
        result['detail'] += stderr
    return result


def trial_errors(result, workers, control):
    from math import isfinite
    from engine.map.map_loader import JOBS_PER_WORKER

    if 'error' in result:
        yield result['error']
        if 'world_ready' not in result['coverage']:
            return
    if result['workers'] != workers:
        yield f'expected workers={workers}, got {result["workers"]}'
    actual = result['coverage']
    expected = WORLD_BASELINE if control is None else control
    for key, value in expected.items():
        if actual.get(key) != value:
            yield f'{key} expected {value}, got {actual.get(key, "missing")}'
    if control is not None:
        for key in actual.keys() - control.keys():
            yield f'unexpected {key}={actual[key]}'
    else:
        for key in ('scenery_sha256', 'water_sha256'):
            digest = actual.get(key, '')
            if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
                yield f'invalid or missing {key}'
        if actual.get('gil') != int(getattr(sys, '_is_gil_enabled', lambda: True)()):
            yield 'child GIL mode differs from parent'
    if 'error' in result:
        return
    m = result['metrics']
    required = ['wall', 'terrain', 'scenery', 'decode', 'apply', 'rss', 'peak', 'private',
                'collections', 'pause', 'longest', 'outstanding']
    for phase in ('terrain', 'scenery'):
        required.extend(f'{phase}_{key}' for key in ('wait', 'merge', 'publish'))
        if workers:
            required.extend((f'{phase}_busy', f'{phase}_cpu'))
    for key in required:
        value = m[key]
        if value is None and key in ('rss', 'peak', 'private') and sys.platform != 'win32':
            continue
        if value is None or not isfinite(value) or value < 0 or (
                key in ('wall', 'terrain', 'scenery') and value == 0):
            yield f'invalid {key}={value}'
    if not (1 if workers else 0) <= m['outstanding'] <= workers * JOBS_PER_WORKER:
        yield f'invalid outstanding job count {m["outstanding"]}'


def aggregate_metrics(runs):
    from statistics import median

    def column(key):
        values = [run[key] for run in runs]
        if None in values:
            return None
        return max(values) if key == 'outstanding' else median(values)

    return {key: column(key) for key in runs[0]}


def mib(value):
    return '-' if value is None else f'{value / 1048576:.2f}'


def utilisation(report, rows):
    print('\nMedian worker utilisation and coordinator wall times', file=report)
    print('workers variant     phase       busy_%   cpu_%     wait_ms    merge_ms  publish_ms', file=report)
    for (n, variant), m in rows.items():
        for phase in ('terrain', 'scenery'):
            usage = (f'{m[phase + "_busy"]:7.1f} {m[phase + "_cpu"]:7.1f}' if n else '      -       -')
            times = ' '.join(f'{m[phase + "_" + key]:11.3f}' for key in ('wait', 'merge', 'publish'))
            print(f'{n:7} {variant:11} {phase:10} {usage} {times}', file=report)

def comparison_summary(samples, repeat, report):
    from itertools import pairwise

    def show(line):
        print(line, file=report)
        print(line)

    valid = {n: runs for n, runs in samples.items() if len(runs) == repeat}
    if len(valid) != len(samples):
        excluded = ', '.join(str(n) for n in samples if n not in valid)
        show(f'Excluded workers (invalid or incomplete): {excluded}')
    if 0 not in valid:
        show('No ranking. Sequential control invalid or incomplete.')
        return

    rows = {n: aggregate_metrics(runs) for n, runs in valid.items()}
    control = rows[0]
    print(f'Valid configurations by median preparation time (repeats={repeat}). '
          'Jobs shows the maximum outstanding across runs.', file=report)
    print('workers   wall_s  speedup  terrain_s  scenery_s  RSS_MiB peak_MiB private_MiB   GC  pause_ms '
          'max_gc_ms jobs', file=report)
    for n in sorted(rows, key=lambda n: rows[n]['wall']):
        m = rows[n]
        print(f'{n:7} {m["wall"]/1000:8.3f} {control["wall"]/m["wall"]:7.2f}x '
              f'{m["terrain"]/1000:10.3f} {m["scenery"]/1000:10.3f} '
              f'{mib(m["rss"]):>8} {mib(m["peak"]):>8} {mib(m["private"]):>11} '
              f'{m["collections"]:4g} {m["pause"]:9.3f} {m["longest"]:9.3f} {m["outstanding"]:4}',
              file=report)

    utilisation(report, {(n, "standard"): row for n, row in rows.items()})

    def cost(key):
        a, b = best[key], control[key]
        return 'unavailable' if None in (a, b) else f'{mib(a)} ({(a-b)/1048576:+.2f}) MiB'

    fastest = min(rows, key=lambda n: rows[n]['wall'])
    best = rows[fastest]
    show(f'Fastest valid: workers={fastest}, {best["wall"]/1000:.3f} s, '
         f'{control["wall"]/best["wall"]:.2f}x sequential. '
         f'Retained RSS {cost("rss")}, peak RSS {cost("peak")} vs sequential.')
    # Compare adjacent valid counts in worker order, independent of the ranking.
    steps = []
    previous = None
    for low, high in pairwise(sorted(rows)):
        gain = (rows[low]['wall'] - rows[high]['wall']) / (high - low)
        note = ''
        if gain <= 0:
            note = ' slower' if gain < 0 else ' flat'
        elif previous is not None and gain < previous:
            note = ' diminishing'
        steps.append(f'{low}->{high} {gain/1000:+.3f}{note}')
        previous = gain
    if steps:
        show('Seconds saved per additional worker: ' + ', '.join(steps))


def phase_summary(samples, repeat, report, phase, variants):
    def show(line):
        print(line)
        print(line, file=report)

    baseline = variants[0]
    decoding = phase == 'decoding'
    if decoding:
        title = 'Stage 7D medians versus Stage 7C'
        phase = 'scenery'
    else:
        title = 'Stage 7B medians versus Stage 7A' if phase == 'scenery' else 'Stage 7A medians versus Stage 6'
    other = 'terrain' if phase == 'scenery' else 'scenery'
    show(f'{title} at the same worker count. Positive values indicate time saved.')
    print(f'Decode and apply are summed exclusive {phase} ms, including overlapping worker activity.', file=report)
    extra = ' combined_ms' if decoding else ''
    if decoding:
        print('Combined is the median of per-run decode plus application work. '
              'Dashes indicate interleaved operations. Rank by elapsed world time.', file=report)
    print(f'workers variant       wall_s wall_saved_s {phase}_s {phase}_saved_s decode_ms  apply_ms{extra} {other}_s '
          'RSS_MiB peak_MiB private_MiB   GC  pause_ms max_gc_ms jobs', file=report)
    rows = {}
    for n in PHASE_WORKERS:
        if len(samples[n, baseline]) != repeat or (not decoding and len(samples[0, baseline]) != repeat):
            show(f'workers={n} no comparison due to invalid {baseline} control')
            continue
        for variant in variants:
            runs = samples[n, variant]
            if len(runs) != repeat:
                show(f'workers={n} {variant} excluded due to invalid or incomplete runs')
                continue
            m = rows[n, variant] = aggregate_metrics(runs)
            base = rows[n, baseline]
            wall_saved = (base['wall'] - m['wall']) / 1000
            phase_saved = (base[phase] - m[phase]) / 1000
            split = f'{m["decode"]:9.2f} {m["apply"]:9.2f}'
            if decoding:
                if variant in DEFERRED_DECODERS:
                    split = f'{"-":>9} {"-":>9}'
                split += f' {m["combined"]:11.2f}'
            print(f'{n:7} {variant:11} {m["wall"]/1000:8.3f} {wall_saved:+12.3f} '
                  f'{m[phase]/1000:9.3f} {phase_saved:+15.3f} '
                  f'{split} {m[other]/1000:9.3f} '
                  f'{mib(m["rss"]):>7} {mib(m["peak"]):>8} {mib(m["private"]):>11} '
                  f'{m["collections"]:4g} {m["pause"]:9.3f} {m["longest"]:9.3f} '
                  f'{m["outstanding"]:4}', file=report)
            if variant != baseline:
                note = ' (slower world)' if decoding and wall_saved < 0 else ''
                print(f'workers={n} {variant:11} saved {wall_saved:+.3f} s world, '
                      f'{phase_saved:+.3f} s {phase}{note}')
        if decoding:
            best = min((key for key in rows if key[0] == n), key=lambda key: rows[key]['wall'])
            m = rows[best]
            show(f'Fastest valid: workers={n} {best[1]}, {m["wall"]/1000:.3f} s, '
                 f'saved {(base["wall"] - m["wall"])/1000:+.3f} s world, '
                 f'{(base["scenery"] - m["scenery"])/1000:+.3f} s scenery. '
                 f'RSS {mib(m["rss"])}, peak {mib(m["peak"])}, private {mib(m["private"])} MiB.')
    if rows:
        utilisation(report, rows)


def merge_summary(samples, repeat, report):
    def show(line):
        print(line)
        print(line, file=report)

    def memory(key, row, base):
        value, before = row[key], base[key]
        if value is None or before is None:
            return 'unavailable'
        return f'{mib(value)} ({(value-before)/1048576:+.2f}) MiB'

    show('Stage 7C medians vs Stage 7B at matching workers. Positive savings mean less time.')
    print('Combined merge is the median of per-run sums. Times overlap worker execution.', file=report)
    print('workers variant       wall_s wall_saved_s terrain_s scenery_s terrain_merge_ms '
          'scenery_merge_ms combined_merge_ms merge_saved_ms RSS_MiB peak_MiB private_MiB '
          '  GC  pause_ms max_gc_ms jobs', file=report)
    rows = {}
    for n in PHASE_WORKERS:
        if len(samples[n, 'stage7b']) != repeat:
            show(f'workers={n} no comparison due to invalid Stage 7B control')
            continue
        valid = {name: aggregate_metrics(samples[n, name]) for name in MERGE_VARIANTS
                 if len(samples[n, name]) == repeat}
        base = valid['stage7b']
        for name in MERGE_VARIANTS:
            if name not in valid:
                show(f'workers={n} {name} excluded due to invalid or incomplete runs')
                continue
            m = rows[n, name] = valid[name]
            saved = (base['wall'] - m['wall']) / 1000
            merge = base['combined_merge'] - m['combined_merge']
            print(f'{n:7} {name:11} {m["wall"]/1000:8.3f} {saved:+12.3f} '
                  f'{m["terrain"]/1000:9.3f} {m["scenery"]/1000:9.3f} '
                  f'{m["terrain_merge"]:16.3f} {m["scenery_merge"]:16.3f} '
                  f'{m["combined_merge"]:17.3f} {merge:+14.3f} '
                  f'{mib(m["rss"]):>7} {mib(m["peak"]):>8} {mib(m["private"]):>11} '
                  f'{m["collections"]:4g} {m["pause"]:9.3f} {m["longest"]:9.3f} '
                  f'{m["outstanding"]:4}', file=report)
            if saved < 0 or merge < 0:
                note = 'faster merge but slower world' if saved < 0 < merge else 'regression'
                show(f'workers={n} {name} {note}, saved {saved:+.3f} s world, {merge:+.3f} ms merge')
        fastest = min(valid, key=lambda name: valid[name]['wall'])
        best = valid[fastest]
        show(f'Fastest valid: workers={n} {fastest}, {best["wall"]/1000:.3f} s, '
             f'saved {(base["wall"]-best["wall"])/1000:+.3f} s world, '
             f'{base["combined_merge"]-best["combined_merge"]:+.3f} ms merge. '
             f'RSS {memory("rss", best, base)}, peak {memory("peak", best, base)}, '
             f'private {memory("private", best, base)}.')
    if rows:
        utilisation(report, rows)


def compare_world(directory, report, repeat, phase):
    directory = directory.resolve()
    if phase == 'workers':
        cases = [(n, 'standard') for n in WORKER_COUNTS]
        title = 'Stage 7E production worker comparison'
    else:
        variants, title = {
            'terrain': (TERRAIN_VARIANTS, 'Stage 7A terrain comparison'),
            'scenery': (SCENERY_VARIANTS, 'Stage 7B scenery comparison'),
            'decoding': (DECODING_VARIANTS, 'Stage 7D scenery decoding comparison'),
            'merge': (MERGE_VARIANTS, 'Stage 7C collision merge comparison'),
        }[phase]
        cases = [(n, variant) for n in PHASE_WORKERS for variant in variants]
    samples = {case: [] for case in cases}
    control = None
    print(f'{title}, repeats={repeat}\n{sys.executable}\nCache {directory}', file=report)
    if phase == 'workers':
        print('Standard production loader with Stage 7D cursor decoding. Explicit worker counts '
              'bypass automatic selection. Zero runs sequentially. Speedup uses the current '
              'sequential median.', file=report)
    elif phase == 'decoding':
        print('stage7c = previous reader, cursor = Stage 7D production, grouped = packed ID runs, '
              'streamed = one run at a time, fused = apply directly from bytes.', file=report)
        print('All cases count walls during insertion instead of rescanning decoded tuples. '
              'Use the Stage 7C control from this run. Scenery elapsed includes all decoding, '
              'application, checks, merging and publication.', file=report)
    elif phase == 'merge':
        print('stage7b = previous loader, skip_zero = skip existing zero masks, packed = whole-zone OR, '
              'packed_zero = Stage 7C production, disjoint = bulk transfer '
              'for disjoint batches, merge_all = disjoint plus packed_zero.', file=report)
    elif phase == 'scenery':
        print('stage7a = previous loader, definitions = ID runs and placement loop, collision = combined '
              'static masks, index = packed record writes, combined = Stage 7B production.', file=report)
    elif phase == 'terrain':
        print('stage6 = previous loader, decode = flat decoder only, apply = zone writes only, '
              'both = Stage 7A production terrain.', file=report)
    print('Wall times exclude child startup and checksums. Worker and coordinator times overlap.', file=report)
    print('PASS requires full revision 243 coverage, accepted Stage 5/6 hashes and agreement with the first '
          'sequential run on every count and all three hashes.', file=report)
    if getattr(sys, '_is_gil_enabled', lambda: True)():
        warning = 'Warning: GIL enabled. Use py -V:3.15t for free-threaded scaling.'
        print(warning)
        print(warning, file=report)

    def checked_trial(n, variant, label):
        print(label, end=' ... ', flush=True)
        print(f'\n{label}', file=report, flush=True)
        try:
            result = run_trial(directory, n, variant)
            print(f'pid={result["pid"]}\n{result["detail"]}', file=report)
            errors = list(trial_errors(result, n, control))
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError) as exc:
            errors = [f'{type(exc).__name__}: {exc}']
        if errors:
            print('INVALID -', errors[0])
            for error in errors:
                print('INVALID -', error, file=report, flush=True)
            return None
        return result

    for i in range(repeat):
        for n, variant in (cases if i % 2 == 0 else reversed(cases)):
            label = f'Run {i+1}/{repeat} workers={n}'
            if phase != 'workers':
                label += f' variant={variant}'
            result = checked_trial(n, variant, label)
            if result is None:
                if control is None:
                    print('No ranking. Sequential control failed.', file=report)
                    print('No ranking. Sequential control failed.')
                    return 1
                continue
            if control is None:
                control = result['coverage']
            metrics = result['metrics']
            if phase == 'decoding':
                metrics['combined'] = metrics['decode'] + metrics['apply']
            if phase == 'merge':
                metrics['combined_merge'] = metrics['terrain_merge'] + metrics['scenery_merge']
            samples[n, variant].append(metrics)
            message = f'PASS {metrics["wall"]/1000:.3f} s'
            print(message, file=report, flush=True)
            print(message)
    print(file=report)
    if phase == 'workers':
        comparison_summary({n: samples[n, 'standard'] for n in WORKER_COUNTS}, repeat, report)
    elif phase == 'merge':
        merge_summary(samples, repeat, report)
        result = checked_trial(4, 'structure', 'Stage 7B structural counts (4 workers, excluded from timings)')
        if result is None:
            return 1
        print('PASS', file=report)
        print('PASS')
    else:
        phase_summary(samples, repeat, report, phase, variants)
    return int(any(len(runs) != repeat for runs in samples.values()))


def world_main(argv):
    import argparse
    from config import LOGS_DIR
    from engine.map.map_loader import MAX_WORLD_WORKERS

    parser = argparse.ArgumentParser(prog='gc_probe.py world',
                                     description='Offline static map diagnostic')
    parser.add_argument('--cache', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--compare-decoding', dest='compare', action='store_const', const='decoding',
                      help='compare Stage 7C and scenery decoding candidates at 0 and 4 workers')
    mode.add_argument('--compare-merge', dest='compare', action='store_const', const='merge',
                      help='compare Stage 7B collision merging and candidates at 0 and 4 workers')
    mode.add_argument('--compare-scenery', dest='compare', action='store_const', const='scenery',
                      help='compare individual and combined scenery changes with Stage 7A at 0 and 4 workers')
    mode.add_argument('--compare-terrain', dest='compare', action='store_const', const='terrain',
                      help='compare Stage 6, flat decode, zone application and both at 0 and 4 workers')
    mode.add_argument('--compare-workers', dest='compare', action='store_const', const='workers',
                      help='compare 0, 1, 2, 4, 6, 8 and 12 workers in separate processes')
    mode.add_argument('--workers', type=int, default=0,
                      help='bounded world preparation threads (0 keeps direct sequential loading)')
    parser.add_argument('--collision-runs', type=int, default=0, metavar='N',
                        help='repeat each collision and routing workload N times after world reporting')
    parser.add_argument('--repeat', type=int, metavar='N', help='repeat the comparison N times')
    parser.add_argument('--_trial', choices=('standard', *TERRAIN_VARIANTS, *SCENERY_VARIANTS,
                                             *MERGE_VARIANTS, *DECODING_VARIANTS, 'structure'),
                        help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not 0 <= args.workers <= MAX_WORLD_WORKERS:
        parser.error(f'--workers must be between 0 and {MAX_WORLD_WORKERS}')
    if args.collision_runs < 0:
        parser.error('--collision-runs must be nonnegative')
    compare = args.compare
    if args.repeat is not None and (not compare or args.repeat < 1):
        parser.error('--repeat requires a comparison and a positive count')
    if compare and (args.collision_runs or args._trial):
        parser.error('use comparisons separately from individual diagnostics')
    if args._trial:
        import json
        print(json.dumps(world_trial(args.cache, args.workers, args._trial)))
        return 0
    prefix = 'gc-world-compare' if compare else 'gc-world'
    if compare in ('terrain', 'scenery', 'merge', 'decoding'):
        prefix += '-' + compare
    path = Path(LOGS_DIR) / f'{prefix}-{datetime.now():%Y%m%d-%H%M%S-%f}-{os.getpid()}.txt'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as report:
        print(f'World report: {path}', flush=True)
        try:
            if compare:
                result = compare_world(args.cache, report, args.repeat or 1, compare)
            else:
                result = WorldProbe().run(args.cache, report, args.collision_runs, args.workers)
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
