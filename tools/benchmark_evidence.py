"""Benchmark recipes and offline evidence checks. Never load or execute code from a ZIP."""

import gzip
from hashlib import sha1, sha256
import json
import zipfile

DRIVER = ("browser_probe.py", "tests/__init__.py", "tests/test_web_welcome_login.py",
          "tools/__init__.py", "tools/browser_test_config.py", "tools/browser_probe.mjs",
          "tools/browser_report.py", "tools/browser_summary.py", "tools/scene_hooks.py",
          "tools/scene_browser.py", "tools/scene_transitions.py", "tools/scene_probe.py", "tools/verify.py",
          "tools/benchmark_capture.py", "tools/benchmark_evidence.py", "tools/benchmark.py",
          "tools/benchmark_observer.py", "tools/benchmark_analysis.py", "tools/benchmark_stats.py")

MODES = ("quick", "compare", "full", "calibration")
MODE_DRIVER = (*DRIVER, "tools/benchmark_modes.py")
READY_DRIVER = (*MODE_DRIVER, "tools/benchmark_ready.py")
WORKING_DRIVER = (*READY_DRIVER, "tools/benchmark_working.py")

CACHE_DIGEST = "51380c194d671aea6f3bb26cc436f286d516d669d610db3d811ea95c5a76bd6c"
FIXED = "6b8bca7e28efd729df045d7c4552d8cee1153404"
RETRY = "75aa1b2d177d6094c2900ac70033f5705bd0633f"
TREE_DIGEST = "9a889ef4169b92260e3a759c6baeeb24bf3514b1421d77eaebc2dc0564b631b9"
PLAN = [(FIXED, "natural"), (FIXED, "natural"), (RETRY, "natural"), (RETRY, "healthy")]
STILLS = ("target", "replacement", "deleted", "retry")

REQUIRED = ("/game/OsrsClient.js", "/game/OsrsClientApp.js", "/scene.js",
            "/render/render/map.js", "/game/worker/RenderDataWorker.js",
            "/game/worker/RenderDataWorkerPool.js", "/render/render/interact/check.js")


def blob_id(data):
    return sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def journey(visit, case, *, edit=False):
    """Reconstruct each required interaction from the menu, packet and server state."""
    check(visit["case"] == case and visit["group"] == "reconnect" and visit["target"] == 2732,
          "Wrong visit")
    check(not visit["errors"], "Page error")
    logins = visit["logins"]
    check([x[1] for x in logins] == ([False] if edit else [False, True]), "Incomplete same-tab return")
    walks = [("", visit)]
    positions = [[3222, 3218, 0]]
    if edit:
        check("retry" not in visit and "logout" not in visit, "Unexpected reconnect")
    else:
        check(visit["logout"] and not visit["retry"]["closed"], "Incomplete same-tab return")
        walks.append(("retry-", visit["retry"]))
        positions.extend([[3212, 3428, 0], [3220, 3218, 0], [3222, 3218, 0]])
    check(not visit.get("npcOptions") and len(visit["walks"]) == len(walks), "Unexpected interaction")
    samples = [x for x in visit["actions"] if x["action"] == "position"]
    check([x["pos"] for x in samples] == positions, "Server destinations")
    rows = []
    for i, (prefix, part) in enumerate(walks):
        stamp = visit["walks"][i][0]
        check(logins[i][0] < stamp and (i + 1 == len(logins) or stamp < logins[i + 1][0]),
              "Walk outside its session")
        choice = part["walkChoice"]
        menu = visit["checks"][prefix + "walkMenu"]["menu"]
        row = choice["row"]
        check(0 <= row < len(menu) and menu[row] == ["Walk here", None, 3222, 3218]
              and choice["opcode"] == 23 and choice["plane"] == 0, "Wrong walk menu row")
        check(part["walkRange"] == [i, i + 1] and visit["walks"][i][1:] == [3222, 3218],
              "Missing fresh walk packet")
        rows.append(row)
    # Exact revision-243 bodies for this tile. Return and reconnect can replay the delete.
    add = ["loc_add_change_v3", "6180ac0a6228"]
    change = ["loc_add_change_v3", "6180a304622a"]
    remove = ["loc_del", "2a9e"]
    packets = [p[1:] for p in visit["packets"] if p[1:] in (add, change, remove)]
    check(packets[:4] == [add, add, change, remove], "Missing edit packet")
    events = visit["observed"]["events"]
    check([e[2] for e in events if e[1] == "deliver"] == ([] if case == "natural" else [True]),
          "Wrong delivery intervention")
    adds = [e[2:5] for e in events if e[1] == "decoded"]
    check(adds[:3] == [[2732, 10, 0], [2732, 10, 0], [1187, 10, 2]]
          and any(e[1:] == ["decodedDel", 10, 2] for e in events), "Edit sequence")
    states = [("target", [2732], [10]), ("duplicate", [2732], [10]),
              ("replacement", [1187], [138]), ("deleted", [], [])]
    retry, epochs = len(events), None
    if not edit:
        retry = next(i for i, e in enumerate(events) if e[1] == "retry")
        after = events[retry:]
        epoch = next(e[3] for e in after if e[1] == "reinit" and e[2])
        check(any(e[1:] == ["rebound", epoch + 1] for e in after), "Missing pool rebound")
        epochs = [epoch, epoch + 1]
        states.extend([("travel-view", [], []), ("retry", [], [])])
    serials = []
    for tag, ids, rotations in states:
        sample = visit["checks"][tag]
        tile, serial = sample["tile"], sample["serial"]
        check(not sample["masked"] and tile[2:4] == [ids, rotations]
              and sample["desired"] == tile[0], f"Incorrect state at {tag}")
        window = after if tag == "retry" else events[:retry]
        publication = [e[1] for e in window if e[1] in ("install", "draw") and
                       e[-1] == serial and e[2] == tile and e[0] <= sample["t"] + 1]
        check(publication[:2] == ["install", "draw"], f"Missing publication at {tag}")
        serials.append(serial)
    check(serials[0] == serials[1] and all(x < y for x, y in zip(serials[1:], serials[2:])),
          "Unexpected publication order")
    return dict(rows=rows, positionTicks=[s["tick"] for s in (samples if edit else (samples[0], samples[-1]))],
                serials=serials, epoch=epochs)


