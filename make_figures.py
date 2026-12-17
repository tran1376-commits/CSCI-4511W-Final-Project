# NOTE: Most of this code is from my internship (co-developed), 
# where it was used to make charts from results.
# I changed it to draw the maps, escape rates, search effort, and other figures for this project.

"""Creates the report figures using the benchmark results.

    Run with python make_figures.py to save PNG and PDF versions in ./figures.
    """
import csv
import math
import os
import sys

import matplotlib

matplotlib.use("Agg")  # saves plots to files instead of opening a window
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.gridspec import GridSpec
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Polygon, Rectangle

from environment import World
from maps import MAPS

OUT = "figures"
MAP_NAMES = [gm.name for gm in MAPS]
GM = {gm.name: gm for gm in MAPS}

# colors that are easier to tell apart, including for colorblind readers
BLUE, ORANGE, GREEN, VERMILION, PURPLE, SKY, GREY = "#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#6B7280"
MAP_COLORS = {"easy": SKY, "medium": BLUE, "hard": "#0B2E5C"}  # darker colors mean harder maps
FAMILY_COLORS = {"astar": GREY, "risk": BLUE, "spacetime": GREEN, "dstar": PURPLE, "repeated": ORANGE}
EXPOSURE_CMAP = LinearSegmentedColormap.from_list("exposure", ["#F8FAFC", "#FDE7B0", "#F59E0B", "#B91C1C", "#450A0A"])

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["CMU Serif", "Computer Modern Roman", "DejaVu Serif"],
    "mathtext.fontset": "cm", "font.size": 10, "axes.titlesize": 11, "axes.labelsize": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.alpha": 0.25, "grid.linewidth": 0.6, "legend.frameon": False, "legend.fontsize": 9,
    "xtick.labelsize": 8.5, "ytick.labelsize": 9, "figure.dpi": 110, "savefig.dpi": 300, "savefig.bbox": "tight",
})


# ---------------------------------------------------------------------------
# a few helper functions
# ---------------------------------------------------------------------------
def load(path):
    """Reads a CSV file and returns its rows, or None if it is not there yet."""
    if not os.path.exists(path):
        print(f"  (skipping figures that need {path})", file=sys.stderr)
        return None
    with open(path) as fh:
        return list(csv.DictReader(fh))


def num(row, key):
    """Converts a CSV value to a number. Empty cells become nan."""
    return float(row[key]) if row[key] != "" else math.nan


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(f"{OUT}/{name}.png")
    fig.savefig(f"{OUT}/{name}.pdf")  # vector version, the one to \includegraphics in latex
    plt.close(fig)
    print("  wrote", name, file=sys.stderr)


def wilson(escaped, n, z=1.96):
    """Calculates a 95% confidence interval for the escape rate."""
    p = escaped / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * max(0, centre - half), 100 * min(1, centre + half)


def family(alg):
    for key, word in (("risk", "Risk-aware"), ("spacetime", "Space-time"), ("dstar", "D*"), ("repeated", "Repeated")):
        if alg.startswith(word):
            return key
    return "astar"


def short(alg):
    """Shortens algorithm names so they fit on the graph."""
    return (alg.replace("Risk-aware A*  w=", "Risk-aware\nw=").replace(" (shortest path)", "")
            .replace(" (reactive)", "").replace("Space-time A*", "Space-time\nA*").replace("Repeated A*", "Repeated\nA*"))


def table(rows):
    """Organizes the CSV rows by map and keeps the algorithms in their original order."""
    by_map = {m: {r["algorithm"]: r for r in rows if r["map"] == m} for m in MAP_NAMES}
    algs = []
    for r in rows:
        if r["algorithm"] not in algs:
            algs.append(r["algorithm"])
    return by_map, algs


