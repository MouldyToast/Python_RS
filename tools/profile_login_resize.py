"""Check the live revision-243 login renderer through desktop viewport changes."""
import argparse
from config import CURRENT_REVISION
from web.cache_transport import CACHE_ID
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from tools.profile_terrain_draw import cache_server


def resize(page, width, height, state):
    page.set_viewport_size({"width": width, "height": height})
    page.wait_for_function(
        """([width, height]) => {
            const login = document.querySelector('#login');
            const bounds = login.getBoundingClientRect();
            return bounds.width === width && bounds.height === height
                && login.style.getPropertyValue('--title-content-scale') !== '';
        }""",
        arg=[width, height],
    )
    # Allow ResizeObserver notification and browser presentation to settle.
    page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    assert page.locator(state).is_visible(), state
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    return page.locator(".title-cache-art").bounding_box()


def check_title(browser, port, device_scale):
    page = browser.new_page(viewport={"width": 800, "height": 600}, device_scale_factor=device_scale)
    errors = []
    messages = []
    requests = set()
    page.on("request", lambda request: requests.add(urlsplit(request.url).path))
    def report_error(error):
        errors.append(str(error))
        print(f"Browser error: {error}", flush=True)
    page.on("pageerror", report_error)
    page.add_init_script("""
        localStorage.setItem("osrs.sidebar.v1", JSON.stringify({ collapsed: true }));
        const originalFetch = window.fetch;
        const startup = new Promise(resolve => { window.releaseLoginStartup = resolve; });
        window.fetch = async function (resource, ...args) {
            if (new URL(resource, location.href).pathname === '/scene/cache/__CACHE_ID__/2/12.dat2') await startup;
            return originalFetch.call(window, resource, ...args);
        };
    """.replace("__CACHE_ID__", str(CACHE_ID)))
    def connect(socket):
        socket.on_message(lambda message: messages.append(json.loads(message)))
        socket.send(json.dumps({"type": "welcome", "protocol": 1, "revision": CURRENT_REVISION}))

    page.route_web_socket("**/game", connect)
    page.goto(f"http://127.0.0.1:{port}/")
    page.locator(".title-cache-art").wait_for(state="visible", timeout=60_000)
    art = resize(page, 800, 600, "#client-loading")
    assert art == {"x": -145, "y": 48, "width": 1089, "height": 671}, art
    assert not page.locator(".title-cache-fire").is_visible()
    art = resize(page, 2560, 1440, "#client-loading")
    assert art["width"] == 2178 and art["height"] == 1342, art

    page.evaluate("releaseLoginStartup()")
    page.locator("#play").wait_for(state="visible", timeout=120_000)
    page.locator(".title-cache-fire").wait_for(state="visible")
    title_groups = {(10, 3), (17, 3), (8, 499), (8, 500), (8, 501), (8, 496), (13, 496)}
    assert all(f"/scene/cache/{CACHE_ID}/{index}/{group}.dat2" in requests for index, group in title_groups), requests
    assert not any(path.startswith("/title/") for path in requests), requests
    resize(page, 800, 600, "#title-actions")
    fire = page.locator(".title-cache-fire").bounding_box()
    assert fire["x"] == -5 and fire["y"] == 48, fire
    page.locator("#play").click()
    page.locator("#username").fill("ResizeFixture")
    page.locator("#password").fill("resize-fixture")
    page.locator("#remember").check()
    resize(page, 765, 503, "#login-form")
    assert page.locator("#username").input_value() == "ResizeFixture"
    assert page.locator("#password").input_value() == "resize-fixture"
    assert page.locator("#remember").is_checked()
    page.locator("#login-form [type=submit]").click()
    page.wait_for_function("document.querySelector('#connecting-status').textContent.includes('Signing in')")
    resize(page, 1000, 420, "#login-connecting")
    assert page.locator("#connecting-username").inner_text() == "ResizeFixture"
    assert page.locator("#login-connecting").evaluate("(node) => node === document.activeElement")
    assert page.locator("#password").input_value() == ""
    assert messages and messages[0]["username"] == "ResizeFixture"
    assert messages[0]["password"] == "resize-fixture"
    page.keyboard.press("Escape")
    page.locator("#play").wait_for(state="visible")
    assert not errors, errors
    page.close()
    print(f"Login resize passed at device scale {device_scale}", flush=True)


def check_mobile(browser, port):
    page = browser.new_page(
        viewport={"width": 390, "height": 700}, device_scale_factor=2,
        is_mobile=True, has_touch=True,
    )
    page.add_init_script('localStorage.setItem("osrs.sidebar.v1", JSON.stringify({ collapsed: true }));')
    page.goto(f"http://127.0.0.1:{port}/?mobile=1")
    page.locator("#play").wait_for(state="visible", timeout=120_000)
    page.locator("#play").tap()
    page.locator("#username").fill("MobileResize")
    resize(page, 700, 390, "#login-form")
    page.locator("#password").tap()
    assert page.locator("#password").evaluate("(node) => node === document.activeElement")
    assert page.locator("#username").input_value() == "MobileResize"
    page.locator("#login-back").tap()
    assert page.locator("#play").is_visible()
    page.close()
    print("Login resize passed with mobile touch and orientation emulation", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    with cache_server(args.cache) as port, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium,
            args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        for device_scale in (1, 1.5, 2):
            check_title(browser, port, device_scale)
        check_mobile(browser, port)


if __name__ == "__main__":
    main()
