"""Visual effect creation and grid coordinate helpers."""

from .models import (
    Tower,
    Enemy,
    FloatingText,
    Projectile,
)


class EffectsMixin:
    """Visual effect creation and grid coordinate helpers."""

    def enemy_center(self, e):
        T = self.tile_size()
        px, py = self.grid_to_px(e.gx, e.gy)
        return (px + T // 2, py + T // 2)

    def spawn_text(self, x, y, text, color=(255, 255, 255)):
        self.ftexts.append(FloatingText(x, y, text, ttl=0.9, vy=-28, color=color))

    def spawn_projectile(self, tower: Tower, target: Enemy, color, radius=3):
        T = self.tile_size()
        sx, sy = self.grid_to_px(tower.gx, tower.gy)
        ex, ey = self.enemy_center(target)
        self.projectiles.append(
            Projectile(
                sx=sx + T // 2,
                sy=sy + T // 2,
                ex=ex,
                ey=ey,
                ttl=0.16,
                max_ttl=0.16,
                color=color,
                radius=radius,
            )
        )