def grouped_bars(ax, algs, values, maps=MAP_NAMES, errors=None, labels=None, fmt="{:.0f}"):
    """Draws grouped bars to compare the algorithms across the maps."""
    width = 0.8 / len(maps)
    for j, m in enumerate(maps):
        xs = np.arange(len(algs)) + (j - (len(maps) - 1) / 2) * width
        ys = np.array([values[m].get(a, math.nan) for a in algs])
        ax.bar(xs, ys, width * 0.92, color=MAP_COLORS[m], label=m.title(), zorder=3)
        tops = ys.copy()
        if errors:
            lo = np.maximum(0, [ys[i] - errors[m][a][0] if a in errors[m] else 0 for i, a in enumerate(algs)])  # keep the error bar from going below zero because of rounding
            hi = np.maximum(0, [errors[m][a][1] - ys[i] if a in errors[m] else 0 for i, a in enumerate(algs)])
            ax.errorbar(xs, ys, yerr=[lo, hi], fmt="none", ecolor="#111827", elinewidth=0.9, capsize=2, zorder=4)
            tops = ys + hi
        if labels:
            for x, y, top in zip(xs, ys, tops):
                if not math.isnan(y):
                    ax.text(x, top * 1.02 if ax.get_yscale() == "log" else top + 1.2, fmt.format(y), ha="center", va="bottom", fontsize=6.5, color="#374151")
    ax.set_xticks(np.arange(len(algs)))
    ax.set_xticklabels([short(a) for a in algs])
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="x", visible=False)


# ---------------------------------------------------------------------------
# drawing the maps (these do not need benchmark CSV files)
# ---------------------------------------------------------------------------
def draw_board(ax, gm):
    """Draws the map, including walls, exposure, guards, start, objective, and exit."""
    img = np.zeros((gm.h, gm.w, 3))
    expo = World(gm).exposure
    vmax = max(expo.values())
    for y in range(gm.h):
        for x in range(gm.w):
            img[y, x] = (0.28, 0.33, 0.41) if (x, y) in gm.walls else EXPOSURE_CMAP(expo.get((x, y), 0.0) / vmax)[:3]
    im = ax.imshow(img, extent=(0, gm.w, gm.h, 0), interpolation="nearest", cmap=EXPOSURE_CMAP, vmin=0, vmax=vmax)
    ax.set_xlim(0, gm.w)
    ax.set_ylim(gm.h, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.grid(False)

    for g in gm.guards:
        if g.spec["kind"] == "patrol":  # show the path this guard patrols
            pts = [(x + 0.5, y + 0.5) for x, y in g.spec["pts"]]
            ax.plot(*zip(*pts), ls=(0, (3, 2)), color="#7F1D1D", lw=1.4, zorder=3)
        (x, y), (fx, fy) = g.states[0]
        ax.add_patch(Circle((x + 0.5, y + 0.5), 0.36, fc="#7F1D1D", ec="white", lw=1, zorder=5))
        ax.annotate("", xy=(x + 0.5 + fx * 0.8, y + 0.5 + fy * 0.8), xytext=(x + 0.5, y + 0.5),
                    arrowprops=dict(arrowstyle="-|>", color="white", lw=1, mutation_scale=7), zorder=6)

    sx, sy = gm.start
    ox, oy = gm.obj
    ex, ey = gm.exit
    ax.add_patch(Circle((sx + 0.5, sy + 0.5), 0.42, fc=BLUE, ec="white", lw=1, zorder=6))
    ax.add_patch(Polygon([(ox + .5, oy + .02), (ox + .98, oy + .5), (ox + .5, oy + .98), (ox + .02, oy + .5)], fc="#EAB308", ec="#854D0E", lw=1, zorder=6))
    ax.add_patch(Rectangle((ex + .1, ey + .1), .8, .8, fc=GREEN, ec="white", lw=1, zorder=6))
    for (x, y), letter, colour in (((sx, sy), "S", "white"), ((ox, oy), "O", "#422006"), ((ex, ey), "E", "white")):
        ax.text(x + 0.5, y + 0.53, letter, ha="center", va="center", fontsize=7, fontweight="bold", color=colour, zorder=7)
    return im


def board_legend(ax, extra=()):
    items = [Line2D([], [], marker="o", ls="", mfc="#7F1D1D", mec="white", ms=7, label="Guard (arrow = facing)"),
             Line2D([], [], color="#7F1D1D", ls=(0, (3, 2)), lw=1.4, label="Patrol route"),
             Line2D([], [], marker="o", ls="", mfc=BLUE, mec="white", ms=7, label="Start"),
             Line2D([], [], marker="D", ls="", mfc="#EAB308", mec="#854D0E", ms=6, label="Objective"),
             Line2D([], [], marker="s", ls="", mfc=GREEN, mec="white", ms=7, label="Exit")]
    ax.legend(handles=items + list(extra), loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=5, columnspacing=1.2, handletextpad=0.3)


def map_figures():
    for gm in MAPS:
        fig, ax = plt.subplots(figsize=(gm.w * 0.27 + 0.6, gm.h * 0.27 + 0.9))
        im = draw_board(ax, gm)
        fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02, label="average exposure (risk over one guard cycle)")
        board_legend(ax)
        save(fig, f"map_{gm.name}")

    # put all three maps next to each other with one shared colorbar
    fig = plt.figure(figsize=(14, 4.4))
    gs = GridSpec(1, 4, width_ratios=[gm.w for gm in MAPS] + [1.2], wspace=0.06)
    for i, gm in enumerate(MAPS):
        ax = fig.add_subplot(gs[i])
        im = draw_board(ax, gm)
        ax.set_title(f"{gm.name.title()}: {gm.guard_summary()}", fontsize=10)
    cax = fig.add_subplot(gs[3])
    fig.colorbar(im, cax=cax, label="average exposure")
    cax.set_box_aspect(8)
    save(fig, "maps_overview")


