"""Procedural map generation and validation."""

import random
import time
from collections import (
    deque,
)
from .config import (
    GRID_W,
    GRID_H,
    MODE_SINGLE,
)
from .pathfinding import (
    clamp,
    neighbors4,
)


class MapMixin:
    """Procedural map generation and validation."""

    def _carve_line(self, grid, start, goal):
        x, y = start
        gx, gy = goal
        grid[y][x] = 1
        while x != gx:
            x += 1 if gx > x else -1
            grid[y][x] = 1
        while y != gy:
            y += 1 if gy > y else -1
            grid[y][x] = 1

    def _route_metrics(self, route):
        left_moves = 0
        vertical_moves = 0
        turns = 0
        last_dir = None

        for a, b in zip(route, route[1:]):
            dx = b[0] - a[0]
            dy = b[1] - a[1]
            if dx < 0:
                left_moves += 1
            if dy != 0:
                vertical_moves += 1
            direction = (clamp(dx, -1, 1), clamp(dy, -1, 1))
            if last_dir is not None and direction != last_dir:
                turns += 1
            last_dir = direction

        return left_moves, vertical_moves, turns

    def _weighted_choice(self, options, weights, rng):
        total = sum(weights)
        if total <= 0:
            return rng.choice(options)

        pick = rng.uniform(0, total)
        running = 0.0
        for option, weight in zip(options, weights):
            running += weight
            if pick <= running:
                return option
        return options[-1]

    def _generate_coarse_route(self, col_count, row_count, start_row, end_row, rng):
        goal = (col_count - 1, end_row)

        for _ in range(800):
            min_nodes = rng.randint(16, 23)
            max_nodes = rng.randint(25, 42)
            route = [(0, start_row)]
            visited = set(route)

            for _step in range(max_nodes):
                current = route[-1]
                left_moves, vertical_moves, turns = self._route_metrics(route)

                if (
                    current == goal
                    and len(route) >= min_nodes
                    and vertical_moves >= 4
                    and turns >= 5
                    and (left_moves >= 1 or rng.random() < 0.20)
                ):
                    return route

                candidates = []
                weights = []
                distance_now = abs(current[0] - goal[0]) + abs(current[1] - goal[1])
                remaining_steps = max_nodes - len(route)

                for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                    nx = current[0] + dx
                    ny = current[1] + dy
                    nxt = (nx, ny)

                    if not (0 <= nx < col_count and 0 <= ny < row_count):
                        continue
                    if nxt in visited:
                        continue

                    distance_new = abs(nx - goal[0]) + abs(ny - goal[1])
                    if remaining_steps <= distance_now and distance_new > distance_now:
                        continue
                    if len(route) < min_nodes and nx == goal[0] and ny == goal[1]:
                        continue

                    weight = 1.0

                    if dx > 0:
                        weight += 2.4
                    elif dx < 0 and len(route) > 4:
                        weight += 1.8

                    if dy != 0:
                        weight += 2.1

                    if distance_new < distance_now:
                        weight += 1.6
                    elif len(route) < min_nodes:
                        weight += 0.8

                    if left_moves == 0 and len(route) > 7 and dx < 0:
                        weight += 3.0
                    if vertical_moves < 4 and dy != 0:
                        weight += 2.5
                    if turns < 5:
                        prev = route[-2] if len(route) >= 2 else None
                        if prev is not None:
                            prev_dir = (current[0] - prev[0], current[1] - prev[1])
                            new_dir = (dx, dy)
                            if new_dir != prev_dir:
                                weight += 1.8

                    candidates.append(nxt)
                    weights.append(weight)

                if not candidates:
                    break

                nxt = self._weighted_choice(candidates, weights, rng)
                route.append(nxt)
                visited.add(nxt)

        return self._fallback_coarse_route(col_count, row_count, start_row, end_row, rng)

    def _fallback_coarse_route(self, col_count, row_count, start_row, end_row, rng):
        route = [(0, start_row)]
        used = set(route)
        row = start_row
        col = 0

        while col < col_count - 1:
            move_right = rng.randint(2, 4)
            for _ in range(move_right):
                if col >= col_count - 1:
                    break
                col += 1
                if (col, row) not in used:
                    route.append((col, row))
                    used.add((col, row))

            choices = [r for r in range(row_count) if r != row]
            choices.sort(key=lambda r: (abs(r - row), rng.random()))
            target_row = choices[min(len(choices) - 1, rng.randint(1, 3))]
            step = 1 if target_row > row else -1
            while row != target_row:
                row += step
                if (col, row) not in used:
                    route.append((col, row))
                    used.add((col, row))

            if rng.random() < 0.55 and col > 2:
                col -= 1
                if (col, row) not in used:
                    route.append((col, row))
                    used.add((col, row))

        while row != end_row:
            step = 1 if end_row > row else -1
            row += step
            if (col, row) not in used:
                route.append((col, row))
                used.add((col, row))

        if route[-1] != (col_count - 1, end_row):
            route.append((col_count - 1, end_row))
        return route

    def _cells_from_route(self, route, xs, ys, goal):
        cells = []
        current = (xs[route[0][0]], ys[route[0][1]])
        cells.append(current)

        points = [(xs[col], ys[row]) for col, row in route[1:]]
        points.append(goal)

        for point in points:
            x, y = current
            gx, gy = point

            while x != gx:
                x += 1 if gx > x else -1
                cell = (x, y)
                if not cells or cells[-1] != cell:
                    cells.append(cell)

            while y != gy:
                y += 1 if gy > y else -1
                cell = (x, y)
                if not cells or cells[-1] != cell:
                    cells.append(cell)

            current = (gx, gy)

        return cells

    def _is_single_path(self, grid, start, goal):
        path_cells = {
            (x, y)
            for y in range(len(grid))
            for x in range(len(grid[0]))
            if grid[y][x] == 1
        }

        if start not in path_cells or goal not in path_cells:
            return False

        endpoints = 0
        for x, y in path_cells:
            degree = 0
            for nx, ny in neighbors4(x, y):
                if (nx, ny) in path_cells:
                    degree += 1

            if (x, y) in (start, goal):
                if degree != 1:
                    return False
                endpoints += 1
            elif degree != 2:
                return False

        if endpoints != 2:
            return False

        seen = set()
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            if cell in seen:
                continue
            seen.add(cell)
            x, y = cell
            for nx, ny in neighbors4(x, y):
                if (nx, ny) in path_cells and (nx, ny) not in seen:
                    queue.append((nx, ny))

        return len(seen) == len(path_cells)

    def _carve_path(self, grid, w, h, start, goal, rng):
        sx, sy = start
        gx, gy = goal

        xs = list(range(1, w - 2, 3))
        if xs[-1] != w - 3:
            xs.append(w - 3)

        base_rows = list(range(2, h - 2, 3))
        ys = sorted(set(base_rows + [sy, gy]))
        start_row = min(range(len(ys)), key=lambda i: abs(ys[i] - sy))
        end_row = min(range(len(ys)), key=lambda i: abs(ys[i] - gy))

        best_cells = None
        for _ in range(60):
            temp_grid = [[0] * w for _ in range(h)]
            route = self._generate_coarse_route(len(xs), len(ys), start_row, end_row, rng)
            cells = self._cells_from_route(route, xs, ys, (gx, gy))

            valid = True
            seen = set()
            for x, y in cells:
                if not (0 <= x < w and 0 <= y < h):
                    valid = False
                    break
                if (x, y) in seen:
                    valid = False
                    break
                seen.add((x, y))
                temp_grid[y][x] = 1

            if valid and self._is_single_path(temp_grid, start, goal):
                best_cells = cells
                break

        if best_cells is None:
            self._carve_line(grid, start, goal)
            return

        for x, y in best_cells:
            grid[y][x] = 1

    def _connect_to_any_path(self, grid, w, h, start, rng):
        # Find a connection to the existing network, not to tiles created
        # during this search. Random neighbor order varies equally short links.
        existing = {(x, y) for y in range(h) for x in range(w)
                    if grid[y][x] == 1}
        if start in existing:
            return
        queue = deque([start])
        parents = {start: None}
        while queue:
            cell = queue.popleft()
            if cell in existing:
                while cell is not None:
                    x, y = cell
                    grid[y][x] = 1
                    cell = parents[cell]
                return
            neighbors = neighbors4(*cell)
            rng.shuffle(neighbors)
            for nx, ny in neighbors:
                point = (nx, ny)
                if 1 <= nx < w - 1 and 1 <= ny < h - 1 and point not in parents:
                    parents[point] = cell
                    queue.append(point)
        raise ValueError("Cannot connect entrance or exit to the existing path")

    def new_map(self, mode):
        w, h = (GRID_W, GRID_H)
        grid = [[0] * w for _ in range(h)]
        starts = []
        exits = []
        rng = random.Random(int(time.time() * 1000) % 2**32)
        if mode == MODE_SINGLE:
            lane_rows = list(range(2, h - 2, 3))
            middle_rows = lane_rows[1:-1] or lane_rows

            sx, sy = (1, rng.choice(middle_rows))
            exit_choices = [row for row in lane_rows if row != sy]
            gx, gy = (w - 2, rng.choice(exit_choices))
            starts = [(sx, sy)]
            exits = [(gx, gy)]
            self._carve_path(grid, w, h, (sx, sy), (gx, gy), rng)
        else:
            sside = rng.choice(["L", "T", "B"])
            sx = 1 if sside == "L" else rng.randint(2, w - 3)
            sy = rng.randint(2, h - 3) if sside == "L" else 1 if sside == "T" else h - 2
            eside = rng.choice(["R", "B"])
            gx = w - 2 if eside == "R" else rng.randint(2, w - 3)
            gy = rng.randint(2, h - 3) if eside == "R" else h - 2
            starts.append((sx, sy))
            exits.append((gx, gy))
            self._carve_path(grid, w, h, (sx, sy), (gx, gy), rng)
            for _ in range(rng.randint(1, 2)):
                side = rng.choice(["L", "T", "B"])
                xs = 1 if side == "L" else rng.randint(2, w - 3)
                ys = (
                    rng.randint(2, h - 3)
                    if side == "L"
                    else 1 if side == "T" else h - 2
                )
                starts.append((xs, ys))
                self._connect_to_any_path(grid, w, h, (xs, ys), rng)
            for _ in range(rng.randint(0, 1)):
                side = rng.choice(["R", "B"])
                xe = w - 2 if side == "R" else rng.randint(2, w - 3)
                ye = rng.randint(2, h - 3) if side == "R" else h - 2
                exits.append((xe, ye))
                self._connect_to_any_path(grid, w, h, (xe, ye), rng)
        for sx, sy in starts:
            grid[sy][sx] = 1
        for ex, ey in exits:
            grid[ey][ex] = 1
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                if grid[y][x] == 1:
                    continue
                mind = 99
                for nx, ny in [
                    (x + 1, y),
                    (x - 1, y),
                    (x, y + 1),
                    (x, y - 1),
                    (x + 2, y),
                    (x - 2, y),
                    (x, y + 2),
                    (x, y - 2),
                ]:
                    if 0 <= nx < w and 0 <= ny < h and (grid[ny][nx] == 1):
                        d = abs(nx - x) + abs(ny - y)
                        mind = min(mind, d)
                if 1 <= mind <= 2:
                    grid[y][x] = 2
        return (grid, starts, exits)
