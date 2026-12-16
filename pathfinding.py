import heapq
import itertools

from settings import DIRS4, INF, PLAN_SEEN_BASE, PLAN_SEEN_COST, WAIT

# DIRS4 = the 4 directions the agent can move (up, down, left, right)
# INF = a really big number used to represent infinity or an unreachable path
# PLAN_SEEN_BASE = extra cost for stepping onto a tile that a guard is watching
# PLAN_SEEN_COST = extra cost added based on how much the tile is being watched
# WAIT = the move that lets the agent stay in the same spot for one tick


def h_manhattan(a, b):
    # distance from a to b, never overestimates on this grid
    # took this from prboelm sets, not sure if we actually need this but keeping it here
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def reconstruction(came_from, current):
    path = [current]

    while current in came_from:
        current = came_from[current]
        path.append(current)

    return path[::-1]


# gm = gamemap,


def A_star_search(gm, start, goal, step_cost):

    g_cost = {tile: float("inf") for tile in gm.open}
    g_cost[start] = 0

    came_from = {}

    f_cost = {tile: float("inf") for tile in gm.open}
    f_cost[start] = h_manhattan(start, goal)

    open_set = [(f_cost[start], start)]
    closed = set()
    nodes_checked = 0

    while open_set:
        _, current = heapq.heappop(open_set)

        if current in closed:
            continue

        closed.add(current)
        nodes_checked += 1

        if current == goal:
            return reconstruction(came_from, current), nodes_checked

        for x, y in DIRS4:
            n = (current[0] + x, current[1] + y)
            if n not in gm.open or n in closed:
                continue

            holder_g = g_cost[current] + step_cost(n)

            if holder_g < g_cost[n]:
                came_from[n] = current
                g_cost[n] = holder_g
                f_cost[n] = holder_g + h_manhattan(n, goal)
                heapq.heappush(open_set, (f_cost[n], n))

    return None, nodes_checked

    # try to return a (path nodes)
    # where path is a list of tiles from start to goal, and nodes is how many tiles were checked

    # you can delete all the raise NotImplemntedError when done, just here so you can run main.py
    # raise NotImplementedError("A_star_search in pathfinding.py is not finished yet")


def exposed_cost(tile, exposure, w):
    return 1 + (w * exposure.get(tile, 0))


# weights = w, exposure = how much each tile is watched by guards on average
def risk_aware_A_star_search(gm, start, goal, exposure, w):

    g_cost = {tile: float("inf") for tile in gm.open}
    g_cost[start] = 0

    came_from = {}

    f_cost = {tile: float("inf") for tile in gm.open}
    f_cost[start] = h_manhattan(start, goal) * w

    open_set = [(f_cost[start], start)]
    closed = set()
    nodes_checked = 0

    while open_set:
        _, current = heapq.heappop(open_set)

        if current in closed:
            continue

        closed.add(current)
        nodes_checked += 1

        if current == goal:
            return reconstruction(came_from, current), nodes_checked

        for x, y in DIRS4:
            n = (current[0] + x, current[1] + y)
            if n not in gm.open or n in closed:
                continue

            holder_g = g_cost[current] + exposed_cost(current, exposure, w)

            if holder_g < g_cost[n]:
                came_from[n] = current
                g_cost[n] = holder_g
                f_cost[n] = holder_g + (h_manhattan(n, goal) * w)
                heapq.heappush(open_set, (f_cost[n], n))

    return None, nodes_checked


def tick_risk(world, tile, tick):
    r = world.risk[tick % world.P].get(tile, 0)
    return 1 + PLAN_SEEN_BASE * (r > 0) + PLAN_SEEN_BASE * r


# t0 = starting tick
def spacetime_search(world, start, goal, t0=0):
    # searches using both position and time, so the agent can wait for guards to look away
    gm = world.gm
    P = world.P

    start_state = (start, t0 % P)

    g_cost = {start_state: 0}

    f_cost = {start_state: h_manhattan(start, goal)}

    came_from = {}

    open_set = [(f_cost[start_state], start_state)]
    closed = set()
    nodes_checked = 0

    while open_set:
        _, state = heapq.heappop(open_set)

        if state in closed:
            continue

        closed.add(state)
        nodes_checked += 1

        tile, tick = state

        if tile == goal:
            states = reconstruction(came_from, state)
            tiles = [s[0] for s in states]
            actions = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(tiles, tiles[1:])]

            end_tick = tick
            return actions, end_tick, nodes_checked
        next_tick = (tick + 1) % P

        neighbors = [(tile[0] + x, tile[1] + y) for x, y in DIRS4]
        neighbors.append(tile)

        for n in neighbors:
            if n not in gm.open:
                continue

            n_state = (n, next_tick)

            if n_state in closed:
                continue

            holder_g = g_cost[state] + tick_risk(world, tile, tick)
            if holder_g < g_cost.get(n_state, float("inf")):
                came_from[n_state] = state
                g_cost[n_state] = holder_g
                f_cost[n_state] = holder_g + h_manhattan(n, goal)
                heapq.heappush(open_set, (f_cost[n_state], n_state))
    return None, t0, nodes_checked


