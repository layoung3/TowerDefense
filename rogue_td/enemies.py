"""Enemy spawning, movement and status effects."""

from .config import COMBAT
from .routing import choose_route
from .models import (
    Enemy,
    SpawnGroup,
)


class EnemyMixin:
    """Enemy spawning, movement and status effects."""

    def enemy_to_exit(self, e):
        return min(self.run.exits,
                   key=lambda goal: self.routes().remaining((e.gx, e.gy), goal))

    def spawn_from_group(self):
        r = self.run
        if not r.spawn_groups:
            return False
        for _ in range(len(r.spawn_groups)):
            g = r.spawn_groups[r.spawn_group_idx]
            if g.count > 0:
                # A blocked entrance must not stall other available entrances.
                si = next((index % len(r.starts)
                           for index in range(r.spawn_rot, r.spawn_rot + len(r.starts))
                           if self.start_is_clear(index % len(r.starts), g.etype)), None)
                if si is None:
                    return True
                self.spawn_enemy(si, g)
                g.count -= 1
                r.spawn_group_idx = (r.spawn_group_idx + 1) % len(r.spawn_groups)
                r.spawn_rot = (si + 1) % len(r.starts)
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
        if r.route_plan:
            e.route_id = choose_route(r.route_plan, (sx, sy), r.map_seed, e.id)
            e.path_goal = r.route_plan[e.route_id].points[-1]
        else:
            # Preserve existing saved runs on their original maps.
            e.path_goal = self.enemy_to_exit(e)
        r.enemies.append(e)

    def remaining_route(self, enemy):
        """Distance along the assigned lane, not a shortcut across the grid."""
        if enemy.route_id is not None:
            route = self.run.route_plan[enemy.route_id]
            return len(route.points) - 1 - enemy.route_index - enemy.progress
        return self.routes().remaining((enemy.gx, enemy.gy), enemy.path_goal) - enemy.progress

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
                if e.route_id is not None:
                    route = r.route_plan[e.route_id]
                    if e.route_index >= len(route.points) - 1:
                        break
                    e.route_index += 1
                    e.gx, e.gy = route.points[e.route_index]
                else:
                    nx, ny = self.routes().next_step((e.gx, e.gy), e.path_goal)
                    if (nx, ny) == (e.gx, e.gy):
                        break
                    e.gx, e.gy = (nx, ny)
                if (e.gx, e.gy) == e.path_goal:
                    break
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
