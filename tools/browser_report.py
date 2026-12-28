"""Reduce bounded browser events off the game loop. All times in milliseconds."""

from collections import Counter, defaultdict, deque
from math import ceil, isfinite

from tools.browser_summary import MAP_TOTALS, map_evidence


class Samples:
    """Exact tails for short sessions. Longer sessions retain counts and a labelled window."""

    def __init__(self, capacity=120_000):
        self.values = deque(maxlen=capacity)
        self.total = 0
        self.maximum = 0
        self.over = {str(t): 0 for t in (16.67, 33.33, 50, 100)}

    def add(self, value):
        if value is None or value < 0 or not isfinite(value):
            return
        self.values.append(value)
        self.maximum = max(self.maximum, value)
        self.total += 1
        for threshold in self.over:
            self.over[threshold] += value > float(threshold)

    def summary(self):
        values = sorted(self.values)
        n = len(values)
        return dict(count=self.total, window=n, small=n < 100, above=self.over,
                    max=self.maximum if n else None,
                    **{f"p{p}": values[ceil(n * p / 100) - 1] if n else None for p in (50, 95, 99)})


class Worker:
    """Replies arrive in finish order. Overlapping work counts once toward occupancy."""

    def __init__(self):
        self.spans = []
        self.effort = 0
        self.clock = None
        self.busy = 0
        self.truncated = False

    def record(self, sent, start, finish, received):
        effort = finish - start
        if effort < 0:
            return
        self.effort += effort
        # The true offset lies between the two one-way bounds. Keep the tightest exchange.
        lower, upper = finish - received, start - sent
        if upper >= lower and (not self.clock or upper - lower < self.clock["uncertaintyMs"] * 2):
            self.clock = dict(offsetMs=(lower + upper) / 2, uncertaintyMs=(upper - lower) / 2)
        while self.spans and self.spans[-1][1] >= start:
            a, b = self.spans.pop()
            self.busy -= b - a
            start, finish = min(start, a), max(finish, b)
        self.busy += finish - start
        self.spans.append((start, finish))
        if len(self.spans) > 8192:
            del self.spans[:4096]
            self.truncated = True

    def summary(self, window):
        return dict(busyMs=self.busy, effortMs=self.effort, clock=self.clock,
                    occupancy=self.busy / window if window and not self.truncated else None,
                    truncated=self.truncated)