# ---------------------------------------------------------------------------
# figures made from results.csv (python main.py --bench)
# ---------------------------------------------------------------------------
def escape_rate_figure(by_map, algs):
    """Compares the escape rates for each algorithm and map."""
    values = {m: {a: num(r, "escaped_pct") for a, r in by_map[m].items()} for m in MAP_NAMES}
    errors = {m: {a: wilson(round(num(r, "escaped_pct") * int(r["runs"]) / 100), int(r["runs"])) for a, r in by_map[m].items()} for m in MAP_NAMES}
    fig, ax = plt.subplots(figsize=(11, 4.2))
    grouped_bars(ax, algs, values, errors=errors, labels=True)
    ax.set_ylabel("Games escaped (%)")
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 20))
    runs = next(iter(by_map["easy"].values()))["runs"]
    ax.set_title(f"Escape rate by algorithm and map ({runs} games each, bars show 95% Wilson intervals)")
    ax.legend(ncol=3, loc="upper left", bbox_to_anchor=(0.0, 1.0))
    save(fig, "escape_rate")


def escape_heatmap(by_map, algs):
    """Shows escape rates in a heatmap, with algorithms as rows and maps as columns."""
    grid = np.array([[num(by_map[m][a], "escaped_pct") if a in by_map[m] else math.nan for m in MAP_NAMES] for a in algs])
    fig, ax = plt.subplots(figsize=(5.2, 0.5 * len(algs) + 1.2))
    im = ax.imshow(grid, cmap="RdYlGn", vmin=0, vmax=100, aspect="auto")
    ax.grid(False)
    for i, a in enumerate(algs):
        for j, m in enumerate(MAP_NAMES):
            if a not in by_map[m]:
                continue
            t = num(by_map[m][a], "avg_time_escaped")
            ax.text(j, i - 0.08, f"{grid[i, j]:.0f}%", ha="center", va="center", fontsize=10, fontweight="bold", color="#111827")
            ax.text(j, i + 0.27, "no escapes" if math.isnan(t) else f"{t:.0f} ticks", ha="center", va="center", fontsize=7, color="#374151")
    ax.set_xticks(range(len(MAP_NAMES)))
    ax.set_xticklabels([m.title() for m in MAP_NAMES])
    ax.set_yticks(range(len(algs)))
    ax.set_yticklabels([short(a).replace("\n", " ") for a in algs])
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03, label="Games escaped (%)")
    save(fig, "escape_heatmap")


