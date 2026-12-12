export const MULTI_DRAW_GLSL = `
#ifdef MULTI_DRAW
uniform highp isampler2D u_drawIdRemap;
uniform bool u_useDrawIdRemap;
#endif
uniform int u_drawIdOverride;

int getDrawId() {
#ifdef MULTI_DRAW
    if (u_useDrawIdRemap) {
        return texelFetch(u_drawIdRemap, ivec2(gl_DrawID % 16, gl_DrawID / 16), 0).r;
    }
#endif
    if (u_drawIdOverride >= 0) return u_drawIdOverride;
#ifdef MULTI_DRAW
    return gl_DrawID;
#else
    return 0;
#endif
}
`;
