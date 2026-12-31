"""Drive only the temporary Edge profile opened for the local edit probe."""

import asyncio
import base64
from contextlib import asynccontextmanager, nullcontext, suppress
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from websockets.asyncio.client import connect


def executable():
    if os.name == "nt":
        for key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            root = os.environ.get(key)
            if root:
                path = Path(root) / "Microsoft/Edge/Application/msedge.exe"
                if path.is_file():
                    return path
        raise FileNotFoundError("Microsoft Edge was not found")
    path = Path(os.environ.get("PYTHON_RS_CHROMIUM", ""))
    if not path.is_file():
        raise FileNotFoundError("Set PYTHON_RS_CHROMIUM for a software smoke test")
    return path


class Page:
    """Serial DevTools requests on a single session. Keep only selected game events."""

    def __init__(self, socket, record):
        self.socket = socket
        self.record = record
        self.session = self.game = None
        self.sequence = 0

    def event(self, event):
        if not self.session or event.get("sessionId") != self.session:
            return
        method = event.get("method")
        data = event.get("params", {})
        if method == "Runtime.exceptionThrown":
            details = data["exceptionDetails"]
            self.record["errors"].append(details.get("exception", {}).get("description", details["text"])[:300])
        if method == "Network.webSocketCreated" and data["url"].endswith("/game"):
            self.game = data["requestId"]
        if not self.game or data.get("requestId") != self.game or method not in (
                "Network.webSocketFrameReceived", "Network.webSocketFrameSent"):
            return
        frame = data["response"]
        if frame["opcode"] != 1:
            return
        message = json.loads(frame["payloadData"])
        stamp = round(data["timestamp"] * 1000)
        if method.endswith("Sent"):
            if message.get("type") == "walk":
                self.record["walks"].append([stamp, message.get("x"), message.get("z")])
            elif self.record.get("group") == "transitions" and message.get("type") == "loc_interact":
                self.record.setdefault("locOptions", []).append(
                    [stamp, message.get("id"), message.get("op"), message.get("x"), message.get("z")])
            elif message.get("type") == "npc_interact":
                self.record.setdefault("npcOptions", []).append([stamp, message.get("index"), message.get("op")])
            return
        if self.record.get("group") == "items" and "groundItems" in message:
            logs = [[s["uid"], s["x"], s["z"], s["count"]] for s in message["groundItems"]
                    if s["itemId"] == 1511 and s["level"] == 1]
            self.record.setdefault("logSnapshots", []).append([stamp, logs])
        if "positionTicks" in self.record and message.get("type") == "tick" and "position" in message:
            pos = message["position"]
            self.record["positionTicks"].append([len(self.record["logins"]), message["tick"],
                                                 pos["x"], pos["z"], pos["level"]])
        if message.get("type") == "login_ok":
            welcome = message.get("welcomeScreen")
            if self.record.get("group") == "reconnect":
                self.record.setdefault("logins", []).append([stamp, welcome])
            self.record["welcome"] = welcome
        if self.record.get("group") == "reconnect" and message.get("type") == "logout_response":
            self.record["logout"] = message["payload"].get("success")
        for packet in message.get("serverPackets", []):
            if packet.get("type", "").startswith("loc_"):
                self.record["packets"].append([stamp, packet["type"], base64.b64decode(packet["bytes"]).hex()])

    async def call(self, method, **params):
        self.sequence += 1
        request = dict(id=self.sequence, method=method, params=params)
        if self.session:
            request["sessionId"] = self.session
        async with asyncio.timeout(30):
            await self.socket.send(json.dumps(request))
            while True:
                message = json.loads(await self.socket.recv())
                if message.get("id") == self.sequence:
                    if "error" in message:
                        raise RuntimeError(f"{method} failed: {message['error']}")
                    return message["result"]
                self.event(message)

    async def evaluate(self, expression):
        result = await self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in result:
            raise RuntimeError(str(result["exceptionDetails"])[:500])
        return result["result"].get("value")

    async def wait(self, condition, seconds=30):
        deadline = time.monotonic() + seconds
        while not await self.evaluate(f"Boolean({condition})"):
            if "focus" in self.record and "cadence" in self.record:
                await self.check_focus()
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Waiting for {condition}")
            await asyncio.sleep(.1)

    async def check_focus(self, *, final=False):
        """Use this page's serial CDP connection. Never bring a lost window forward."""
        focus = self.record.get("focus")
        if focus is None:
            return
        sample = """[performance.now(), document.hidden, document.hasFocus(), focusLog]"""
        now, hidden, active, events = await self.evaluate(sample)
        if final:
            focus["final"] = [now, hidden, active, events]
        if not hidden and active and not any(h or not f or name == "blur"
                                             for _, name, h, f in events[focus["seen"]:]):
            focus["seen"] = len(events)
            return
        start = time.monotonic()
        pause = dict(at=now, hidden=hidden, focused=active, events=events, recovered=False)
        focus["pauses"].append(pause)
        print("  Focus lost. Paused. Return to this browser window. This group is excluded.", flush=True)
        stable = None
        try:
            async with asyncio.timeout(focus["timeoutSeconds"]):
                while True:
                    now, hidden, active, events = await self.evaluate(sample)
                    if hidden or not active:
                        stable = None
                    elif stable is None or len(events) != stable[1]:
                        stable = (now, len(events))
                    elif now - stable[0] >= focus["stableMs"]:
                        pause.update(recovered=True, stableFrom=stable[0], until=now, history=events)
                        focus["seen"] = len(events)
                        if final:
                            focus["final"] = [now, hidden, active, events]
                        print("  Focus stable. Finishing checks before any retry.", flush=True)
                        return
                    await asyncio.sleep(.2)
        finally:
            pause["elapsedMs"] = round((time.monotonic() - start) * 1000, 1)

    async def mouse(self, x, y, button=None):
        await self.check_focus()
        await self.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        if button:
            for kind in ("mousePressed", "mouseReleased"):
                await self.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button=button, clickCount=1)

    async def shot(self, path):
        image = await self.call("Page.captureScreenshot", format="png")
        path.write_bytes(base64.b64decode(image["data"]))

    async def login(self):
        self.record["browser"] = await self.call("Browser.getVersion")
        with suppress(RuntimeError):
            gpu = (await self.call("SystemInfo.getInfo"))["gpu"]
            self.record["devices"] = gpu["devices"]
        targets = (await self.call("Target.getTargets"))["targetInfos"]
        target = next((t["targetId"] for t in targets if t["type"] == "page" and t["url"] == "about:blank"), None)
        if not target:
            target = (await self.call("Target.createTarget", url="about:blank"))["targetId"]
        self.session = (await self.call("Target.attachToTarget", targetId=target, flatten=True))["sessionId"]
        await self.call("Runtime.enable")
        await self.call("Page.enable")
        await self.call("Network.enable")
        await self.call("Emulation.setDeviceMetricsOverride", width=1000, height=640, deviceScaleFactor=1, mobile=False)
        await self.call("Page.addScriptToEvaluateOnNewDocument", source="""
            for (const [key, value] of Object.entries({mode:'high',drawDistance:25,fpsLimit:240}))
                localStorage.setItem('rl.config.performance.'+key,value);
            window.focusLog = [];
            for (const name of ['blur','focus','visibilitychange'])
                addEventListener(name, () => focusLog.push([performance.now(),name,document.hidden,document.hasFocus()]));
        """)
        if "startup" in self.record:
            # B1 login may otherwise race the 100 ms title music timer.
            await self.call("Page.addScriptToEvaluateOnNewDocument",
                            source="localStorage.setItem('osrs.titleMusicDisabled', 'true')")
        await self.call("Page.navigate", url="http://localhost:8080/")
        await self.call("Page.bringToFront")
        await self.wait("document.querySelector('#play')?.getClientRects().length", 90)
        if "focus" in self.record:
            await self.check_focus()
            print("  Focus stable. Measuring title cadence.", flush=True)
        elif not await self.evaluate("Array.isArray(window.focusLog) && document.hasFocus()"):
            raise RuntimeError("Could not initialise the focused browser profile")
        if "observer" in self.record:
            # Measure unladen callback cadence before world rendering starts.
            self.record["cadence"] = await self.evaluate("""(async () => {
                const stamps = [];
                for (let i=0; i<32; i++) stamps.push(await new Promise(requestAnimationFrame));
                return stamps;
            })()""")
        await self.submit_login()
        if self.record.get("group") == "return":
            await self.dismiss_welcome()
        await self.wait("window.ev?.some(e=>e[1]==='draw')", 90)

    async def submit_login(self):
        await self.check_focus()
        if "startup" in self.record:
            muted = await self.evaluate("document.querySelector('#title-mute')?.getAttribute('aria-pressed') === 'true'")
            self.record["startup"].setdefault("titleMuted", []).append(muted)
            if not muted:
                raise ValueError("B1 title music setting did not take effect")
        await self.evaluate("""(() => {
            document.querySelector('#play').click();
            document.querySelector('#username').value = 'scene trial';
            document.querySelector('#password').value = 'local-0b-trial';
            document.querySelector('#login-form button[type=submit]').click();
        })()""")

    async def dismiss_welcome(self):
        await self.wait("window.testWidgetRoot?.() === 378 && !document.querySelector('#session').hidden", 90)
        await self.escape()
        await self.wait("window.testWidgetRoot?.() === 161", 60)

    async def escape(self):
        await self.check_focus()
        for kind in ("keyDown", "keyUp"):
            await self.call("Input.dispatchKeyEvent", type=kind, key="Escape", code="Escape", windowsVirtualKeyCode=27)