def add_visit(bundle, folder, index, item, members):
    case = item["case"]
    out = folder / str(index)
    visit = out / f"01-reconnect-{case}-2732"
    paths = [out / "capture.json", visit / "visit.json", visit / "frame-window.json"]
    paths.extend(visit.glob("browser-scene-*-full.json.gz"))
    paths.extend(visit / f"{tag}.png" for tag in STILLS)
    for file in paths:
        if not file.is_file():
            continue
        name = f"{index}/{file.name}"
        data = file.read_bytes()
        members[name] = sha256(data).hexdigest()
        bundle.writestr(name, data)


def pack(folder, manifest):
    """Copy only diagnostic outputs. Profiles, local logs and account files stay outside."""
    path = folder.with_suffix(".zip")
    members = {}
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as bundle:
        for index, item in enumerate(manifest["visits"], 1):
            add_visit(bundle, folder, index, item, members)
        manifest["members"] = members
        if manifest["schema"] in (3, 4, 5, 6, 7):
            from tools.benchmark_analysis import analyse
            report = json.dumps(analyse(bundle, manifest), indent=2, allow_nan=False).encode()
            members["report.json"] = sha256(report).hexdigest()
            bundle.writestr("report.json", report)
        bundle.writestr("manifest.json", json.dumps(manifest, indent=2))
    return path


def browser_record(bundle, index, environment):
    for tag in STILLS:
        with bundle.open(f"{index}/{tag}.png") as image:
            check(image.read(8) == b"\x89PNG\r\n\x1a\n", f"Missing screenshot at {tag}")
    page, = read_report(bundle, index, environment)
    window = json.loads(bundle.read(f"{index}/frame-window.json"))
    check(page["final"] and window["frames"] and len(window["frames"]) == len(page["frames"]),
          "Missing frame window")
    if "fields" in window:
        check(window["frames"] == [[e.get(k) for k in window["fields"]] for e in page["frames"]],
              "Corrupted historical callback window")
    for key in ("dropped", "lostTrace", "lostTransitions", "lostFrames", "openJobs", "openRequests", "openHold"):
        check(not page.get(key), f"Historical collector: {key}")
    for key in ("sequenceGaps", "correlationOverflow"):
        check(not page.get("counts", {}).get(key), f"Historical collector: {key}")
    check({g["distance"] for g in page["transitions"]} == {25}, "Wrong effective grid distance")
    check(any(s["type"] == "settings" and s.get("fpsLimit") == 240 and s.get("dpr") == 1
              and s.get("viewport") == [1000, 640] for s in page["settings"]), "Wrong display settings")
    return len(page["frames"])


def read_report(bundle, index, environment):
    names = [n for n in bundle.namelist() if n.startswith(f"{index}/browser-scene-")
             and n.endswith("-full.json.gz")]
    check(len(names) == 1, "Missing browser report")
    with bundle.open(names[0]) as stream, gzip.GzipFile(fileobj=stream) as compressed:
        raw = compressed.read((64 << 20) + 1)
    check(len(raw) <= 64 << 20, "Browser report too large")
    report = json.loads(raw)
    check(report["environment"] == environment and not report["errors"], "Wrong browser report")
    return report["pages"]


