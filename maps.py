# handles the game maps, guard patrol routes, and what each guard can see.

import math
from collections import deque
from math import gcd

from settings import DIRS4, LEFT, RIGHT, UP, DOWN, VISION_COS2, sign


def patrol(*pts, rng=3):
    """Makes a guard walk between the given points and repeat the route.

    pts are the coordinates the guard walks between.
    rng is how far the guard can see, measured in tiles.
    """

    return dict(kind="patrol", pts=pts, rng=rng)


def sentry(pos, dirs, hold=3, rng=3):
    """Makes a guard stay in one spot and turn to look in different directions.

    dirs is the list of directions the guard faces.
    hold is how many ticks the guard stays facing each direction.
    rng is how far the guard can see.
    """

    return dict(kind="sentry", pos=pos, dirs=dirs, hold=hold, rng=rng)


# S = start, O = objective, E = exit, # = wall

# easy: three guards with short vision and plenty of room to move around them
EASY_ROWS = [
    "##################",
    "#S...............#",
    "#.....##....##...#",
    "#.....##....##...#",
    "#................#",
    "#..##........##..#",
    "#..##........##..#",
    "#................#",
    "#.....##....##..O#",
    "#.....##....##...#",
    "#E...............#",
    "##################",
]


EASY_GUARDS = [
    patrol((5, 4), (11, 4), rng=2),
    sentry((8, 7), [LEFT, RIGHT], hold=4, rng=3),
    sentry((16, 5), [UP, LEFT, DOWN, LEFT], hold=3, rng=3),
]

# medium: the top hallway is watched by patrols, while the longer bottom route is less guarded
MEDIUM_ROWS = [
    "##########################",
    "#S.....#........#........#",
    "#......#........#......O.#",
    "#......#..##....#....##..#",
    "#........................#",
    "#......#........#........#",
    "#.######################.#",
    "#......#........#........#",
    "#......#..##....#....##..#",
    "#........................#",
    "#......#........#........#",
    "#......#..##....#....##..#",
    "#......#........#........#",
    "#E.....#........#........#",
    "##########################",
]
MEDIUM_GUARDS = [
    patrol((9, 4), (16, 4), rng=3),
    patrol((2, 4), (6, 4), rng=3),
    sentry((18, 1), [RIGHT, DOWN], hold=4, rng=4),
    sentry((20, 12), [LEFT, UP, RIGHT, DOWN], hold=3, rng=3),
    patrol((3, 12), (5, 12), rng=2),
]

# hard: a bigger map with a heavily watched shortcut and a longer route near the bottom
HARD_ROWS = [
    "#################################",
    "#S.........#..........#.........#",
    "#..........#..........#......O..#",
    "#......##..#..........#..##.....#",
    "#...............................#",
    "#..........#..........#.........#",
    "#......##..#..........#..##.....#",
    "#..........#..........#.........#",
    "#.#############################.#",
    "#..........#..........#.........#",
    "#......##..#..........#..##.....#",
    "#..........#..........#.........#",
    "#...............................#",
    "#..........#..........#.........#",
    "#......##..#..........#..##.....#",
    "#..........#..........#.........#",
    "#E.........#..........#.........#",
    "#################################",
]
HARD_GUARDS = [
    patrol((4, 4), (28, 4), rng=3),
    sentry((16, 6), [LEFT, UP, RIGHT, DOWN], hold=3, rng=3),
    sentry((16, 14), [LEFT, UP, RIGHT, DOWN], hold=3, rng=3),
    sentry((10, 12), [LEFT, RIGHT], hold=5, rng=3),
    sentry((24, 12), [LEFT, RIGHT], hold=5, rng=3),
    patrol((3, 14), (3, 16), rng=2),
    patrol((29, 14), (29, 16), rng=2),
]


def tile_risk(pos, tile, rng):
    """Figures out how risky a tile is when a guard can see it.

    Tiles closer to the guard have higher risk. The value drops with distance,
    but never goes below 0.2.
    """

    d = math.hypot(tile[0] - pos[0], tile[1] - pos[1])  # straight-line distance
    if d <= 1:
        return 1.0
    return max(0.2, 1.0 - 0.8 * (d - 1) / max(1, rng - 1))


def line_of_sight(walls, a, b):
    """Checks if a wall is blocking the view between two tiles.

    Bresenham's line algorithm checks the tiles between them.
    """

    x0, y0 = a
    x1, y1 = b
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1  # direction to move along the x and y axes
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    x, y = x0, y0
    while (x, y) != (x1, y1):
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x += sx
        if e2 < dx:
            err += dx
            y += sy
        # the target tile itself doesn't block the guard's view
        if (x, y) != (x1, y1) and (x, y) in walls:
            return False
    return True


