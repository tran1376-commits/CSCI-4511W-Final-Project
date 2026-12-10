# handles the game environment, including guard patrols, guard behavior,
# player movement, and the rules for winning or getting caught.

import random

from settings import CATCH_DIST, CHASE, CHASE_MEMORY, DIRS4, IDLE, MAX_TICKS, RETURN, WAIT


def offsets_for(gm, seed):
    """Gives each guard a random starting point in its patrol cycle."""
    r = random.Random(seed)
    return [r.randrange(1000) for _ in gm.guards]


class World:
    """Stores the map and each guard's normal schedule and risk for every tick.
    risk = tiles being watched at each tick
    exposure = average risk for each tile over a full guard cycle
    """

    def __init__(self, gm, offsets=None):
        self.gm, self.P = gm, gm.P
        offsets = offsets or [0] * len(gm.guards)

        # where each guard starts in its patrol cycle
        self.idx0 = [off % len(g.states) for g, off in zip(gm.guards, offsets)]

        self.risk = []
        for t in range(self.P):
            tick = {}
            for g, i0 in zip(gm.guards, self.idx0):
                for tile, r in g.risk[(i0 + t) % len(g.states)].items():
                    tick[tile] = max(r, tick.get(tile, 0.0))
            self.risk.append(tick)

        total = {}
        for tick in self.risk:
            for tile, r in tick.items():
                total[tile] = total.get(tile, 0.0) + r
        self.exposure = {tile: v / self.P for tile, v in total.items()}


# guards switch between patrolling, chasing, and returning to their patrol
class GuardState:
    def __init__(self, pos, facing, idx):
        self.mode, self.pos, self.facing, self.idx = IDLE, pos, facing, idx
        self.timer = 0
        self.last = None
        self.home = idx


def step_toward(gm, gs, target):
    """Moves a guard one tile closer to its target."""
    dist = gm.dist_to(target)
    best, best_tile = dist.get(gs.pos, 10 ** 9), None

    for dx, dy in DIRS4:
        n = (gs.pos[0] + dx, gs.pos[1] + dy)
        if n in dist and dist[n] < best:
            best, best_tile = dist[n], n

    if best_tile:
        gs.facing = (best_tile[0] - gs.pos[0], best_tile[1] - gs.pos[1])
        gs.pos = best_tile


def guard_step(gm, gi, gs, agent_pos):
    """Handles one guard's movement, vision, and decisions for a tick."""
    g = gm.guards[gi]

    # move the guard based on its current mode
    if gs.mode == IDLE:
        gs.idx = (gs.idx + 1) % len(g.states)
        gs.pos, gs.facing = g.states[gs.idx]
    elif gs.mode == CHASE:
        step_toward(gm, gs, gs.last)
    else:
        home_pos = g.states[gs.home][0]
        if gs.pos == home_pos:
            gs.mode, gs.idx = IDLE, gs.home
        else:
            step_toward(gm, gs, home_pos)

    # idle guards use their saved vision, while moving guards get a new vision cone
    if gs.mode == IDLE:
        vis, risk = g.vis[gs.idx], g.risk[gs.idx]
    else:
        vis, risk = gm.cone(gs.pos, gs.facing, g.rng)

    # check if the agent is visible
    if agent_pos in vis:
        gs.mode, gs.last, gs.timer = CHASE, agent_pos, CHASE_MEMORY
        return risk.get(agent_pos, 1.0)

    if gs.mode == CHASE:
        gs.timer -= 1
        if gs.timer <= 0:
            gs.mode = RETURN
            d = gm.dist_to(gs.pos)
            gs.home = min(range(len(g.states)), key=lambda i: d.get(g.states[i][0], 10 ** 9))

    return 0.0


class Sim:
    """Runs one game and keeps track of everything happening during it."""

    def __init__(self, world):
        self.world = world
        gm = world.gm
        self.pos, self.t, self.has_obj, self.status = gm.start, 0, False, "running"
        self.steps = self.waits = self.alerts = 0
        self.risk_taken = 0.0
        self.seen_now = False
        self.trail = [gm.start]
        self.gs = [GuardState(g.states[i][0], g.states[i][1], i) for g, i in zip(gm.guards, world.idx0)]

    @property
    def goal(self):
        """Returns the objective or exit depending on whether the agent has the objective."""
        gm = self.world.gm
        return gm.exit if self.has_obj else gm.obj

    @property
    def alert(self):
        """Counts how many guards are currently chasing the agent."""
        return sum(g.mode == CHASE for g in self.gs)

    def forecast_risk(self, k):
        """Predicts which tiles will be watched a few ticks from now."""
        gm, out = self.world.gm, {}

        for gi, g in enumerate(self.gs):
            gd = gm.guards[gi]
            if g.mode == IDLE:
                risk = gd.risk[(g.idx + k) % len(gd.states)]
            else:
                risk = gm.cone(g.pos, g.facing, gd.rng)[1]

            for tile, r in risk.items():
                out[tile] = max(r, out.get(tile, 0.0))

        return out

    def tick(self, action):
        """Moves the agent, updates the guards, and checks if the game has ended."""
        if self.status != "running":
            return

        gm = self.world.gm
        new_pos = (self.pos[0] + action[0], self.pos[1] + action[1])

        if action == WAIT or new_pos not in gm.open:
            self.waits += 1
        else:
            self.pos = new_pos
            self.steps += 1
            self.trail.append(new_pos)

        self.t += 1

        risk, caught = 0.0, False
        for gi, g in enumerate(self.gs):
            was_chasing = g.mode == CHASE
            risk = max(risk, guard_step(gm, gi, g, self.pos))

            if g.mode == CHASE and not was_chasing:
                self.alerts += 1

            # chasing guards can catch from a distance, but any guard catches on contact
            d = abs(g.pos[0] - self.pos[0]) + abs(g.pos[1] - self.pos[1])
            if d == 0 or (d <= CATCH_DIST and g.mode == CHASE):
                caught = True

        self.risk_taken += risk
        self.seen_now = risk > 0

        if caught:
            self.status = "caught"
            return

        if self.pos == gm.obj:
            self.has_obj = True

        if self.has_obj and self.pos == gm.exit:
            self.status = "escaped"
        elif self.t >= MAX_TICKS:
            self.status = "timeout"
