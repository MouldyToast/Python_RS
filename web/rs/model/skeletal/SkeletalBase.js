import { multiply } from "./SkeletalSeq.js";

function inverse([a,b,c,d,e,f,g,h,i,x,y,z]) {
    const result = [e*i-f*h,c*h-b*i,b*f-c*e,f*g-d*i,a*i-c*g,c*d-a*f,d*h-e*g,b*g-a*h,a*e-b*d];
    const determinant = a*result[0] + d*result[1] + g*result[2];
    if (!determinant) throw new Error("Singular skeletal bind matrix");
    for (let j = 0; j < 9; j++) result[j] /= determinant;
    for (let j = 0; j < 3; j++) result.push(-result[j]*x - result[j+3]*y - result[j+6]*z);
    return result;
}

function channels(matrix) {
    const m = inverse(matrix);
    const rx = -Math.asin(Math.max(-1, Math.min(1, m[5])));
    const regular = Math.abs(Math.cos(rx)) > 0.005;
    return [rx, regular ? Math.atan2(m[2], m[8]) : Math.atan2(m[1], m[0]) * (m[5] < 0 ? 1 : -1),
        regular ? Math.atan2(m[3], m[4]) : 0, ...matrix.slice(9),
        ...[0, 3, 6].map(i => Math.hypot(...matrix.slice(i, i + 3)))];
}

export class SkeletalBase {
    constructor(buf, count) {
        const poses = buf.readUnsignedByte();
        this.parents = [];
        this.local = Array.from({ length: poses }, () => []);
        this.binds = new Map();
        for (let i = 0; i < count; i++) {
            this.parents.push(buf.readShort());
            for (const pose of this.local) {
                const mat = Array.from({ length: 16 }, () => buf.readFloat());
                pose.push([0,1,2,4,5,6,8,9,10,12,13,14].map(index => mat[index]));
                buf.offset += 12; // Bone direction vector.
            }
        }
    }
    bind(pose) {
        if (this.binds.has(pose)) return this.binds.get(pose);
        const local = this.local[pose];
        const world = [];
        const matrix = i => world[i] ??= this.parents[i] < 0 ? local[i] : multiply(matrix(this.parents[i]), local[i]);
        const bind = { parents: this.parents, defaults: local.map(channels),
            inverseBind: local.map((_, i) => inverse(matrix(i))) };
        this.binds.set(pose, bind);
        return bind;
    }
}