def place_labels(fig, ax, items):
    """Places labels around graph points without covering other labels or points."""
    fig.canvas.draw()  # render once so matplotlib knows the text sizes
    renderer, px = fig.canvas.get_renderer(), fig.dpi / 72
    spots = [(8, 6, "left", "bottom"), (-8, 6, "right", "bottom"), (8, -6, "left", "top"), (-8, -6, "right", "top")]
    centres = [ax.transData.transform((x, y)) for x, y, _ in items]
    taken = [(cx - 6 * px, cy - 6 * px, cx + 6 * px, cy + 6 * px) for cx, cy in centres]  # save the space around each point
    area = ax.get_window_extent()
    for x, y, text in items:
        for dx, dy, ha, va in spots:
            label = ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va, fontsize=7.5)
            b = label.get_window_extent(renderer)
            clear = all(b.x1 < t[0] or b.x0 > t[2] or b.y1 < t[1] or b.y0 > t[3] for t in taken)
            inside = area.x0 <= b.x0 and b.x1 <= area.x1 and area.y0 <= b.y0 and b.y1 <= area.y1
            if clear and inside:
                break
            label.remove()
        else:  # if all spots are taken, use the first one anyway
            label = ax.annotate(text, (x, y), xytext=spots[0][:2], textcoords="offset points", ha="left", va="bottom", fontsize=7.5)
            b = label.get_window_extent(renderer)
        taken.append((b.x0, b.y0, b.x1, b.y1))


def tradeoff_figure(by_map):
    """Compares how safe each algorithm is against how long its route takes."""
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for ax, m in zip(axes, MAP_NAMES):
        groups, labels = {}, []  # combine algorithms that ended up at the same point
        for a, r in by_map[m].items():
            t = num(r, "avg_time_escaped")
            if not math.isnan(t):
                groups.setdefault((round(t - GM[m].shortest, 1), round(num(r, "escaped_pct"), 1)), []).append(a)
        risk = sorted((p, al) for p, al in groups.items() if family(al[0]) == "risk")
        if len(risk) > 1:  # connect risk-aware results to show how changing the weight affects them
            ax.plot([p[0] for p, _ in risk], [p[1] for p, _ in risk], color=BLUE, lw=1, alpha=0.5, zorder=2)
        for (x, y), names in groups.items():
            fam = family(names[0])
            ax.scatter(x, y, s=70, color=FAMILY_COLORS[fam], edgecolor="white", linewidth=0.8, zorder=4)
            # use the weight for risk-aware A* labels and the algorithm name for everything else
            ws = [a.split("w=")[1] for a in names if family(a) == "risk"]
            parts = [f"w={ws[0]}" if len(ws) == 1 else f"w={ws[0]}–{ws[-1]}"] if ws else []
            parts += [short(a).replace("\n", " ") for a in names if family(a) != "risk"]
            label = "\n".join(parts)
            labels.append((x, y, label))
        never = [a for a, r in by_map[m].items() if math.isnan(num(r, "avg_time_escaped"))]
        if never:
            ax.text(0.97, 0.04, "never escaped: " + ", ".join(short(a).replace("\n", " ") for a in never), transform=ax.transAxes,
                    ha="right", fontsize=7.5, color=GREY)
        ax.set_title(f"{m.title()} map")
        ax.set_xlabel("Extra ticks over the shortest route")
        ax.set_ylim(-5, 112)
        ax.margins(x=0.22)
        place_labels(fig, ax, labels)
    axes[0].set_ylabel("Games escaped (%)")
    fig.legend(handles=[Line2D([], [], marker="o", ls="", color=FAMILY_COLORS[k], label=n)
                        for k, n in (("risk", "Risk-aware A*"), ("spacetime", "Space-time A*"), ("dstar", "D* Lite"), ("repeated", "Repeated A*"))],
               loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.07))
    fig.suptitle("Safety against speed", y=1.02, fontsize=12, fontweight="bold")
    save(fig, "tradeoff")


