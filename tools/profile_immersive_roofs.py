"""Exercise the Immersive Roofs sidebar and WebGL rebuilds with cache 2796."""

import argparse
import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

from net.rebuild_r243 import encode_rebuild_region_v2
from tools.profile_terrain_draw import cache_server


def open_client(page, port):
    page.goto(f"http://127.0.0.1:{port}/scene/manifest.json?indices")
    page.evaluate("""async () => {
        document.body.innerHTML = '<div class="game-viewport"><div id="game-host" class="game-canvas-stage"></div></div>';
        const {OsrsClient} = await import('/game/OsrsClient.js');
        const {GameContainer} = await import('/game/GameContainer.js');
        const {InputManager} = await import('/game/InputManager.js');
        const {pickRendererType} = await import('/game/GameRenderers.js');
        const {loadClientManifest} = await import('/game/Caches.js');
        const {GameState} = await import('/game/login/GameState.js');
        Object.assign(document.getElementById("game-host").style, {width:"800px", height:"600px"});
        const client = window.client = new OsrsClient(undefined, {rendererType:await pickRendererType(), startRuneLite:true});
        const world = client.worldRenderer;
        GameContainer(document.body, client, world);
        await client.initCache(await loadClientManifest());
        world.initCache();
        client.stateMachine.transition(GameState.LOGGED_IN, true);
        client.sidebar.setCollapsed(false);
        world.inputManager = new InputManager(world.canvas, client, () => null, () => true, () => false,
            () => world.scheduleInteractionFrame?.());
        const scene = await world.loadScene({x:3205,z:3221,level:0}, new AbortController().signal, {});
        client.setRenderer(scene);
        await scene.waitForInitialWorld();
        client.setRoofsHidden(false);
    }""")
    # The selection may already be open when preferences are restored.
    if not page.get_by_role("searchbox", name="Search plugins").count():
        page.get_by_role("button", name="Configuration", exact=True).click()


def toggle(page, enabled):
    action = "Enable" if enabled else "Disable"
    page.get_by_role("switch", name=f"{action} Immersive Roofs").click()
    page.wait_for_function("enabled => client.worldRenderer.roofCutawayGeometry === enabled", arg=enabled)


def wait_for_geometry(page, enabled, instance=False):
    page.wait_for_function("""({enabled, instance}) => {
        const world = client.worldRenderer;
        const map = world.mapManager.getMapForWorldTile(3205,3221);
        return map && world.roofCutawayGeometry === enabled && !!map.terrainPickTileOffsets === enabled &&
            !!map.instanceLocs === instance;
    }""", arg={"enabled": enabled, "instance": instance}, timeout=90_000)


def capture(cache, chromium):
    with cache_server(cache) as port, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium,
            args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 1100, "height": 800})
        open_client(page, port)
        page.get_by_role("switch", name="Enable Immersive Roofs").wait_for()
        wait_for_geometry(page, False)
        toggle(page, True)
        wait_for_geometry(page, True)
        # The player stands inside the castle and opens its upper storeys.
        page.wait_for_function("""() => client.worldRenderer.roofCutaway.getMask(
            client.worldRenderer.mapManager.getMapForWorldTile(3205,3221))?.planes[21 * 64 + 5] === 1""")
        page.evaluate("() => client.setRoofsHidden(true)")
        page.wait_for_function("""() => client.worldRenderer.roofPlaneLimit === 0 &&
            client.worldRenderer.roofCutaway.masks.size === 0""")
        page.evaluate("() => client.setRoofsHidden(false)")
        page.wait_for_function("() => client.worldRenderer.roofCutaway.masks.size > 0")

        # A pointer hovering from outside selects through the original geometry,
        # so there is no mask change on the subsequent frames.
        page.evaluate("""() => client.renderer.update({id:0,x:3201,z:3221,level:0,gait:"teleport"})""")
        page.mouse.move(1000, 700)
        page.wait_for_function("() => client.worldRenderer.roofCutaway.masks.size === 0")
        point = page.evaluate("""async () => {
            const {selectRoofCutaway} = await import('/render/render/camera/roofCutaway.js');
            const renderer = client.worldRenderer;
            for (let y = 100; y < 510; y += 20) for (let x = 100; x < 690; x += 20) {
                const hit = selectRoofCutaway(Object.create(renderer, {
                    inputManager: {value: {getWorldPointer: () => ({clientX:x,clientY:y})}},
                }), undefined, 0);
                if (hit?.some(tile => tile.x === 3205 && tile.y === 3221)) return {x,y};
            }
            throw Error("No roof hover point found for the castle");
        }""")
        page.mouse.move(point["x"], point["y"])
        page.wait_for_function("() => client.worldRenderer.roofCutaway.masks.size > 0")
        revision = page.evaluate("""async () => {
            const cutaway = client.worldRenderer.roofCutaway;
            const revision = cutaway.revision;
            for (let i = 0; i < 12; i++) await new Promise(requestAnimationFrame);
            return [revision, cutaway.revision];
        }""")
        assert revision[0] == revision[1], revision
        page.evaluate("""({x,y}) => {
            const overlay = document.createElement("div");
            overlay.id = "fixture-widget";
            Object.assign(overlay.style, {position:"fixed", left:`${x - 10}px`, top:`${y - 10}px`,
                width:"20px", height:"20px", zIndex:"99999"});
            document.body.append(overlay);
        }""", point)
        page.wait_for_function("() => client.worldRenderer.roofCutaway.masks.size === 0")
        page.evaluate("() => document.getElementById('fixture-widget').remove()")
        page.mouse.move(1000, 700)
        page.wait_for_function("() => client.worldRenderer.roofCutaway.masks.size === 0")

        # Preference restoration uses a fresh page navigation and the same profile.
        open_client(page, port)
        page.get_by_role("switch", name="Disable Immersive Roofs").wait_for()
        wait_for_geometry(page, True)

        def template(x, z, level):
            if (x, z) == (400, 402):
                return x, z, level, 0
            return None

        packet = {"type": "rebuild_region", "bytes": base64.b64encode(
            encode_rebuild_region_v2(3205, 3221, template)).decode()}
        page.evaluate("p => client.applyServerPacket(p, performance.now(), 0)", packet)
        wait_for_geometry(page, True, instance=True)
        toggle(page, False)
        toggle(page, True)
        toggle(page, False)
        wait_for_geometry(page, False, instance=True)
        page.get_by_role("switch", name="Enable Immersive Roofs").wait_for()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    capture(args.cache, args.chromium)
    print("Immersive Roofs sidebar, hover, stock setting and instance rebuild checks passed.")
