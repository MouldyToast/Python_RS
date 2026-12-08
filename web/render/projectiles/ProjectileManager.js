import { Projectile } from "./Projectile.js";

export class ProjectileManager {
    projectiles = new Set();

    launch(launch, receivedAt) {
        this.projectiles.add(new Projectile(launch, Math.floor(receivedAt / 20)));
    }

    *update(now, resolve) {
        const cycle = now / 20;
        for (const projectile of this.projectiles) {
            if (cycle >= projectile.endCycle + 1) {
                this.projectiles.delete(projectile);
            } else {
                const pose = cycle >= projectile.startCycle ? projectile.update(cycle, resolve) : undefined;
                yield { projectile, pose, age: cycle - projectile.startCycle };
            }
        }
    }
}