def _neighbors(tile, open_set):
    return [
        (tile[0] + x, tile[1] + y)
        for x, y in DIRS4
        if (tile[0] + x, tile[1] + y) in open_set
    ]


class DStarLite:
    def __init__(self, gm, goal, start, cost):
        self.gm = gm
        self.goal = goal
        self.pos = start
        self.cost = cost

        self.g = {t: float("inf") for t in gm.open}
        self.rhs = {t: float("inf") for t in gm.open}
        self.rhs[goal] = 0

        self.open_set = []
        self.km = 0
        self.nodes = 0

        self.insert(goal, self.key(goal))
        self.shortest_path()

    def h(self, tile):
        return h_manhattan(self.pos, tile)

    def insert(self, tile, key):
        heapq.heappush(self.open_set, (key[0], key[1], tile))

    def key(self, tile):
        m = min(self.g[tile], self.rhs[tile])
        return (m + self.h(tile) + self.km, m)

    def top(self):
        while self.open_set:
            k1, k2, tile = self.open_set[0]
            if (self.g[tile], self.rhs[tile]) == (float("inf"), float("inf")):
                heapq.heappop(self.open_set)
                continue
            curr = self.key(tile)
            if (k1, k2) != curr:
                heapq.heappop(self.open_set)
                heapq.heappush(self.open_set, (curr[0], curr[1], tile))
                continue
            return self.open_set[0]
        return None

    def pop(self):
        top = self.top()
        if top is None:
            return None
        return heapq.heappop(self.open_set)

    def update(self, u):
        if u != self.goal:
            best = float("inf")

            for v in _neighbors(u, self.gm.open):
                holder = self.cost(v) + self.g[v]
                best = min(best, holder)
            self.rhs[u] = best
        if self.g[u] != self.rhs[u]:
            self.insert(u, self.key(u))

    def shortest_path(self):
        while True:
            top = self.top()

            if top is None:
                break

            k1, k2, u = top
            start_key = self.key(self.pos)

            if (k1, k2) >= start_key and self.rhs[self.pos] == self.g[self.pos]:
                break

            self.pop()
            self.nodes += 1

            if self.g[u] > self.rhs[u]:
                self.g[u] = self.rhs[u]
                for v in _neighbors(u, self.gm.open):
                    self.update(v)
            elif self.g[u] < self.rhs[u]:
                self.g[u] = float("inf")
                self.update(u)
                for v in _neighbors(u, self.gm.open):
                    self.update(v)

    def move(self, new_pos, changed):
        self.km += abs(self.pos[0] - new_pos[0]) + abs(self.pos[1] - new_pos[1])
        self.pos = new_pos

        for tile in changed:
            if tile in self.gm.open:
                self.update(tile)

        self.shortest_path()

    def next_step(self):
        if self.pos == self.goal:
            return self.pos

        best_tile = self.pos
        best_cost = float("inf")

        for v in _neighbors(self.pos, self.gm.open):
            holder = self.cost(v) + self.g[v]

            if holder < best_cost:
                best_cost = holder
                best_tile = v
        return best_tile

    def follow(self):
        path = [self.pos]
        cur = self.pos
        for i in range(len(self.gm.open) + 1):
            if cur == self.goal:
                break

            next = self.next_step_from(cur)

            if next == cur:
                break

            path.append(next)
            cur = next
        return path

    def next_step_from(self, tile):
        if tile == self.goal:
            return tile

        best_tile = tile
        best_cost = float("inf")

        for v in _neighbors(tile, self.gm.open):
            holder = self.cost(v) + self.g[v]
            if holder < best_cost:
                best_cost = holder
                best_tile = v
        return best_tile
