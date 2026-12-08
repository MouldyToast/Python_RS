import { Projectile } from "./Projectile.js";

const CLIENT_CYCLE_MS = 20;
const MAX_BOUNDARIES_PER_UPDATE = 100;

function tileCenter({ tileX, tileY }) {
    return { x: tileX * 128 + 64, y: tileY * 128 + 64, ground: 0 };
}

export class ProjectileManager {
    projectiles = new Set();
    simCycle = NaN;
    lastAdvanceTime = NaN;

    launch(launch, receivedAt, resolve = tileCenter) {
        const cycle = receivedAt / CLIENT_CYCLE_MS;
        const receiptCycle = Math.floor(cycle);
        const projectile = new Projectile(
            launch, receiptCycle, resolve(launch.source, receiptCycle), resolve(launch.target, receiptCycle),
        );
        if (!this.projectiles.size || !Number.isFinite(this.lastAdvanceTime) || cycle < this.lastAdvanceTime) {
            this.simCycle = receiptCycle;
            this.lastAdvanceTime = cycle;
        }
        this.projectiles.add(projectile);
        if (receiptCycle >= projectile.startCycle) {
            projectile.trackTarget(receiptCycle);
            const catchUpCycles = Math.min(1, Math.max(0, projectile.endCycleExact - receiptCycle));
            if (catchUpCycles > 0) projectile.advance(catchUpCycles);
            else projectile.snapToTarget();
        }
    }

    *update(now, resolve) {
        const cycle = now / CLIENT_CYCLE_MS;
        this.advanceTo(cycle, resolve);
        for (const projectile of this.projectiles) {
            const age = cycle - projectile.startCycle;
            yield { projectile, active: age >= 0, age };
        }
    }

    advanceTo(cycle, resolve) {
        if (!Number.isFinite(this.lastAdvanceTime) || cycle < this.lastAdvanceTime) {
            this.simCycle = Math.floor(cycle);
            this.lastAdvanceTime = cycle;
            return;
        }

        // TSPS ProjectileManager.update solves each integer boundary before advancing.
        let time = this.lastAdvanceTime;
        let boundaries = 0;
        while (time < cycle && boundaries < MAX_BOUNDARIES_PER_UPDATE) {
            const nextBoundary = Math.min(Math.floor(time) + 1, cycle);
            const tick = Math.floor(nextBoundary + 1e-6);
            if (Math.abs(nextBoundary - tick) < 1e-6 && tick > this.simCycle) {
                this.simCycle = tick;
                this.updateDiscreteTick(tick, resolve);
                boundaries++;
            }
            this.updateContinuousFrame(nextBoundary - time, nextBoundary);
            time = nextBoundary;
        }
        if (time < cycle) this.updateContinuousFrame(cycle - time, cycle);
        this.lastAdvanceTime = cycle;
    }

    updateDiscreteTick(tick, resolve) {
        for (const projectile of this.projectiles) {
            const { source, target, sourceHeight } = projectile.launch;
            if (target.actor) {
                const position = resolve(target, tick, true);
                if (position) projectile.setTarget(position.x, position.y, position.ground, true);
            }
            if (source.actor && !projectile.hasStarted()) {
                const position = resolve(source, tick, true);
                if (position) projectile.setSource(position.x, position.y, position.ground - sourceHeight);
            }
            if (tick === projectile.startCycle + 1) {
                const start = projectile.getSource();
                const ground = resolve({
                    tileX: start.x / 128 - 0.5, tileY: start.y / 128 - 0.5, plane: source.plane,
                }, tick).ground;
                projectile.revalidateSourceHeight(ground);
            }
            if (tick >= projectile.startCycle && tick <= projectile.endCycle + 1) {
                projectile.trackTarget(tick);
            }
        }
    }

    updateContinuousFrame(delta, absoluteTime) {
        const stepStart = absoluteTime - delta;
        for (const projectile of this.projectiles) {
            if (absoluteTime <= projectile.startCycle) continue;
            const effectiveDelta = stepStart < projectile.startCycle ? absoluteTime - projectile.startCycle : delta;
            const step = Math.min(effectiveDelta, Math.max(0, projectile.endCycleExact - absoluteTime));
            if (step > 0) projectile.advance(step);
            else projectile.snapToTarget();
            if (absoluteTime >= projectile.endCycleExact - 1e-4) this.projectiles.delete(projectile);
        }
    }
}
