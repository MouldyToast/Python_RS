"""Exercise the pyramid's four animated transforms with cache 2796."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class PyramidDoorTests(unittest.TestCase):
    def test_animated_door_placement_and_selection(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server, open_terrain_page

        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
            )
            try:
                page = open_terrain_page(browser, port, False, [3288, 2788])
                page.evaluate("""async () => {
                    const {SceneRaycaster} = await import('/game/scene/SceneRaycaster.js');
                    const maps = client.worldRenderer.mapManager;
                    window.currentSquare = () => maps.getMapForWorldTile(3288, 2789);
                    window.picker = new SceneRaycaster(maps, client);
                }""")
                # Parent ID, local centre, elevation, then closed, opening and open IDs.
                doors = [
                    (26622, 25, 48, 272, [20974, 20956, 20975]),
                    (26623, 30, 43, 272, [20977, 20976, 20978]),
                    (26624, 25, 38, 152, [20987, 20979, 21251]),
                    (26625, 20, 43, 152, [21253, 21252, 21254]),
                ]
                for state in (0, 1, 2, 0, 3, 0):
                    page.evaluate("""state => {
                        const vars = {varbits: {2371: state, 2372: state, 2373: state, 2374: state}};
                        client.setSceneryVars(vars);
                        client.renderer.updateScenery(vars);
                    }""", state)
                    page.wait_for_function("""state => currentSquare()?.selectorReads?.some(
                        ([kind, id, value]) => kind === 0 && id === 2373 && value === state)""",
                        arg=state, timeout=60_000)
                    tracks, actions = page.evaluate("""async doors => {
                        const map = currentSquare();
                        const tracks = map.sceneryAnimations.filter(t => doors.some(([id]) => t.key.startsWith(id + ",")));
                        const actions = await Promise.all(doors.map(async ([, x, z]) => {
                            const tx = map.x + x, tz = map.z + z;
                            const hits = await picker.raycast({eye: [tx, 4, tz], direction: [0, -1, 0],
                                near: 0, far: 8}, {focalPx: 600, basePlane: 0});
                            return hits.find(h => h.tileX === tx - 1 && h.tileY === tz - 1 && h.actions)?.actions[0] ?? null;
                        }));
                        return [tracks.map(t => [t.locsAnimated[0].id, t.offset[0], t.offset[2],
                            t.offset[1] * 128, t.groundPlane, map.animatedOpaqueStarts.has(t.opaqueStart)]), actions];
                    }""", doors)
                    self.assertCountEqual(tracks, [] if state == 3 else [
                        [ids[state], x, z, height, None, True] for _, x, z, height, ids in doors
                    ])
                    expected = ["Search"] * 4 if state in (0, 2) else [None] * 4
                    if state == 2:
                        expected[3] = "Enter"  # Only the open west door (21254).
                    self.assertEqual(actions, expected)
            finally:
                browser.close()
