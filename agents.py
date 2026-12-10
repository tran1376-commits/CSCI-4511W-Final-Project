# defines the different agents and how they move through the maps using each pathfinding algorithm.
# also handles their decisions, route planning, and game results

import time

from environment import Sim, World, offsets_for
from maps import MAPS
from pathfinding import A_star_search, DStarLite, risk_aware_A_star_search, spacetime_search
from settings import CHASE, REACT_RISK, REACT_WINDOW, RISK_WEIGHTS, WAIT


def finished(result, name):
    """Checks if a pathfinding function is ready to use."""
    if result is None or result[0] is None:
        raise NotImplementedError(f"{name} in pathfinding.py is not finished yet")
    return result


def to_actions(path):
    """Turns a list of tiles into the moves between them."""
    return [(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:])]


def to_path(start, actions):
    """Turns a list of moves back into a path for drawing."""
    path = [start]
    for dx, dy in actions:
        path.append((path[-1][0] + dx, path[-1][1] + dy))
    return path


class PlanController:
    """Base class for algorithms that make one plan and follow it."""

    def act(self, sim):
        if self.i < len(self.actions):
            self.i += 1
            return self.actions[self.i - 1]
        return WAIT


class StaticController(PlanController):
    """Plans the whole route once using A* or risk-aware A*, then follows it."""

    def __init__(self, world, w=0.0):
        gm, self.nodes, self.path = world.gm, 0, []
        for a, b in ((gm.start, gm.obj), (gm.obj, gm.exit)):
            if w == 0:
                p, n = finished(A_star_search(gm, a, b, lambda c: 1.0), "A_star_search")
            else:
                p, n = finished(risk_aware_A_star_search(gm, a, b, world.exposure, w), "risk_aware_A_star_search")
            self.nodes += n
            self.path += p if not self.path else p[1:]
        self.actions, self.i = to_actions(self.path), 0

    def preview(self, sim):
        return self.path[self.i:]


class SpaceTimeController(PlanController):
    """Plans around the guards' timing, including waiting for a safe chance to move."""

    def __init__(self, world):
        gm, self.nodes, self.actions, self.i = world.gm, 0, [], 0
        t, pos = 0, gm.start
        for goal in (gm.obj, gm.exit):
            acts, t, n = finished(spacetime_search(world, pos, goal, t), "spacetime_search")
            self.nodes += n
            self.actions += acts
            pos = goal

    def preview(self, sim):
        return to_path(sim.pos, self.actions[self.i:])


class ReactiveController:
    """Replans every tick based on guard risk and what is happening around the agent.

    D* Lite updates the parts of its old plan that changed, while repeated A* starts a new search.
    """

    def __init__(self, world, variant="dstar"):
        self.world, self.kind = world, variant
        self.field = {}
        self.dstar, self.goal, self.last_path = None, None, []
        self.old_nodes = 0

    @property
    def nodes(self):
        return self.old_nodes + (self.dstar.nodes if self.dstar else 0)

    def make_field(self, sim):
        """Adds extra cost to risky tiles and tiles near guards that are chasing."""
        total = {}
        for k in range(1, REACT_WINDOW + 1):
            for tile, r in sim.forecast_risk(k).items():
                total[tile] = total.get(tile, 0.0) + r

        field = {tile: REACT_RISK * v / REACT_WINDOW for tile, v in total.items()}

        for g in sim.gs:
            if g.mode != CHASE:
                continue
            for dx in range(-3, 4):
                for dy in range(-3, 4):
                    d = abs(dx) + abs(dy)
                    if d <= 3:
                        tile = (g.pos[0] + dx, g.pos[1] + dy)
                        field[tile] = field.get(tile, 0.0) + 60.0 - 15.0 * d

        return field

    def cost(self, tile):
        return 1.0 + self.field.get(tile, 0.0)

    def act(self, sim):
        gm, goal = self.world.gm, sim.goal
        new_field = self.make_field(sim)

        if self.kind == "astar":
            self.field = new_field
            path, n = finished(A_star_search(gm, sim.pos, goal, self.cost), "A_star_search")
            self.old_nodes += n
            self.last_path = path
            step = path[1]

        elif self.dstar is None or goal != self.goal:
            # starts a new search when the game begins or the goal changes
            if self.dstar:
                self.old_nodes += self.dstar.nodes
            self.goal, self.field = goal, new_field
            self.dstar = DStarLite(gm, goal, sim.pos, self.cost)
            step = self.dstar.next_step()

        else:
            # only updates tiles where the risk cost changed
            changed = {t for t in self.field.keys() | new_field.keys() if self.field.get(t) != new_field.get(t)}
            self.field = new_field
            self.dstar.move(sim.pos, changed)
            step = self.dstar.next_step()

        return (step[0] - sim.pos[0], step[1] - sim.pos[1])

    def preview(self, sim):
        if self.kind == "dstar":
            return self.dstar.follow() if self.dstar else []
        return self.last_path


class NoController:
    """Placeholder for algorithms that aren't ready to run yet."""
    nodes = 0

    def act(self, sim):
        return WAIT

    def preview(self, sim):
        return []


class Alg:
    """Stores an algorithm's name, controller type, and settings."""

    def __init__(self, label, kind, **params):
        self.label, self.kind, self.params = label, kind, params
        self._problem = "unchecked"

    def make(self, world):
        controller = {"static": StaticController, "spacetime": SpaceTimeController,
                      "reactive": ReactiveController}[self.kind]
        return controller(world, **self.params)

    def problem(self):
        """Checks once if an algorithm can run and saves any errors it finds."""
        if self._problem == "unchecked":
            try:
                world = World(MAPS[0], offsets_for(MAPS[0], 1))
                self.make(world).act(Sim(world))
                self._problem = None
            except NotImplementedError as e:
                self._problem = str(e)
            except Exception as e:
                self._problem = f"{self.label} crashed in pathfinding.py: {type(e).__name__}: {e}"
        return self._problem


# list of algorithms shown in the menu
ALGORITHMS = [Alg("A* (shortest path)", "static", w=0.0)]
ALGORITHMS += [Alg(f"Risk-aware A*  w={w}", "static", w=float(w)) for w in RISK_WEIGHTS]
ALGORITHMS += [
    Alg("Space-time A*", "spacetime"),
    Alg("D* Lite (reactive)", "reactive", variant="dstar"),
    Alg("Repeated A* (reactive)", "reactive", variant="astar"),
]


def run_episode(world, alg):
    """Runs one full game without opening the window and returns its stats."""
    t0 = time.perf_counter()
    sim, ctl = Sim(world), alg.make(world)

    while sim.status == "running":
        sim.tick(ctl.act(sim))

    return dict(status=sim.status, steps=sim.steps, waits=sim.waits, ticks=sim.t, alerts=sim.alerts,
                risk=sim.risk_taken, nodes=ctl.nodes, ms=(time.perf_counter() - t0) * 1000.0)
