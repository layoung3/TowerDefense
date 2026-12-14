"""Original grid and breadth-first pathfinding helpers."""

from collections import (
    deque,
)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def neighbors4(x, y):
    return [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]


def bfs_next_step(grid, w, h, start, goal):
    if start == goal:
        return start
    sx, sy = start
    gx, gy = goal
    q = deque([(sx, sy)])
    came = {(sx, sy): None}
    while q:
        x, y = q.popleft()
        for nx, ny in neighbors4(x, y):
            if (
                0 <= nx < w
                and 0 <= ny < h
                and (grid[ny][nx] == 1)
                and ((nx, ny) not in came)
            ):
                came[nx, ny] = (x, y)
                if (nx, ny) == (gx, gy):
                    cur = (nx, ny)
                    prev = came[cur]
                    while prev and prev != (sx, sy):
                        cur = prev
                        prev = came[cur]
                    return cur
                q.append((nx, ny))
    best = None
    bestd = 1000000000.0
    for nx, ny in neighbors4(sx, sy):
        if 0 <= nx < w and 0 <= ny < h and (grid[ny][nx] == 1):
            d = abs(nx - gx) + abs(ny - gy)
            if d < bestd:
                bestd = d
                best = (nx, ny)
    return best or start
