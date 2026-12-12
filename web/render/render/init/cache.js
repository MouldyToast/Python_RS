import { createPlayerPoseTexture } from "../../player/PlayerPoseTexture.js";
import { actorGeometry } from "../../../scene_geometry.js";
import { initTextures } from "../textures/setup.js";
import { initCore } from "./core.js";
import { makeSceneProgram } from "./shaders.js";

function createSceneResources(renderer, assets) {
    const gl = renderer.canvas.getContext("webgl2", { antialias: false });
    if (!gl) throw new Error("WebGL 2 is unavailable.");
    const drawBackend = initCore(gl);
    const program = makeSceneProgram(gl, drawBackend.supportsMultiDraw);
    const avatar = actorGeometry(assets.avatar);
    const avatarBuffer = gl.createBuffer();
    const textures = initTextures(gl, assets.textureIds, assets.textureSize);
    gl.useProgram(program);
    const poseTexture = createPlayerPoseTexture(gl, gl.getUniformLocation(program, "playerPoseTexture"));
    return { gl, program, avatar, avatarBuffer, poseTexture, drawBackend, ...textures };
}

export function initCache(renderer) {
    const assets = renderer.osrsClient.rendererAssets;
    if (assets) renderer.startupSceneResources = createSceneResources(renderer, assets);
}

export function takeSceneResources(renderer, assets) {
    const resources = renderer.startupSceneResources;
    renderer.startupSceneResources = undefined;
    return resources ?? createSceneResources(renderer, assets);
}


export function disposeStartup(renderer) {
    renderer.startupOverlay?.dispose();
    renderer.startupOverlay = undefined;
    const resources = renderer.startupSceneResources;
    renderer.startupSceneResources = undefined;
    if (!resources) return;
    const {gl, program, avatarBuffer, texture, poseTexture, repeatSampler, foliageSampler} = resources;
    gl.deleteProgram(program);
    gl.deleteBuffer(avatarBuffer);
    gl.deleteTexture(texture);
    gl.deleteSampler(repeatSampler);
    gl.deleteSampler(foliageSampler);
    poseTexture.dispose();
}
