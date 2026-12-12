/*
 * Copyright (c) 2018, Adam <Adam@sigterm.info>
 * All rights reserved.
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions are met:
 *
 * 1. Redistributions of source code must retain the above copyright notice, this
 *    list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright notice,
 *    this list of conditions and the following disclaimer in the documentation
 *    and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
 * ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
 * WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
 * DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR
 * ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
 * (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
 * LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND
 * ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
 * (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
 * SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
 */
package net.runelite.client.plugins.gpu;

import java.nio.IntBuffer;
import net.runelite.api.Model;
import net.runelite.api.Perspective;
import net.runelite.client.callback.RenderCallbackManager;

final class BrowserSceneUploader extends SceneUploader {
    private static final int WORDS_PER_VERTEX = 6;
    private static final int WORDS_PER_FACE = 3 * WORDS_PER_VERTEX;

    private float[] localX = new float[0];
    private float[] localY = new float[0];
    private float[] localZ = new float[0];

    BrowserSceneUploader(RenderCallbackManager renderCallbacks) {
        super(renderCallbacks);
    }

    @Override
    void computeFaceUvs(Model model, int face) {
        byte[] textureFaces = model.getTextureFaces();
        if (textureFaces != null && textureFaces[face] != -1) {
            super.computeFaceUvs(model, face);
            return;
        }
        u0 = v0 = v1 = u2 = 0;
        u1 = v2 = 1;
    }

    @Override
    int uploadTempModel(Model model, int orientation, int x, int y, int z, IntBuffer buffer) {
        int faceCount = model.getFaceCount();
        if (model.getTextureFaces() != null || !buffer.hasArray() || buffer.remaining() / WORDS_PER_FACE < faceCount) {
            return super.uploadTempModel(model, orientation, x, y, z, buffer);
        }

        // This is the ordinary RuneLite triangle UV mapping. Explicitly mapped
        // models still use RuneLite's uploader and its per-face UV calculations.
        transformVertices(model, orientation, x, y, z);
        int[] indices1 = model.getFaceIndices1();
        int[] indices2 = model.getFaceIndices2();
        int[] indices3 = model.getFaceIndices3();
        int[] colors1 = model.getFaceColors1();
        int[] colors2 = model.getFaceColors2();
        int[] colors3 = model.getFaceColors3();
        byte[] transparencies = model.getFaceTransparencies();
        short[] textures = model.getFaceTextures();
        byte[] bias = model.getFaceBias();
        byte amount = model.getOverrideAmount();
        byte hue = model.getOverrideHue();
        byte saturation = model.getOverrideSaturation();
        byte luminance = model.getOverrideLuminance();

        int[] packed = buffer.array();
        int start = buffer.arrayOffset() + buffer.position();
        int cursor = start;
        for (int face = 0; face < faceCount; face++) {
            int color3 = colors3[face];
            if (color3 == -2) continue;
            int color1 = colors1[face];
            int color2 = colors2[face];
            if (color3 == -1) color2 = color3 = color1;
            int texture = textures == null ? 0 : textures[face] + 1;
            if (texture == 0 && amount > 0) {
                color1 = interpolateHSL(color1, hue, saturation, luminance, amount);
                color2 = interpolateHSL(color2, hue, saturation, luminance, amount);
                color3 = interpolateHSL(color3, hue, saturation, luminance, amount);
            }

            int attributes = transparencies == null ? 0 : (transparencies[face] & 255) << 24;
            if (bias != null) attributes |= (bias[face] & 255) << 16;
            int textureWord = texture & 0xffff;
            putVertex(packed, cursor, indices1[face], attributes | color1, textureWord, 0);
            putVertex(packed, cursor + WORDS_PER_VERTEX, indices2[face], attributes | color2,
                textureWord | (256 << 16), 0);
            putVertex(packed, cursor + 2 * WORDS_PER_VERTEX, indices3[face], attributes | color3, textureWord, 256);
            cursor += WORDS_PER_FACE;
        }
        buffer.position(cursor - buffer.arrayOffset());
        return (cursor - start) / WORDS_PER_VERTEX;
    }

    private void transformVertices(Model model, int orientation, int x, int y, int z) {
        int count = model.getVerticesCount();
        if (localX.length < count) {
            int capacity = Math.max(count, localX.length * 2);
            localX = new float[capacity];
            localY = new float[capacity];
            localZ = new float[capacity];
        }
        float[] sourceX = model.getVerticesX();
        float[] sourceY = model.getVerticesY();
        float[] sourceZ = model.getVerticesZ();
        float sine = orientation == 0 ? 0 : Perspective.SINE[orientation] / 65536f;
        float cosine = orientation == 0 ? 0 : Perspective.COSINE[orientation] / 65536f;
        for (int i = 0; i < count; i++) {
            float vx = sourceX[i];
            float vz = sourceZ[i];
            if (orientation != 0) {
                float rotatedX = vz * sine + vx * cosine;
                vz = vz * cosine - vx * sine;
                vx = rotatedX;
            }
            localX[i] = vx + x;
            localY[i] = sourceY[i] + y;
            localZ[i] = vz + z;
        }
    }

    private void putVertex(int[] packed, int offset, int index, int color, int textureU, int v) {
        packed[offset] = Float.floatToIntBits(localX[index]);
        packed[offset + 1] = Float.floatToIntBits(localY[index]);
        packed[offset + 2] = Float.floatToIntBits(localZ[index]);
        packed[offset + 3] = color;
        packed[offset + 4] = textureU;
        packed[offset + 5] = v;
    }
}