class Page:
    def __init__(self):
        self.samples = defaultdict(Samples)
        self.counts = Counter()
        self.peaks = Counter()
        self.map_totals = Counter(replies=0)
        self.workers = defaultdict(Worker)
        self.trace = deque(maxlen=12000)
        self.transitions = deque(maxlen=512)
        self.frames = deque(maxlen=1200)
        self.settings = deque(maxlen=64)
        self.pending = {}
        self.requests = {}
        self.evicted = set()
        self.views = {}
        self.paths = deque(maxlen=512)
        self.start = self.last = self.held = None
        self.grid = None
        self.seq = self.dropped = 0
        self.final = False

    def batch(self, data):
        if data["seq"] != self.seq + 1:
            self.counts["sequenceGaps"] += 1
        self.seq, self.dropped, self.final = data["seq"], data["dropped"], data["final"]
        for event in data["batch"]:
            self.add(event)

    def sample(self, name, value):
        if value is not None:
            self.samples[name].add(value)

    def metrics(self, event):
        for name, value in event.get("counts", {}).items():
            if name in ("range.pending", "range.active", "chunk.retainedBytes", "shared.gridBytes",
                        "model.retained", "storage.completedRecords"):
                self.peak(name, value)
            else:
                self.counts[name] += value
        for name, value in event.get("times", {}).items():
            self.sample("phase." + name, value)

    def peak(self, name, value):
        if value is not None:
            self.peaks[name] = max(self.peaks[name], value)

    def frame(self, event):
        state, t = event["state"], event["t"]
        self.frames.append(event)
        self.counts["frame." + state] += 1
        if event.get("idle"):
            self.counts["frame.idle"] += 1
        if not event["active"]:
            self.counts["frame.background"] += 1
        else:
            self.sample("callbackGap", event.get("gap"))
            self.sample("renderSpacing", event.get("spacing"))
            self.sample("submit." + state, event.get("cpu"))
        if state == "held" and self.held is None:
            self.held = t
        if state in ("draw", "masked") and self.held is not None:
            self.sample("hold", t - self.held)
            self.held = None

    def job(self, event, request):
        kind, t, key = event["type"], event["t"], event["id"]
        if kind == "queue":
            self.pending[key] = event
            self.peak("queueDepth", event["depth"])
            if request:
                if len(request["jobs"]) >= 64:
                    request["jobs"].pop(0)
                    self.counts["attemptOverflow"] += 1
                    request["attemptsLost"] = True
                attempt = dict(id=key, op=event["op"], queued=t)
                if event["op"] == "map":
                    attempt.update({k: event[k] for k in ("snapshot", "attempt", "plane", "partial") if k in event})
                if event.get("effective"):
                    attempt["queuedAs"] = event["effective"]
                request["jobs"].append(attempt)
            return
        previous = self.pending.pop(key, None)
        op = event.get("op")
        # Abort rejects the caller before the worker acknowledges cancellation.
        # Attach late evidence to the bounded history even if the trace rolls over.
        if op == "map" and not request and event.get("parent") is not None:
            request = next((r for r in reversed(self.paths) if r["id"] == event["parent"]), None)
        if request:
            attempt = next((job for job in reversed(request["jobs"]) if job["id"] == key), None)
            if attempt:
                attempt[kind] = t
                if kind == "queueEnd":
                    attempt["cancelReason"] = event.get("reason")
                if kind == "send":
                    attempt["worker"] = event.get("worker")
                    if event.get("effective"):
                        attempt.update(dispatchedAs=event["effective"], dispatchGrid=event.get("grid"))
                if kind == "reply" and "received" in event:
                    attempt["effortMs"] = event["sent"] - event["received"]
                    if op == "map":
                        attempt["mapEvidence"] = map_evidence(event)
        if kind == "send":
            self.pending[key] = event
            if previous:
                priority = request["priority"] if request else "other"
                self.sample(f"queue.{priority}.{op}", t - previous["t"])
        elif kind == "reply":
            if op == "map":
                self.map_totals["replies"] += 1
                self.map_totals.update({k: v for k, v in event.get("counts", {}).items() if k in MAP_TOTALS})
            self.metrics(event)
            self.metrics(event.get("outside", {}))
            for flag in ("late", "overlap", "failed"):
                if event.get(flag):
                    self.counts[flag] += 1
            if previous and "received" in event:
                sent, received = previous["epoch"], event["epoch"]
                begin, end = event["received"], event["sent"]
                self.workers[event["worker"]].record(sent, begin, end, received)
                self.sample("roundTrip." + op, t - previous["t"])
                self.sample("worker." + op, end - begin)
                self.sample("messageAndScheduling." + op, received - sent - (end - begin))
                if sent <= begin <= end <= received:
                    self.sample("workerInbound." + op, begin - sent)
                    self.sample("pageInbound." + op, received - end)
                else:
                    self.counts["unalignedClocks"] += 1
            else:
                self.counts["unpaired"] += 1
            if request and "end" not in request:
                request["cache"].update({k: v for k, v in event.get("counts", {}).items()
                                         if k.startswith(("mesh.", "source.", "range.", "sparseWait."))})
        if kind in ("send", "reply"):
            for name, amount in event.get("bytes", {}).items():
                self.counts[f"{kind}.{op}.{name}"] += amount
                self.peak(f"{kind}.{name}", amount)

    def transition(self, event):
        kind, t = event["type"], event["t"]
        if kind == "grid":
            if self.grid:
                self.grid["status"] = "superseded"
            self.grid = dict(event, status="unfinished", dependencies=[], lastRequired=None)
            self.transitions.append(self.grid)
            self.counts["resident"] += len(event["resident"])
            self.counts["transitions"] += 1
            return
        grid = self.grid
        if not grid or grid["id"] != event["id"]:
            return
        elapsed = t - grid["t"]
        grid[kind + "Ms"] = elapsed
        if kind == "unfinished":
            grid["status"] = event["reason"]
            self.grid = None
        elif kind == "publish":
            grid["missing"] = event["missing"]
            if "retained" in event:
                self.peak("retainedSquares", event["retained"])
                self.peak("retainedMeshBytes", event["retainedBytes"])
        elif kind in ("playerDraw", "viewDraw"):
            self.sample(kind, elapsed)
            if kind == "viewDraw":
                grid["status"] = "drawn"
                grid["camera"] = [event["yaw"], event["pitch"], event["zoom"]]
                grid["resolutionScale"] = event.get("resolutionScale")
                self.peak("residentMeshEstimate", event["residentBytes"])
                self.grid = None

    def add(self, event):
        kind, t = event["type"], event["t"]
        if self.start is None:
            self.start = t
        self.last = t
        self.counts[kind] += 1
        if kind == "frame":
            self.frame(event)
            return
        if kind == "sample":
            self.metrics(event)
            self.peak("performance.memory.usedJSHeapSize", event.get("heap"))
            if event.get("hidden") or not event.get("focus", True):
                self.counts["backgroundSamples"] += 1
                if self.held is not None:
                    self.counts["interruptedHolds"] += 1
                    self.held = None
        if kind in ("settings", "pool", "browser", "storage", "policy"):
            self.settings.append(event)
        self.trace.append(event)
        self.counts["traced"] += 1
        if kind in ("grid", "publish", "playerDraw", "viewDraw", "unfinished"):
            self.transition(event)
            return
        if kind == "view":
            self.views[event["id"]] = event
        if kind in ("instanceDraw", "viewEnd"):
            view = self.views.get(event.get("id"))
            if view:
                self.sample(view["mode"] + "." + kind, t - view["t"])
                if kind == "instanceDraw" or view["mode"] != "instance" or not event.get("installed"):
                    self.views.pop(event["id"])
        if kind == "request":
            if any(other["key"] == event["key"] and other.get("revision") == event.get("revision")
                   and other.get("mode") == event.get("mode") for other in self.requests.values()):
                self.counts["duplicateRequest"] += 1
            self.requests[event["id"]] = dict(event, jobs=[], cache={}, returnAfterEviction=event["key"] in self.evicted)
        if kind == "evict":
            self.evicted.add(event["key"])
            if event.get("retained"):
                self.counts["retained.release"] += 1
                self.counts["retained.releaseBytes"] += event.get("bytes") or 0
        request = self.requests.get(event.get("parent") or event.get("id"))
        if kind in ("send", "reply", "queue", "queueEnd", "workerEnd"):
            self.job(event, request)
        if kind == "recent":
            self.counts["recent." + event["outcome"]] += 1
        if kind == "longTask":
            self.sample("longTask", event["duration"])
        if kind in ("slice", "applied", "abandoned"):
            self.sample(kind, event.get("ms"))
            self.counts[kind + ".bytes"] += event.get("bytes", 0)
        if kind == "minimap":
            self.peak("liveMinimapUrls", event["live"])
        if request:
            if kind == "uploadBlocked":
                request["blocked"] = {k: event[k] for k in ("gate", "player", "key", "blocker", "grid") if k in event}
                request["blocked"]["afterMs"] = t - request["t"]
            if kind in ("uploadQueue", "prepare", "install") and event.get("effective"):
                request.setdefault(kind + "As", event["effective"])
                if kind == "install":
                    request["installGrid"] = event["grid"]
            if kind == "install" and "id" in event:
                request["installedJob"] = event["id"]
            if kind == "prepare" and "prepare" not in request:
                self.counts["geometryBytes"] += event["bytes"]
                if "uploadQueue" in request:
                    self.sample("uploadWait", t - request["uploadQueue"])
            if kind in ("materialsStart", "materialsReady", "uploadQueue", "prepare", "install", "reuse"):
                request.setdefault(kind, t)
            if kind == "terminal":
                self.complete(request, event)
        for mapping in (self.pending, self.requests, self.views):
            if len(mapping) > 4096:
                mapping.pop(next(iter(mapping)))
                self.counts["correlationOverflow"] += 1

    def complete(self, request, event):
        self.requests.pop(request["id"])
        key, reason = request["key"], event["reason"]
        self.counts["terminal." + reason] += 1
        self.paths.append(dict(**request, end=event["t"], reason=reason))
        if reason != "ready":
            return
        self.evicted.discard(key)
        cache = request["cache"]
        outcome = ("reuse" if "reuse" in request else "restored" if cache.get("mesh.accepted") else
                   "sourceHit" if cache.get("source.hit") else "bothMiss" if cache.get("mesh.miss")
                   and (cache.get("source.miss") or cache.get("source.build")) else "other")
        self.counts["path." + outcome] += 1
        if request["returnAfterEviction"]:
            self.counts["evictedReturn"] += 1
        self.sample("request." + outcome, event["t"] - request["t"])
        grid = self.grid
        if grid and key in grid["required"] and (request["transition"] == grid["id"] or request["id"] in grid["carried"]):
            if len(grid["dependencies"]) < 128:
                grid["dependencies"].append(request["id"])
            # Latest completing required request is a lower bound on the blocking path.
            # Keep milestones relative to the grid, including negative times for carried jobs.
            grid["lastRequired"] = dict(id=request["id"], key=key, path=outcome, jobs=[j["id"] for j in request["jobs"]],
                                        evicted=request["returnAfterEviction"],
                                        offsets={k: request[k] - grid["t"] for k in
                                                 ("t", "materialsReady", "uploadQueue", "prepare", "install", "reuse")
                                                 if k in request})

    def summary(self):
        window = self.last - self.start if self.last is not None else 0
        return dict(windowMs=window, batches=self.seq, final=self.final, dropped=self.dropped,
                    lostTrace=self.counts["traced"] - len(self.trace),
                    lostTransitions=self.counts["transitions"] - len(self.transitions),
                    lostFrames=self.counts["frame"] - len(self.frames),
                    openJobs=len(self.pending), openRequests=len(self.requests), openHold=self.held is not None,
                    settings=list(self.settings), counts=dict(self.counts), peaks=dict(self.peaks),
                    mapTotals=dict(self.map_totals),
                    ms={name: samples.summary() for name, samples in self.samples.items()},
                    workers={k: worker.summary(window) for k, worker in self.workers.items()},
                    requests=list(self.paths), transitions=list(self.transitions), trace=list(self.trace), frames=list(self.frames))