def replay(path):
    """Read inert evidence without a browser, checkout, cache or live imports."""
    with zipfile.ZipFile(path) as bundle:
        names = bundle.namelist()
        check(len(names) == len(set(names)), "Duplicate ZIP member")
        check(sum(i.file_size for i in bundle.infolist()) <= 256 << 20, "Benchmark archive too large")
        manifest = json.loads(bundle.read("manifest.json"))
        if manifest["schema"] not in (6, 7):
            check(manifest["runtime"] == TREE_DIGEST, "Unknown runtime")
        check(set(names) == set(manifest["members"]) | {"manifest.json"}, "Member list differs")
        for name, digest in manifest["members"].items():
            check(sha256(bundle.read(name)).hexdigest() == digest, f"Damaged member {name}")
        if manifest["schema"] in (3, 4, 5, 6, 7):
            from tools.benchmark_analysis import analyse
            result = analyse(bundle, manifest)
            check(result == json.loads(bundle.read("report.json")), "Replayed report differs")
            return result
        shared = manifest["schema"] == 2
        check(manifest["schema"] in (1, 2) and manifest["recipe"] == "healthy-edit-v1",
              "Unknown measurement contract")
        role = "reference" if shared else "commit"
        check([(v[role], v["case"]) for v in manifest["visits"]] == PLAN, "Unexpected schedule")
        if shared:
            check(manifest["lifecycle"] == "shared-world", "Wrong lifecycle")
        end_tick = 0
        results = []
        reference = {}
        for index, item in enumerate(manifest["visits"], 1):
            result = dict(item)
            results.append(result)
            if item["status"] != "recorded":
                continue
            check(manifest["cache"] == CACHE_DIGEST and manifest["driver"]["files"], "Missing input pin")
            info = json.loads(bundle.read(f"{index}/capture.json"))
            env = info["environment"]
            if shared:
                check(env["commit"] == manifest["driver"]["head"] and env["slot"] == index
                      and env["gameplayGC"] == manifest["startupGC"]
                      and 0 <= manifest["preflightMs"] <= manifest["worldReadyMs"]
                      and info["before"] == dict(players=0, collision=0, marker=None)
                      and info["after"] == dict(players=0, collision=0, marker=dict(
                          id=1187, shape=10, angle=2, deleted=True))
                      and end_tick <= item["startTick"] < item["endTick"],
                      "Wrong checkout, slot or world reset")
                end_tick = item["endTick"]
            check(env[role] == item[role] and env["initialSlot"] == [None, None], "Runtime identity or tile")
            check(info["imports"]["game_server"] == "game_server.py", "Wrong server import")
            case = item["case"]
            flags = list(info["results"][f"01-reconnect-{case}-2732"]["flags"])
            result["flags"] = flags
            try:
                actors = env["initialActors"]
                check(actors["players"] == 0 and actors["npcs"] > 0, "Wrong starting actors")
                check(reference.setdefault("actors", actors) == actors, "Starting population changed")
                check(reference.setdefault("imports", info["imports"]) == info["imports"], "Imports changed")
                result["frames"] = browser_record(bundle, index, env)
                sources = info["sources"]
                changed = reference.setdefault("routes", set(sources)) ^ set(sources)
                if changed:
                    flags.append("Served routes changed against visit 1: " + ", ".join(sorted(changed)))
                if shared and "/game/audio/music/realtime/MusicWorkletProcessor.js" in sources:
                    flags.append("Unexpected title audio worklet")
                for route in REQUIRED:
                    entry = sources[route]
                    check(entry["source"] != entry["served"], f"Missing hook {route}")
                for route, entry in sources.items():
                    for key in ("source", "served"):
                        intervention = key == "served" and route in ("/game/OsrsClient.js", "/scene.js")
                        identity = (route, key, case if intervention else None)
                        check(reference.setdefault(identity, entry[key]) == entry[key],
                              f"Inconsistent {key} {route}")
                visit = json.loads(bundle.read(f"{index}/visit.json"))
                if shared:
                    check(visit["startup"]["titleMuted"] == [True, True], "Title music setting changed")
                    check(visit["tick"] == item["startTick"] and visit["startup"]["devToolsMs"] >= 0
                          and item["endTick"] >= visit["actions"][-1]["tick"], "Invalid visit bounds")
                result.update(journey(visit, case))
            except (ValueError, IndexError, KeyError, StopIteration, TypeError, EOFError, gzip.BadGzipFile) as exc:
                flags.append(f"Evidence mismatch ({type(exc).__name__}) {exc}")
        complete = "failure" not in manifest and all(v["status"] == "recorded" and not v["flags"] for v in results)
        summary = dict(complete=complete, mode=manifest["mode"], failure=manifest.get("failure"),
                       driver=manifest.get("driver", {}).get("head"),
                       preview=bool(manifest.get("driver", {}).get("modified")), visits=results)
        if shared:
            summary.update(lifecycle=manifest["lifecycle"], preflightMs=manifest.get("preflightMs"),
                           worldReadyMs=manifest.get("worldReadyMs"))
        return summary
