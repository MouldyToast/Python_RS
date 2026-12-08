// TSPS Projectile.setDestination and advance, in 128-unit tiles and negative-up heights.
export class Projectile {
    constructor(launch, receiptCycle) {
        this.launch = launch;
        this.startCycle = receiptCycle + launch.startCycleOffset;
        this.endCycle = receiptCycle + Math.max(launch.startCycleOffset + 1, launch.endCycleOffset);
        this.cycle = this.startCycle;
    }

    update(cycle, resolve) {
        const { source, target, sourceHeight, endHeight, startPos, slope } = this.launch;
        if (!this.position) {
            const origin = resolve(source, this.startCycle);
            const destination = resolve(target, this.startCycle);
            const dx = destination.x - origin.x, dy = destination.y - origin.y;
            const distance = Math.hypot(dx, dy);
            const offset = distance > 0 ? startPos / distance : 0;
            this.position = {
                x: origin.x + dx * offset, y: origin.y + dy * offset, z: origin.ground - sourceHeight,
            };
        }
        const lastTick = Math.floor(cycle);
        while (this.cycle <= lastTick) {
            if (this.solvedCycle !== this.cycle) {
                const destination = resolve(target, this.cycle);
                // The packet's end cycle is inclusive, so solve through endCycle + 1.
                const remaining = this.endCycle + 1 - this.cycle;
                const { x, y, z } = this.position;
                this.vx = (destination.x - x) / remaining;
                this.vy = (destination.y - y) / remaining;
                this.speed = Math.hypot(this.vx, this.vy);
                this.vz ??= -this.speed * Math.tan(slope * Math.PI / 128);
                this.az = 2 * (destination.ground - endHeight - z - this.vz * remaining) /
                    (remaining * remaining);
                this.solvedCycle = this.cycle;
            }
            if (this.cycle === lastTick) break;
            this.position = this.positionAt(1);
            this.vz += this.az;
            this.cycle++;
        }
        const fraction = cycle - this.cycle;
        return {
            ...this.positionAt(fraction),
            yaw: (Math.trunc(Math.atan2(this.vx, this.vy) * 1024 / Math.PI) + 1024) * Math.PI / 1024,
            pitch: Math.trunc(Math.atan2(this.vz + this.az * fraction, this.speed) * 1024 / Math.PI) * Math.PI / 1024,
        };
    }

    positionAt(delta) {
        return {
            x: this.position.x + this.vx * delta,
            y: this.position.y + this.vy * delta,
            z: this.position.z + this.vz * delta + 0.5 * this.az * delta * delta,
        };
    }
}