def cone_vision(walls, pos, facing, rng):
    """Gets all the tiles a guard can see based on its direction and vision range."""

    gx, gy = pos
    fx, fy = facing
    seen = {pos}  # guards can always see the tile they're standing on

    # only check the area around the guard instead of the entire map
    for y in range(gy - rng, gy + rng + 1):
        for x in range(gx - rng, gx + rng + 1):
            dx, dy = x - gx, y - gy
            d2 = dx * dx + dy * dy  # squared distance avoids needing a square root
            if d2 == 0 or d2 > rng * rng or (x, y) in walls:
                continue

            # check that the tile is in front of the guard and inside its vision cone
            dot = dx * fx + dy * fy
            if dot <= 0 or dot * dot < VISION_COS2 * d2:
                continue

            # even a tile inside the cone can't be seen through a wall
            if line_of_sight(walls, pos, (x, y)):
                seen.add((x, y))
    return seen


def patrol_states(pts):
    """Builds the positions and directions a patrol guard follows during one full loop."""

    path = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        dx, dy = sign(b[0] - a[0]), sign(b[1] - a[1])  # -1, 0, or 1 for each direction
        assert dx == 0 or dy == 0, "patrol segments must be straight"
        while path[-1] != b:
            path.append((path[-1][0] + dx, path[-1][1] + dy))

    # add the return trip, skipping the endpoints so the guard doesn't pause there
    loop = path + path[-2:0:-1]
    nxt = lambda i: loop[(i + 1) % len(loop)]

    # the guard faces whichever direction it moves next
    return [(p, (sign(nxt(i)[0] - p[0]), sign(nxt(i)[1] - p[1]))) for i, p in enumerate(loop)]


class Guard:
    """Stores a guard's repeating movement schedule, vision, and risk values."""

    def __init__(self, walls, spec):
        self.spec, self.rng = spec, spec["rng"]
        if spec["kind"] == "patrol":
            self.states = patrol_states(spec["pts"])
        else:
            # sentries stay in one spot and turn after holding each direction for a few ticks
            self.states = [(spec["pos"], d) for d in spec["dirs"] for _ in range(spec["hold"])]

        # calculate vision and risk ahead of time instead of doing it every tick
        self.vis = [cone_vision(walls, p, f, self.rng) for p, f in self.states]
        self.risk = [{c: tile_risk(p, c, self.rng) for c in vs} for (p, _), vs in zip(self.states, self.vis)]


class GameMap:
    """Stores the parts of a level that stay the same while the game is running."""

    def __init__(self, name, rows, guard_specs):
        self.name, self.rows = name, rows
        self.h, self.w = len(rows), len(rows[0])
        assert all(len(r) == self.w for r in rows), f"{name}: rows must all be the same width"
        self.walls, self.open = set(), set()  # sets make checking tiles much faster
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c == "#":
                    self.walls.add((x, y))
                    continue
                self.open.add((x, y))
                if c == "S":
                    self.start = (x, y)
                elif c == "O":
                    self.obj = (x, y)
                elif c == "E":
                    self.exit = (x, y)

        self._dist, self._cones = {}, {}  # save results so they don't have to be calculated again
        self.guards = [Guard(self.walls, g) for g in guard_specs]
        for i, g in enumerate(self.guards):
            assert all(pos in self.open for pos, _ in g.states), f"{name}: guard {i} walks into a wall"
            assert all(self.start not in v for v in g.vis), f"{name}: guard {i} can see the start tile"

        # each guard has its own loop length, but all the loops line up again after P ticks
        # P is the least common multiple (LCM) of their loop lengths
        self.P = 1
        for g in self.guards:
            self.P = self.P * len(g.states) // gcd(self.P, len(g.states))

        # shortest possible route from start to objective to exit, without considering guards
        self.shortest = self.dist_to(self.obj)[self.start] + self.dist_to(self.exit)[self.obj]

    def guard_summary(self):
        moving = sum(g.spec["kind"] == "patrol" for g in self.guards)
        return f"{len(self.guards)} guards ({moving} moving, {len(self.guards) - moving} standing)"

    def dist_to(self, target):
        """Gets the walking distance from every open tile to the target.

        Uses breadth-first search, and saves the result since the map doesn't change.
        """

        if target not in self._dist:
            dist, q = {target: 0}, deque([target])
            while q:
                c = q.popleft()
                for dx, dy in DIRS4:
                    n = (c[0] + dx, c[1] + dy)
                    if n in self.open and n not in dist:
                        dist[n] = dist[c] + 1
                        q.append(n)
            self._dist[target] = dist
        return self._dist[target]

    def cone(self, pos, facing, rng):
        """Gets the visible tiles and their risk for a guard outside its normal route.

        For example, this is used when a guard starts chasing the player.
        """

        key = (pos, facing, rng)
        if key not in self._cones:
            vs = cone_vision(self.walls, pos, facing, rng)
            self._cones[key] = (vs, {c: tile_risk(pos, c, rng) for c in vs})
        return self._cones[key]


MAPS = [GameMap("easy", EASY_ROWS, EASY_GUARDS), GameMap("medium", MEDIUM_ROWS, MEDIUM_GUARDS),
        GameMap("hard", HARD_ROWS, HARD_GUARDS)]