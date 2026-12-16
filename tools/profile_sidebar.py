"""Verify the TSPS sidebar lifecycle, input, and viewport against cache 2796."""
import argparse
import base64
from api.server_config.server_config import CURRENT_REVISION
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from net import interface_codecs, interface_output
from net.rebuild import rebuild_normal
from tools.profile_terrain_draw import cache_server, hold_client_config

HOME = {"x": 3212, "z": 3204, "level": 0}


def check_sidebar(cache, chromium):
    with cache_server(cache) as port, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium, args=[
            "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
        ])
        page = browser.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=1.25)
        errors, sockets, walks = [], [], []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("response", lambda res: errors.append(f"{res.status} {res.url}") if res.status >= 400 else None)
        hold_client_config(page, "releaseStartup")
        def connect(socket):
            sockets.append(socket)
            def message(raw):
                payload = json.loads(raw)
                if payload["type"] == "login":
                    socket.send(json.dumps(dict(type="login_ok", username="Sidebar", position=HOME, walking=True)))
                    packets = [
                        ("rebuild_normal", rebuild_normal(HOME["x"], HOME["z"])[1]),
                        ("if_open_top", interface_output.open_top(161)[1]),
                        ("if_open_sub", interface_codecs.open_sub(162, 161, 96, 1)),
                        ("if_open_sub", interface_codecs.open_sub(163, 161, 93, 1)),
                    ]
                    socket.send(json.dumps(dict(type="tick", tick=1, position=HOME, serverPackets=[
                        dict(type=kind, bytes=base64.b64encode(wire).decode()) for kind, wire in packets
                    ])))
                elif payload["type"] == "walk":
                    walks.append(payload)
            socket.on_message(message)
            socket.send(json.dumps(dict(type="welcome", protocol=1, revision=CURRENT_REVISION)))
        page.route_web_socket("**/game", connect)
        page.goto(f"http://127.0.0.1:{port}/")
        page.wait_for_function("() => typeof window.releaseStartup === 'function'")
        assert page.locator(".rl-sidebar").count() == 0
        page.evaluate("releaseStartup()")
        page.locator("#play").wait_for(timeout=120_000)
        config = page.get_by_role("button", name="Configuration", exact=True)
        note_button = page.get_by_role("button", name="Notes", exact=True)
        notes = page.get_by_role("textbox", name="Notes", exact=True)
        def viewport_width(expected):
            page.wait_for_function("expected => document.querySelector('.game-viewport').clientWidth === expected", arg=expected)
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        viewport_width(1254)
        note_button.hover()
        expect(page.get_by_role("tooltip")).to_have_text("Notes")
        note_button.evaluate("button => window.firstNotesButton = button")
        note_button.click()
        assert note_button.evaluate("button => button === window.firstNotesButton")
        notes.fill("Saved from the title screen.")
        viewport_width(1012)
        page.locator("#play").click()
        page.locator("#username").fill("Sidebar")
        page.locator("#password").fill("sidebar-fixture")
        page.locator("[type=submit]").click()
        page.locator("#session").wait_for(timeout=120_000)
        expect(notes).to_have_value("Saved from the title screen.")
        for width, expected_width in ((1033, 765), (1032, 1006), (390, 364), (1280, 1012)):
            page.set_viewport_size(dict(width=width, height=760))
            viewport_width(expected_width)
            page.wait_for_function("width => document.querySelector('#map').width === width", arg=int(expected_width * 1.25 + .5))
        page.mouse.click(500, 380)
        page.wait_for_timeout(250)
        assert len(walks) == 1, walks
        viewport = page.locator(".game-viewport")
        edge = viewport.bounding_box()["width"]
        page.mouse.move(edge - 10, 30)
        arrow = page.get_by_role("button", name="Close sidebar")
        expect(arrow).to_have_css("opacity", "1")
        arrow.click()
        viewport_width(1280)
        assert not notes.is_visible()
        page.keyboard.press("Control+F11")
        expect(notes).to_have_value("Saved from the title screen.")
        page.keyboard.press("Control+F12")
        assert not notes.is_visible()
        page.keyboard.press("Control+F12")
        expect(notes).to_have_value("Saved from the title screen.")
        config.click()
        search = page.get_by_role("searchbox", name="Search plugins")
        search.fill("not found")
        expect(page.get_by_text("No plugins match", exact=False)).to_be_visible()
        page.get_by_role("button", name="Clear search").click()
        expect(search).to_have_value("")
        search.fill("persistent local")
        page.keyboard.press("Escape")
        expect(search).to_have_value("")
        expect(search).to_be_visible()
        page.get_by_role("switch", name="Disable Notes").click()
        expect(page.get_by_role("switch", name="Enable Notes")).to_be_focused()
        assert page.locator(".rl-sidebar-rail").get_by_role("button", name="Notes").count() == 0
        page.get_by_role("switch", name="Enable Notes").click()
        page.get_by_role("button", name="Python_RS", exact=True).click()
        fonts = page.evaluate("""async () => {
            const names = ["OSRS Plain", "OSRS Small", "OSRS Bold"];
            return Promise.all(names.map(async name =>
                (await document.fonts.load(`16px "${name}"`)).some(face => face.status === "loaded"),
            ));
        }""")
        assert fonts == [True, True, True], fonts
        expect(page.locator(".rl-sidebar")).to_have_css("font-family", '"OSRS Plain", "OSRS Small", sans-serif')
        reset = page.get_by_role("button", name="Reset", exact=True)
        expect(reset).to_have_css("background-color", "rgb(30, 30, 30)")
        expect(reset).to_have_css("border-top-width", "1px")
        reset.hover()
        expect(reset).to_have_css("background-color", "rgb(60, 60, 60)")
        assert page.get_by_role("button", name="Back to plugins").locator("svg path").count() == 1
        page.get_by_label("Sidebar panels").select_option(label="Overlay")
        viewport_width(1254)
        page.get_by_label("Large sidebar icons").check()
        viewport_width(1241)
        page.get_by_label("Sidebar panels").select_option(label="Docked")
        viewport_width(999)
        page.locator(".rl-sidebar-rail").get_by_role("button", name="Notes").click()
        expect(notes).to_have_value("Saved from the title screen.")
        sockets[-1].close()
        page.locator("#play").wait_for()
        expect(notes).to_have_value("Saved from the title screen.")
        page.reload()
        page.wait_for_function("() => typeof window.releaseStartup === 'function'")
        page.evaluate("releaseStartup()")
        page.locator("#play").wait_for(timeout=120_000)
        expect(notes).to_have_value("Saved from the title screen.")
        viewport_width(999)
        # Leaving device emulation must restore desktop docking without refreshing.
        cdp = page.context.new_cdp_session(page)
        ua = page.evaluate("navigator.userAgent")
        cdp.send("Emulation.setUserAgentOverride", {"userAgent": "Mozilla/5.0 (Linux; Android 14) Mobile"})
        page.set_viewport_size({"width": 1279, "height": 760})
        viewport_width(1243)
        expect(page.locator(".rl-sidebar.mobile.overlay")).to_be_visible()
        cdp.send("Emulation.setUserAgentOverride", {"userAgent": ua})
        page.set_viewport_size({"width": 1280, "height": 760})
        viewport_width(999)
        expect(page.locator(".rl-sidebar.docked.large-icons")).to_be_visible()
        assert not errors, errors
        print("Sidebar passed from title through login, docking, overlay, tile picking, shortcuts, config, and reload.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    check_sidebar(args.cache, args.chromium)
