/*
BSD 2-Clause License

Copyright (c) 2022-2026, dennisdev, xrsps
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice, this
  list of conditions and the following disclaimer.

* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
*/
// TSPS ground sprite decoder for the cache 2777 64×64 RGB PNGs.
export async function decodeRgbPng(bytes) {
    if (bytes.length < 33 || bytes[0] !== 0x89 || bytes[1] !== 0x50 || bytes[2] !== 0x4e || bytes[3] !== 0x47) {
        return undefined;
    }
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    let width = 0;
    let height = 0;
    const idat = [];
    let idatLength = 0;
    for (let offset = 8; offset + 8 <= bytes.length;) {
        const length = view.getUint32(offset);
        const type = String.fromCharCode(bytes[offset + 4], bytes[offset + 5], bytes[offset + 6], bytes[offset + 7]);
        const data = offset + 8;
        if (data + length > bytes.length) return undefined;
        if (type === "IHDR") {
            width = view.getUint32(data);
            height = view.getUint32(data + 4);
            const bitDepth = bytes[data + 8];
            const colorType = bytes[data + 9];
            const interlace = bytes[data + 12];
            if (bitDepth !== 8 || colorType !== 2 || interlace !== 0) return undefined;
            if (width <= 0 || height <= 0 || width > 4096 || height > 4096) return undefined;
        } else if (type === "IDAT") {
            idat.push(bytes.subarray(data, data + length));
            idatLength += length;
        } else if (type === "IEND") {
            break;
        }
        offset = data + length + 4;
    }
    if (width === 0 || idat.length === 0) return undefined;
    const compressed = idat.length === 1 ? idat[0] : new Uint8Array(idatLength);
    if (idat.length > 1) {
        let at = 0;
        for (const part of idat) {
            compressed.set(part, at);
            at += part.length;
        }
    }
    let raw;
    try {
        const stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream("deflate"));
        raw = new Uint8Array(await new Response(stream).arrayBuffer());
    } catch  {
        return undefined;
    }
    const stride = width * 3;
    if (raw.length < (stride + 1) * height) return undefined;
    const line = new Uint8Array(stride);
    const previous = new Uint8Array(stride);
    const rgb = new Int32Array(width * height);
    for (let y = 0; y < height; y++) {
        const filter = raw[y * (stride + 1)];
        const src = y * (stride + 1) + 1;
        for (let i = 0; i < stride; i++) {
            const x = raw[src + i];
            const a = i >= 3 ? line[i - 3] : 0;
            const b = previous[i];
            const c = i >= 3 ? previous[i - 3] : 0;
            let value;
            switch(filter) {
                case 0:
                    value = x;
                    break;
                case 1:
                    value = x + a;
                    break;
                case 2:
                    value = x + b;
                    break;
                case 3:
                    value = x + (a + b >> 1);
                    break;
                case 4:
                    {
                        const p = a + b - c;
                        const pa = Math.abs(p - a);
                        const pb = Math.abs(p - b);
                        const pc = Math.abs(p - c);
                        value = x + (pa <= pb && pa <= pc ? a : pb <= pc ? b : c);
                        break;
                    }
                default:
                    return undefined;
            }
            line[i] = value & 0xff;
        }
        for (let x = 0, i = 0; x < width; x++, i += 3) {
            rgb[y * width + x] = line[i] << 16 | line[i + 1] << 8 | line[i + 2];
        }
        previous.set(line);
    }
    return {
        width,
        height,
        rgb
    };
}
