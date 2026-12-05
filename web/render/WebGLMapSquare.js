import { HEIGHT_MAP_LAYERS } from "../game/scene/TileSurface.js";
import { HEIGHT_MAP_SIZE } from "./loader/SdMapDataLoader.js";

export function createHeightMapTexture(gl, heightMapTextureData) {
    const texture = gl.createTexture();
    if (!texture) throw new Error("Could not allocate the map square height texture.");

    // Units 0 and 1 hold the terrain material textures.
    gl.activeTexture(gl.TEXTURE2);
    try {
        gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texImage3D(gl.TEXTURE_2D_ARRAY, 0, gl.R16I, HEIGHT_MAP_SIZE, HEIGHT_MAP_SIZE,
            HEIGHT_MAP_LAYERS, 0, gl.RED_INTEGER, gl.SHORT, heightMapTextureData);
    } catch (error) {
        gl.deleteTexture(texture);
        throw error;
    } finally {
        gl.bindTexture(gl.TEXTURE_2D_ARRAY, null);
        gl.activeTexture(gl.TEXTURE0);
    }
    return texture;
}
