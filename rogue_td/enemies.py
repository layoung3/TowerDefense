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

    def tick_spawns(self):
        """Process every due entrance independently, retrying only blocked lanes."""
        r = self.run
        if not r.spawn_lanes:
            # Schema 2–4 active saves retain their remaining group budget.
            self.prepare_spawn_lanes()
        for lane in r.spawn_lanes:
            if not lane.pending or lane.next_at > r.sim_time:
                continue
            ticket = lane.pending[0]
            group = r.spawn_groups[ticket.group_index]
            if not self.start_is_clear(lane.entrance, group.etype):
                lane.next_at = r.sim_time + 0.15
                continue
            self.spawn_enemy(lane.entrance, group)
            group.count -= 1
            lane.pending.pop(0)
            lane.next_at = r.sim_time + ticket.gap_after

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
        if r.phase == COMBAT and any(group.count > 0 for group in r.spawn_groups):
            self.tick_spawns()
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
