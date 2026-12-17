# NOTE: Most of this code is from my internship (co-developed), 
# where it was used to run tests and collect stats.
# I changed it to run every pathfinding algorithm on every map and save results.csv.

# runs every algorithm on every map and saves the stats to results.csv for the report.

import csv

from agents import ALGORITHMS, run_episode
from environment import World, offsets_for
from maps import MAPS
from settings import RUN_COUNT

HEADER = ["map", "algorithm", "runs", "escaped_pct", "caught_pct", "avg_time_escaped",
          "avg_alerts", "avg_risk", "avg_nodes", "avg_ms"]


def summarize(map_name, label, res):
    """Gets the average stats and escape/caught percentages from the games."""
    escaped = [r for r in res if r["status"] == "escaped"]

    avg = lambda key, rs: sum(r[key] for r in rs) / len(rs) if rs else None

    return dict(map=map_name, algorithm=label, runs=len(res),
                escaped_pct=100 * len(escaped) / len(res),
                caught_pct=100 * sum(r["status"] == "caught" for r in res) / len(res),
                avg_time_escaped=avg("ticks", escaped),
                avg_alerts=avg("alerts", res), avg_risk=avg("risk", res),
                avg_nodes=avg("nodes", res), avg_ms=avg("ms", res))


def write_csv(path, header, rows):
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for row in rows:
            writer.writerow([round(v, 2) if isinstance(v, float) else v for v in row])


def save_csv(rows, path="results.csv"):
    """Saves the results to a CSV file."""
    write_csv(path, HEADER, [[r[k] if r[k] is not None else "" for k in HEADER] for r in rows])
    return path


def unfinished(algs=None):
    """Finds algorithms that aren't ready to run yet."""
    return [(a.label, a.problem()) for a in (algs or ALGORITHMS) if a.problem()]


class Batch:
    """Runs every working algorithm on every map and keeps track of the results."""

    def __init__(self, runs=RUN_COUNT):
        self.runs = runs
        self.algs = [a for a in ALGORITHMS if not a.problem()]
        self.todo = [(gm, a, seed) for gm in MAPS for a in self.algs for seed in range(1, runs + 1)]
        self.total, self.i, self.results, self.crashed = len(self.todo), 0, {}, {}

    @property
    def finished(self):
        return self.i >= self.total

    @property
    def current(self):
        gm, alg, _ = self.todo[min(self.i, self.total - 1)]
        return gm.name, alg.label

    def step(self):
        gm, alg, seed = self.todo[self.i]
        self.i += 1

        if (gm.name, alg.label) in self.crashed:
            return

        try:
            res = run_episode(World(gm, offsets_for(gm, seed)), alg)
        except Exception as e:
            self.crashed[(gm.name, alg.label)] = f"{type(e).__name__}: {e}"
            self.results.pop((gm.name, alg.label), None)
            return

        self.results.setdefault((gm.name, alg.label), []).append(res)

    def rows(self):
        return [summarize(gm.name, a.label, self.results[(gm.name, a.label)])
                for gm in MAPS for a in self.algs if (gm.name, a.label) in self.results]

    def skipped(self):
        """Lists algorithms that were skipped or crashed."""
        return unfinished() + [(f"{label} ({name} map)", why) for (name, label), why in self.crashed.items()]
