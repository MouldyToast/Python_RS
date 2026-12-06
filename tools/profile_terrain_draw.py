"""Capture the cache-2777 ordinary terrain fixture through the production scene installer."""
import argparse
import base64
import json
import shutil
import tempfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from web.export_scene import export


def replace_once(source, marker, new):
    if source.count(marker) != 1:
        raise ValueError(f"Renderer instrumentation point changed: {marker}")
    return source.replace(marker, new)


def capture(cache, output, chromium):
    output.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as playwright:
        root = Path(directory)
        web = root / "web"
        shutil.copytree(Path(__file__).resolve().parents[1] / "web", web)
        export(cache, root / "scene", [(50, 50)])
        geometry = web / "scene_geometry.js"
        source = replace_once(geometry.read_text(), "const overlay = overlays[tile];",
                              "const first = vertices.length / 9; const overlay = overlays[tile];")
        marker = "if (level !== 0 || !hiddenFaces.length"
        geometry.write_text(replace_once(source, marker, """
                if (mapLevel === 0 && x === 12 && z === 2 && scene.square.join() === "50,50")
                    console.log("terrain-range " + JSON.stringify([first, vertices.length / 9 - first]));
                """ + marker))
        scene = web / "scene.js"
        marker = "drawBuffer(square.buffer, square.opaqueEnd);"
        source = replace_once(scene.read_text(), marker, """
            if (window.omit && key === "50,50") {
                const [first, count] = window.omit;
                drawBuffer(square.buffer, first * 9);
                drawBuffer(square.buffer, square.opaqueEnd - (first + count) * 9, (first + count) * 9);
            } else """ + marker)
        marker = "function animate(now) {"
        scene.write_text(replace_once(source, marker, """
        window.captureTile = omit => {
            window.omit = omit;
            draw(5000);
            const pixels = new Uint8Array(canvas.width * canvas.height * 4);
            gl.readPixels(0, 0, canvas.width, canvas.height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
            return {pixels, url: canvas.toDataURL()};
        };
        """ + marker))
        (root / "index.html").write_text("""
        <canvas style="width:800px;height:600px"></canvas><script type="module">
        import {prepareSceneClient, loadScene} from "./web/scene.js";
        const canvas = document.querySelector("canvas");
        await prepareSceneClient(canvas, () => {});
        const renderer = await loadScene(canvas, {x:3212,z:3204,level:0},
            new AbortController().signal, {}, {updateClient() {}});
        await renderer.waitForInitialWorld();
        window.ready = true;
        </script>""")
        handler = partial(SimpleHTTPRequestHandler, directory=directory)
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                browser = playwright.chromium.launch(executable_path=chromium,
                    args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
                page = browser.new_page()
                ranges = []
                page.on("console", lambda msg: ranges.append(json.loads(msg.text[14:]))
                        if msg.text.startswith("terrain-range ") else None)
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.wait_for_function("window.ready === true", timeout=120_000)
                if len(ranges) != 1 or ranges[0][1] != 6:
                    raise RuntimeError(f"Unexpected tile ranges {ranges}")
                result = page.evaluate("""range => {
                    const frames = [null, range, null].map(window.captureTile);
                    const canvas = document.querySelector('canvas');
                    let count=0, left=canvas.width, top=canvas.height, right=-1, bottom=-1;
                    for (let i=0; i<frames[0].pixels.length; i+=4) {
                        const pixel = frames[0].pixels.subarray(i,i+4);
                        if (pixel.some((v,j)=>v!==frames[2].pixels[i+j])) throw Error('restore mismatch');
                        if (pixel.every((v,j)=>v===frames[1].pixels[i+j])) continue;
                        const x=(i/4)%canvas.width, y=canvas.height-1-Math.floor(i/4/canvas.width);
                        count++; left=Math.min(left,x); top=Math.min(top,y);
                        right=Math.max(right,x); bottom=Math.max(bottom,y);
                    }
                    return {urls:frames.map(f=>f.url), count, bounds:[left,top,right,bottom]};
                }""", ranges[0])
                for name, url in zip(("ordinary", "suppressed", "restored"), result.pop("urls")):
                    (output / f"{name}.png").write_bytes(base64.b64decode(url.split(",")[1]))
                if not result["count"]:
                    raise RuntimeError("Suppressing the tile did not change the frame")
                print(json.dumps(dict(world=[3212, 3202], vertexRange=ranges[0], **result)))
            finally:
                server.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    capture(args.cache, args.output, args.chromium)
