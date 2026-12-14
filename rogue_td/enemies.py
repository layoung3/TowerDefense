"""Enemy spawning, movement and status effects."""

from .config import (
    GRID_W,
    GRID_H,
    COMBAT,
)
from .models import (
    Enemy,
    SpawnGroup,
)
from .pathfinding import (
    bfs_next_step,
)


class EnemyMixin:
    """Enemy spawning, movement and status effects."""

    def enemy_to_exit(self, e):
        r = self.run
        best = None
        bestd = 1000000000.0
        for ex in r.exits:
            d = abs(e.gx - ex[0]) + abs(e.gy - ex[1])
            if d < bestd:
                bestd = d
                best = ex
        return best

    def spawn_from_group(self):
        r = self.run
        if not r.spawn_groups:
            return False
        for _ in range(len(r.spawn_groups)):
            g = r.spawn_groups[r.spawn_group_idx]
            if g.count > 0:
                si = r.spawn_rot % max(1, len(r.starts))
                if not self.start_is_clear(si, g.etype):
                    return True
                self.spawn_enemy(si, g)
                g.count -= 1
                r.spawn_group_idx = (r.spawn_group_idx + 1) % len(r.spawn_groups)
                r.spawn_rot += 1
                return any((gr.count > 0 for gr in r.spawn_groups))
            else:
                r.spawn_group_idx = (r.spawn_group_idx + 1) % len(r.spawn_groups)
        return False

    def spawn_enemy(self, si, g: SpawnGroup):
        r = self.run
        sx, sy = r.starts[si]
        e = Enemy(
            sx,
            sy,
            g.hp,
            g.hp,
            g.speed,
            etype=g.etype,
            boss=g.boss,
            armor=g.armor,
            id=r.next_enemy_id,
        )
        r.next_enemy_id += 1
        e.tag_fast = g.etype in ("runner", "swarm")
        e.tag_swarm = g.etype == "swarm"
        e.path_goal = self.enemy_to_exit(e)
        r.enemies.append(e)

    def tick_enemies(self, dt):
        r = self.run
        now = r.sim_time
        if (
            r.phase == COMBAT
            and now >= r.next_spawn_t
            and any((gr.count > 0 for gr in r.spawn_groups))
        ):
            still_left = self.spawn_from_group()
            if still_left:
                r.next_spawn_t = now + self.spawn_gap_for_wave(r.wave)
        for e in r.enemies[:]:
            # Status effects use simulation time, including the partial final tick.
            if e.dots:
                for effect in e.dots:
                    duration = max(0.0, min(now, effect.until)
                                   - max(now - dt, effect.applied_at))
                    if duration:
                        self.apply_poison_damage(e, effect, effect.dps * duration)
                        if e.hp <= 0:
                            break
                if e.hp <= 0:
                    continue
                e.dots = [effect for effect in e.dots if effect.until > now]
            slow_mod = 1.0 - e.slow_amount if e.slow_until > now and not e.boss else 1.0
            spd = e.speed * slow_mod
            e.progress += spd * dt
            while e.progress >= 1.0:
                e.progress -= 1.0
                nx, ny = bfs_next_step(
                    r.grid, GRID_W, GRID_H, (e.gx, e.gy), e.path_goal
                )
                if (nx, ny) == (e.gx, e.gy):
                    break
                e.gx, e.gy = (nx, ny)
            if (e.gx, e.gy) == e.path_goal:
                r.enemies.remove(e)
                r.lives -= 1
                if r.lives <= 0:
                    self.end_run()
                    return
        if (
            r.phase == COMBAT
            and all((gr.count <= 0 for gr in r.spawn_groups))
            and (not r.enemies)
            and (r.lives > 0)
        ):
            if r.wave_clear_at <= 0.0:
                r.wave_clear_at = now + 1.75
                self.log("Wave cleared! Showing final shots...")
            elif now >= r.wave_clear_at:
                self.finish_wave()
