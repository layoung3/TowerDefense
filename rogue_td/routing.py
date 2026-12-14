"""Explicit enemy routes, independent of graphics and procedural generation."""

from dataclasses import dataclass
from collections import defaultdict
from random import Random

Point = tuple[int, int]


@dataclass(frozen=True)
class MapRoute:
    points: tuple[Point, ...]
    weight: int = 1


@dataclass
class MapLayout:
    grid: list[list[int]]
    starts: list[Point]
    exits: list[Point]
    routes: list[MapRoute]
    seed: int
    policy: str


def expand_waypoints(points):
    """Expand orthogonal waypoints into adjacent tiles, retaining turns."""
    cells = [points[0]]
    for x, y in points[1:]:
        px, py = cells[-1]
        if x != px and y != py:
            raise ValueError("Route waypoints must be orthogonal")
        while (px, py) != (x, y):
            px += (x > px) - (x < px)
            py += (y > py) - (y < py)
            cells.append((px, py))
    return tuple(cells)


def validate_routes(grid, starts, exits, routes, policy):
    """Reject disconnected, cyclic, invalid or unused route tiles."""
    if policy not in ("weighted", "assigned"):
        raise ValueError("Unknown routing policy")
    height, width = len(grid), len(grid[0])
    if len(set(starts + exits)) != len(starts) + len(exits):
        raise ValueError("Duplicate entrances or destinations")
    if not starts or not exits or not routes:
        raise ValueError("Missing route network")
    terminals = set(starts + exits)
    used, origins, destinations = set(), set(), set()
    seen_paths = set()
    by_origin = defaultdict(set)
    for route in routes:
        points = route.points
        if type(route.weight) is not int or route.weight <= 0:
            raise ValueError("Route weight must be a positive integer")
        if len(points) < 2 or len(set(points)) != len(points) or points in seen_paths:
            raise ValueError("Empty, duplicate or cyclic route")
        if points[0] not in starts or points[-1] not in exits:
            raise ValueError("Invalid route endpoints")
        if terminals.intersection(points[1:-1]):
            raise ValueError("Route crosses a different entrance or destination")
        for x, y in points:
            if not (0 <= x < width and 0 <= y < height and grid[y][x] == 1):
                raise ValueError("Route crosses a non-path tile")
        if any(abs(a[0]-b[0]) + abs(a[1]-b[1]) != 1
               for a, b in zip(points, points[1:])):
            raise ValueError("Non-adjacent route tiles")
        seen_paths.add(points)
        used.update(points)
        origins.add(points[0])
        destinations.add(points[-1])
        by_origin[points[0]].add(points[-1])
    if origins != set(starts) or destinations != set(exits):
        raise ValueError("Unused entrance or destination")
    if policy == "assigned" and any(len(goals) != 1 for goals in by_origin.values()):
        raise ValueError("Assigned entrance has multiple destinations")
    if used != {(x, y) for y, row in enumerate(grid)
                for x, tile in enumerate(row) if tile == 1}:
        raise ValueError("Decorative or disconnected path tile")


def choose_route(routes, start, seed, enemy_id):
    """Choose a weighted complete route at spawn; stable across save/resume."""
    options = [i for i, route in enumerate(routes) if route.points[0] == start]
    if not options:
        raise ValueError("No route for entrance")
    rng = Random((seed << 32) ^ enemy_id)
    return rng.choices(options, weights=[routes[i].weight for i in options], k=1)[0]