def effort_figure(by_map, algs):
    """Compares how many nodes and how much time each algorithm uses."""
    fig, axes = plt.subplots(2, 1, figsize=(11, 6.4), sharex=True)
    for ax, key, title, fmt in ((axes[0], "avg_nodes", "Nodes expanded per game", "{:.0f}"), (axes[1], "avg_ms", "Wall-clock time per game (ms)", "{:.1f}")):
        values = {m: {a: num(r, key) for a, r in by_map[m].items()} for m in MAP_NAMES}
        grouped_bars(ax, algs, values, labels=True, fmt=fmt)
        ax.set_yscale("log")
        ax.set_title(title, loc="left")
    axes[0].legend(ncol=3, loc="upper left")
    save(fig, "search_effort")


def reactive_figure(by_map):
    """Compares the work D* Lite and Repeated A* do during reactive runs."""
    names = [("D* Lite (reactive)", PURPLE), ("Repeated A* (reactive)", ORANGE)]
    if not all(a in by_map[m] for a, _ in names for m in MAP_NAMES):
        return
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    for ax, key, title in ((axes[0], "avg_nodes", "Nodes expanded per game"), (axes[1], "avg_ms", "Wall-clock time per game (ms)")):
        for j, (a, colour) in enumerate(names):
            xs = np.arange(3) + (j - 0.5) * 0.36
            ys = [num(by_map[m][a], key) for m in MAP_NAMES]
            ax.bar(xs, ys, 0.34, color=colour, label=a.replace(" (reactive)", ""), zorder=3)
            for x, y in zip(xs, ys):
                ax.text(x, y * 1.02, f"{y:.0f}", ha="center", va="bottom", fontsize=8)
        d, r = [[num(by_map[m][a], key) for m in MAP_NAMES] for a, _ in names]
        for i in range(3):  # show the D* Lite to Repeated A* ratio above each pair
            ax.text(i, max(d[i], r[i]) * 1.14, f"{d[i] / r[i]:.2f}×", ha="center", fontsize=8.5, fontweight="bold", color="#111827")
        ax.set_xticks(range(3))
        ax.set_xticklabels([m.title() for m in MAP_NAMES])
        ax.set_title(title, loc="left")
        ax.set_ylim(0, max(d + r) * 1.3)
        ax.grid(axis="x", visible=False)
    axes[0].legend(loc="upper left")
    fig.suptitle("D* Lite against Repeated A* (ratio = D* Lite / Repeated A*)", y=1.03, fontsize=11, fontweight="bold")
    fig.tight_layout()
    save(fig, "reactive_effort")


def danger_figure(by_map, algs):
    """Compares how often guards notice the player and how much risk each algorithm takes."""
    fig, axes = plt.subplots(2, 1, figsize=(11, 6.2), sharex=True)
    for ax, key, title in ((axes[0], "avg_alerts", "Alerts per game (guards that started a chase)"), (axes[1], "avg_risk", "Risk taken per game")):
        values = {m: {a: num(r, key) for a, r in by_map[m].items()} for m in MAP_NAMES}
        grouped_bars(ax, algs, values, labels=True, fmt="{:.2f}" if key == "avg_alerts" else "{:.1f}")
        ax.set_title(title, loc="left")
    axes[0].legend(ncol=3, loc="upper left")
    save(fig, "danger")


if __name__ == "__main__":
    print("making figures...", file=sys.stderr)
    map_figures()
    results = load("results.csv")
    if results:
        by_map, algs = table(results)
        escape_rate_figure(by_map, algs)
        escape_heatmap(by_map, algs)
        tradeoff_figure(by_map)
        effort_figure(by_map, algs)
        reactive_figure(by_map)
        danger_figure(by_map, algs)
    print(f"done, figures are in ./{OUT}", file=sys.stderr)