@asynccontextmanager
async def browser(record, profile=None):
    # Only reuse a directory owned by this run, after the prior process exited.
    with (nullcontext(profile) if profile else TemporaryDirectory(
            prefix="scene-browser-", ignore_cleanup_errors=True)) as directory:
        active = Path(directory) / "DevToolsActivePort"
        active.unlink(missing_ok=True)
        args = [f"--user-data-dir={directory}", "--remote-debugging-port=0", "--no-first-run",
                "--no-default-browser-check", "--disable-sync", "--disable-extensions", "--window-size=1160,820"]
        if os.name != "nt":
            args.extend(["--headless", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        started = time.monotonic()
        process = await asyncio.create_subprocess_exec(str(executable()), *args, "about:blank",
                                                       stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        try:
            async with asyncio.timeout(30):
                while True:
                    if process.returncode is not None:
                        raise RuntimeError("Browser exited during startup")
                    if active.exists():
                        lines = active.read_text().splitlines()
                        if len(lines) == 2:
                            break
                    await asyncio.sleep(.1)
            async with connect(f"ws://127.0.0.1:{int(lines[0])}{lines[1]}", proxy=None,
                               max_size=32 << 20, ping_interval=None, close_timeout=2) as socket:
                if "startup" in record:
                    elapsed = round((time.monotonic() - started) * 1000, 1)
                    record["startup"]["devToolsMs"] = elapsed
                    route = "edit only" if record.get("workload") == "edit" else "edit and reconnect"
                    print(f"  Browser connected in {elapsed / 1000:.2f}s. Running {route}.", flush=True)
                page = Page(socket, record)
                try:
                    await page.login()
                    yield page
                finally:
                    with suppress(Exception):
                        await socket.send(json.dumps({"id": 0, "method": "Browser.close"}))
        finally:
            try:
                await asyncio.wait_for(process.wait(), 5)
            except TimeoutError:
                process.kill()
                await process.wait()
