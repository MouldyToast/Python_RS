class SingleDrawBackend {
    constructor(gl) {
        this.gl = gl;
    }

    draw(drawRanges) {
        for (const [start, count] of drawRanges) {
            if (count > 0) this.gl.drawArrays(this.gl.TRIANGLES, start / 9, count / 9);
        }
    }
}

class MultiDrawBackend extends SingleDrawBackend {
    constructor(gl, extension) {
        super(gl);
        this.extension = extension;
        this.multiDrawOffsets = new Int32Array(256);
        this.multiDrawCounts = new Int32Array(256);
    }

    draw(drawRanges) {
        if (drawRanges.length < 2) {
            super.draw(drawRanges);
            return;
        }

        if (drawRanges.length > this.multiDrawCounts.length) {
            let capacity = this.multiDrawCounts.length;
            while (capacity < drawRanges.length) capacity *= 2;
            this.multiDrawOffsets = new Int32Array(capacity);
            this.multiDrawCounts = new Int32Array(capacity);
        }

        let draws = 0;
        for (const [start, count] of drawRanges) {
            if (count <= 0) continue;
            // These scenery ranges address packed vertex words, nine per vertex.
            this.multiDrawOffsets[draws] = start / 9;
            this.multiDrawCounts[draws++] = count / 9;
        }
        if (draws === 1) {
            this.gl.drawArrays(this.gl.TRIANGLES, this.multiDrawOffsets[0], this.multiDrawCounts[0]);
        } else if (draws > 1) {
            this.extension.multiDrawArraysWEBGL(
                this.gl.TRIANGLES, this.multiDrawOffsets, 0, this.multiDrawCounts, 0, draws,
            );
        }
    }
}

export function createDrawBackend(gl, extension) {
    return extension ? new MultiDrawBackend(gl, extension) : new SingleDrawBackend(gl);
}
