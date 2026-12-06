function makeTextureSampler(gl, wrapS) {
    const sampler = gl.createSampler();
    gl.samplerParameteri(sampler, gl.TEXTURE_WRAP_S, wrapS);
    gl.samplerParameteri(sampler, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.samplerParameteri(sampler, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    const anisotropy = gl.getExtension("EXT_texture_filter_anisotropic");
    if (anisotropy) {
        const max = gl.getParameter(anisotropy.MAX_TEXTURE_MAX_ANISOTROPY_EXT);
        gl.samplerParameterf(sampler, anisotropy.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(4, max));
    }
    return sampler;
}

function initTextureArray(gl, size, layerCount) {
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
    gl.texStorage3D(gl.TEXTURE_2D_ARRAY, Math.floor(Math.log2(size)) + 1, gl.RGBA8, size, size, layerCount);
    return texture;
}

export function initTextures(gl, textureIds, textureSize) {
    // The shader packs two scroll vectors per uniform, for up to 256 layers.
    const textureIdIndexMap = new Map();
    for (const id of (textureIds ?? []).slice(0, 255)) {
        textureIdIndexMap.set(id, textureIdIndexMap.size + 1);
    }
    const layerCount = textureIds ? textureIdIndexMap.size + 1 : 256;
    gl.activeTexture(gl.TEXTURE0);
    const texture = initTextureArray(gl, textureSize, layerCount);
    const repeatSampler = makeTextureSampler(gl, gl.REPEAT);
    // The foliage sprite's right edge is transparent. Repeating U brings the
    // opaque left edge back onto the canopy, while V is supposed to tile.
    const foliageSampler = makeTextureSampler(gl, gl.CLAMP_TO_EDGE);
    gl.bindSampler(0, repeatSampler);
    gl.bindSampler(1, foliageSampler);
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
    gl.activeTexture(gl.TEXTURE0);
    return { textureIdIndexMap, texture, repeatSampler, foliageSampler };
}
