import { Projectile } from "./Projectile.js";
import { npcActorId } from "../../game/ecs/NpcEcs.js";
import { projectDeckToWorld } from "../render/worldEntityMotion.js";

export function resolveProjectileEndpoint(host, {tileX, tileY, plane, actor, worldViewId}, cycle, actorOnly = false) {
    const views = host.renderer.osrsClient.worldViewManager;
    const tileView = views.findWorldViewAt(tileX, tileY);
    // Specific projectiles encode absolute endpoint tiles, including across view boundaries.
    const entity = actor?.kind === "npc" ? host.getNpc(npcActorId(actor.serverId, tileView?.id)) :
        actor && host.playerById(actor.serverId);
    let view;
    if (entity) {
        const at = host.actorPosition(entity, cycle * CLIENT_CYCLE_MS);
        const center = ((entity.size ?? 1) - 1) / 2;
        view = entity.worldViewId >= 0 ? views.getWorldView(entity.worldViewId) :
            entity.onWorldEntity ? views.findWorldViewAt(at.x, at.z) : undefined;
        // NPC_INFO supplies deck NPCs in the view's local coordinates.
        tileX = at.x + center + (actor.kind === "npc" ? view?.baseX ?? 0 : 0);
        tileY = at.z + center + (actor.kind === "npc" ? view?.baseY ?? 0 : 0);
        if (view) plane = entity.level;
    } else {
        if (actorOnly) return;
        view = tileView;
        if (!view && worldViewId !== undefined && !views.getWorldView(worldViewId)) return;
    }
    const x = (tileX + 0.5) * 128, y = (tileY + 0.5) * 128;
    if (!view) return {x, y, ground: host.ground(tileX, tileY, plane), plane};
    const projected = projectDeckToWorld(host.renderer, view.id, x, y);
    if (!projected) return;
    return {x: projected.x, y: projected.z,
        ground: host.ground(tileX, tileY, plane, view.id), plane: 0, worldViewId: view.id};
}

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
        const source = resolve(launch.source, receiptCycle), target = resolve(launch.target, receiptCycle);
        if (!source || !target) return;
        const projectile = new Projectile(launch, receiptCycle, source, target);
        projectile.sourcePlacement = source;
        projectile.targetPlacement = target;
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
                if (position) {
                    projectile.setTarget(position.x, position.y, position.ground, true);
                    projectile.targetPlacement = position;
                }
            }
            if (source.actor && !projectile.hasStarted()) {
                const position = resolve(source, tick, true);
                if (position) {
                    projectile.setSource(position.x, position.y, position.ground - sourceHeight);
                    projectile.sourcePlacement = position;
                }
            }
            if (tick === projectile.startCycle + 1 && projectile.sourcePlacement.worldViewId === undefined) {
                const start = projectile.getSource();
                const ground = resolve({
                    tileX: start.x / 128 - 0.5, tileY: start.y / 128 - 0.5, plane: source.plane,
                }, tick)?.ground;
                if (ground !== undefined) projectile.revalidateSourceHeight(ground);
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
