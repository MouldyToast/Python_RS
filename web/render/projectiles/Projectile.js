// TSPS Projectile.ts. The trajectory uses fine units and negative-up height.
const RAD_TO_RS_UNITS = 2048 / (2 * Math.PI);

export class Projectile {
    constructor(launch, receiptCycle, source, target) {
        this.launch = launch;
        this.startCycle = receiptCycle + launch.startCycleOffset;
        this.endCycle = receiptCycle + Math.max(launch.startCycleOffset + 1, launch.endCycleOffset);
        this.endCycleExact = this.endCycle + 1;
        this.sourceX = source.x;
        this.sourceY = source.y;
        this.sourceZ = source.ground - launch.sourceHeight;
        this.targetX = target.x;
        this.targetY = target.y;
        this.targetGroundZ = target.ground;
        this.targetZ = target.ground - launch.endHeight;
        this.currentX = this.sourceX;
        this.currentY = this.sourceY;
        this.currentZ = this.sourceZ;
        this.speedX = 0;
        this.speedY = 0;
        this.speedZ = 0;
        this.speedScalar = 0;
        this.accelerationZ = 0;
        this.yaw = 0;
        this.pitch = 0;
        this.moving = false;
        this.initialized = false;
        this.needsVelocityRefresh = false;
        this.velocitiesInitialized = false;
        this.lastSolveTick = NaN;
    }

    trackTarget(currentCycle) {
        const now = Math.floor(currentCycle);
        if (this.lastSolveTick === now && this.moving && !this.needsVelocityRefresh) return;

        if (!this.initialized) {
            const dx = this.targetX - this.sourceX;
            const dy = this.targetY - this.sourceY;
            const length = Math.hypot(dx, dy);
            this.currentX = this.sourceX + (length > 1e-9 ? this.launch.startPos * (dx / length) : 0);
            this.currentY = this.sourceY + (length > 1e-9 ? this.launch.startPos * (dy / length) : 0);
            this.currentZ = this.sourceZ;
            this.initialized = true;
        }

        if (currentCycle >= this.endCycleExact) {
            this.snapToTarget();
            this.moving = true;
            this.lastSolveTick = now;
            return;
        }

        if ((this.needsVelocityRefresh || !this.velocitiesInitialized) && now >= this.startCycle) {
            const remaining = Math.max(1e-6, this.endCycle + 1 - currentCycle);
            this.speedX = (this.targetX - this.currentX) / remaining;
            this.speedY = (this.targetY - this.currentY) / remaining;
            this.speedScalar = Math.hypot(this.speedX, this.speedY);
            if (!this.moving || !this.velocitiesInitialized) {
                this.speedZ = -this.speedScalar * Math.tan(this.launch.slope * 0.02454369260617026);
            }
            this.accelerationZ = 2 * (this.targetZ - this.currentZ - this.speedZ * remaining) /
                (remaining * remaining);
            this.velocitiesInitialized = true;
            this.needsVelocityRefresh = false;
        }
        this.lastSolveTick = now;
    }

    advance(cycles) {
        this.moving = true;
        this.currentX += this.speedX * cycles;
        this.currentY += this.speedY * cycles;
        this.currentZ += this.speedZ * cycles + 0.5 * this.accelerationZ * cycles * cycles;
        this.speedZ += this.accelerationZ * cycles;

        const dx = this.targetX - this.sourceX;
        const dy = this.targetY - this.sourceY;
        const lengthSquared = dx * dx + dy * dy;
        if (lengthSquared > 1e-6) {
            const progress = ((this.currentX - this.sourceX) * dx + (this.currentY - this.sourceY) * dy) /
                lengthSquared;
            if (progress >= 1) {
                this.snapToTarget();
                this.speedX = this.speedY = this.speedScalar = this.speedZ = this.accelerationZ = 0;
            }
        }

        this.yaw = (Math.trunc(Math.atan2(this.speedX, this.speedY) * RAD_TO_RS_UNITS) + 1024) & 2047;
        this.pitch = Math.trunc(Math.atan2(this.speedZ, this.speedScalar) * 325.949) & 2047;
    }

    setTarget(x, y, groundZ, forceRefresh = false) {
        if (!forceRefresh && this.targetX === x && this.targetY === y && this.targetGroundZ === groundZ) return;
        this.targetX = x;
        this.targetY = y;
        this.targetGroundZ = groundZ;
        this.targetZ = groundZ - this.launch.endHeight;
        this.needsVelocityRefresh = true;
        this.lastSolveTick = NaN;
    }

    setSource(x, y, z) {
        if (this.moving && this.initialized) return;
        if (this.sourceX === x && this.sourceY === y && this.sourceZ === z) return;
        this.sourceX = x;
        this.sourceY = y;
        this.sourceZ = z;
        this.initialized = false;
        this.lastSolveTick = NaN;
    }

    hasStarted() {
        return this.moving;
    }

    getPosition() {
        return { x: this.currentX, y: this.currentY, z: this.currentZ };
    }

    getRotation() {
        return { yaw: this.yaw, pitch: this.pitch };
    }

    getSource() {
        return { x: this.sourceX, y: this.sourceY, z: this.sourceZ };
    }

    revalidateSourceHeight(groundHeight) {
        const z = groundHeight - this.launch.sourceHeight;
        const diff = z - this.sourceZ;
        if (Math.abs(diff) <= 64) return;
        this.sourceZ = z;
        this.currentZ += diff;
        this.needsVelocityRefresh = true;
    }

    snapToTarget() {
        this.currentX = this.targetX;
        this.currentY = this.targetY;
        this.currentZ = this.targetZ;
    }
}
