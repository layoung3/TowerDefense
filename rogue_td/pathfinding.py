"""Grid helpers and cached shortest distances to each destination."""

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


class RouteCache:
    """One reverse breadth-first search per goal on an unchanged grid.

    Movement and targeting share distances; replace the cache when a map changes.
    """

    def __init__(self, grid):
        self.grid = grid
        self._fields = {}

    def distances(self, goal):
        goal = tuple(goal)
        if goal not in self._fields:
            width, height = len(self.grid[0]), len(self.grid)
            gx, gy = goal
            distance = {}
            if 0 <= gx < width and 0 <= gy < height and self.grid[gy][gx] == 1:
                distance[goal] = 0
                queue = deque([goal])
                while queue:
                    point = queue.popleft()
                    for x, y in neighbors4(*point):
                        if (0 <= x < width and 0 <= y < height
                                and self.grid[y][x] == 1 and (x, y) not in distance):
                            distance[(x, y)] = distance[point] + 1
                            queue.append((x, y))
            self._fields[goal] = distance
        return self._fields[goal]

    def remaining(self, point, goal):
        return self.distances(goal).get(tuple(point), float("inf"))

    def next_step(self, point, goal):
        distances = self.distances(goal)
        current = distances.get(point, float("inf"))
        return next((p for p in neighbors4(*point)
                     if distances.get(p, float("inf")) < current), point)
