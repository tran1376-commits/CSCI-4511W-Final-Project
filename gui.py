# NOTE: This project is based in part on work from a previous internship.
# Some code and ideas were adapted and rewritten for this project.
#
# handles the pygame window, drawing the map, showing the controls,
# running games, and displaying benchmark results.

import random
import time
import traceback

import pygame

from agents import ALGORITHMS, NoController
from benchmark import Batch, save_csv
from environment import Sim, World, offsets_for
from maps import MAPS
from settings import (C_ACC, C_BAD, C_BG, C_CARD, C_DIM, C_FLOOR, C_GOOD, C_LINE, C_SEL, C_TEXT, C_WALL, C_WARN,
                      CHASE, IDLE, MAP_AREA, PW, PX, RUN_COUNT, SPEEDS, WIN_H, WIN_W)

ROW_TOP, ROW_H = 120, 30


class Button:
    """A button that can also show when it's selected."""

    def __init__(self, rect, label, action, selected=None):
        self.rect, self.label, self.action, self.selected = pygame.Rect(rect), label, action, selected


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("ESCAPE - shortest path vs safest path")
        self.screen = pygame.display.set_mode((WIN_W, WIN_H))
        self.clock = pygame.time.Clock()

        font = lambda size, bold=False: pygame.font.SysFont("consolas,menlo,couriernew,dejavusansmono", size, bold=bold)
        self.f_title, self.f_big, self.f, self.f_b, self.f_s = font(24, True), font(30, True), font(15), font(15, True), font(13)

        self.map_idx, self.alg_idx, self.speed_idx = 0, 1, 2

        # each new game gives the guards random starting points in their routes
        # press L to lock the timing so algorithms can be tested under the same conditions
        self.lock_timing = False
        self.batch = None
        self.rows, self.show_results, self.saved, self.skipped = [], False, "", []
        self.problem = None
        self.floor_cache = {}

        # map buttons, game controls, and the Run all button
        w = (PW - 16) // 3
        self.buttons = [Button((PX + i * (w + 8), 56, w, 30), gm.name.title(), lambda i=i: self.pick_map(i),
                               lambda i=i: self.map_idx == i) for i, gm in enumerate(MAPS)]
        y = ROW_TOP + ROW_H * len(ALGORITHMS) + 12
        self.buttons += [Button((PX, y, 120, 36), lambda: "Pause" if self.running else "Start", self.toggle_run),
                         Button((PX + 128, y, 76, 36), "Step", self.step),
                         Button((PX + 212, y, PW - 212, 36), "Reset", self.reset),
                         Button((PX, y + 44, PW, 34), lambda: "Cancel" if self.batch else f"Run all ({RUN_COUNT} runs each)",
                                self.toggle_batch)]
        self.card_y = y + 94
        self.reset()

    @property
    def gm(self):
        return MAPS[self.map_idx]

    # game controls
    def reset(self, new_timing=True):
        """Starts a new game, optionally picking new random guard timing."""

        if new_timing:
            self.seed = random.randrange(10 ** 6)
        self.world = World(self.gm, offsets_for(self.gm, self.seed))
        self.sim = Sim(self.world)
        alg = ALGORITHMS[self.alg_idx]
        self.problem = alg.problem()
        self.ctl = NoController() if self.problem else alg.make(self.world)
        self.running, self.acc, self.frac = False, 0.0, 1.0
        self.prev = self.snapshot()
        self.show_results = False

    def snapshot(self):
        """Saves the current player and guard positions for smooth movement."""

        return self.sim.pos, [g.pos for g in self.sim.gs]

    def pick_map(self, i):
        keep = self.show_results
        self.map_idx = i
        self.reset()
        self.show_results = keep

    def pick_alg(self, i):
        self.alg_idx = i % len(ALGORITHMS)
        self.reset(new_timing=not self.lock_timing)

    def advance(self):
        """Moves everything forward one tick and catches errors from the algorithm."""

        self.prev = self.snapshot()
        try:
            self.sim.tick(self.ctl.act(self.sim))
        except Exception as e:
            traceback.print_exc()
            self.problem = f"crashed in pathfinding.py: {type(e).__name__}: {e}"
            self.running = False

    def toggle_run(self):
        if self.problem:
            return
        if self.sim.status != "running":  # start a fresh game if the last one already ended
            self.reset(new_timing=not self.lock_timing)
        self.show_results = False
        self.running = not self.running

    def step(self):
        if self.problem:
            return
        if self.sim.status != "running":
            self.reset(new_timing=not self.lock_timing)
        self.show_results = False
        self.running = False
        self.advance()
        self.frac = 0.0

    def toggle_batch(self):
        if self.batch:
            self.batch = None
            return
        self.running, self.show_results = False, False
        self.batch = Batch()

    # main game loop
    def run(self):
        while True:
            dt = self.clock.tick(60) / 1000.0
            for e in pygame.event.get():
                if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                    return
                if e.type == pygame.KEYDOWN and not self.batch:
                    self.on_key(e.key)
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    self.on_click(e.pos)
            self.update(dt)
            self.draw()
            pygame.display.flip()

    def update(self, dt):
        if self.batch:
            # run the benchmarks in small chunks so the window doesn't freeze
            start = time.perf_counter()
            while not self.batch.finished and time.perf_counter() - start < 0.025:
                self.batch.step()
            if self.batch.finished:
                self.rows = self.batch.rows()
                self.skipped = self.batch.skipped()
                self.saved = save_csv(self.rows) if self.rows else ""
                self.batch, self.show_results = None, True
            return

        interval = 1.0 / SPEEDS[self.speed_idx]
        if self.running and self.sim.status == "running":
            self.acc += dt
            while self.acc >= interval and self.sim.status == "running":
                self.acc -= interval
                self.advance()
            self.frac = min(1.0, self.acc / interval)
        else:
            self.acc = 0.0
            self.frac = min(1.0, self.frac + dt * 8)
            if self.sim.status != "running":
                self.running = False

    def on_key(self, k):
        if k == pygame.K_SPACE:
            self.toggle_run()
        elif k == pygame.K_l:
            self.lock_timing = not self.lock_timing
        elif k == pygame.K_n:
            self.step()
        elif k == pygame.K_r:
            self.reset()
        elif k == pygame.K_UP:
            self.pick_alg(self.alg_idx - 1)
        elif k == pygame.K_DOWN:
            self.pick_alg(self.alg_idx + 1)
        elif k in (pygame.K_1, pygame.K_2, pygame.K_3):
            self.pick_map(k - pygame.K_1)
        elif k in (pygame.K_EQUALS, pygame.K_PLUS):
            self.speed_idx = min(len(SPEEDS) - 1, self.speed_idx + 1)
        elif k == pygame.K_MINUS:
            self.speed_idx = max(0, self.speed_idx - 1)

    def on_click(self, pos):
        for b in self.buttons:
            if b.rect.collidepoint(pos):
                if not self.batch or b is self.buttons[-1]:
                    b.action()
                return

        i = (pos[1] - ROW_TOP) // ROW_H
        if not self.batch and PX <= pos[0] <= PX + PW and 0 <= i < len(ALGORITHMS) and i != self.alg_idx:
            self.pick_alg(i)

    # drawing the game
    def text(self, s, font, color, pos, anchor="topleft"):
        img = font.render(str(s), True, color)
        self.screen.blit(img, img.get_rect(**{anchor: pos}))

    def draw(self):
        self.screen.fill(C_BG)
        if self.batch:
            self.draw_progress()
        elif self.show_results:
            self.draw_results()
        else:
            self.draw_board()
            if self.problem:
                self.draw_problem()
        self.draw_panel()

    def floor(self, ts):
        """Draws the floor and walls once, then reuses them to save time."""

        key = (self.map_idx, ts)
        if key not in self.floor_cache:
            surf = pygame.Surface((self.gm.w * ts, self.gm.h * ts))
            for y in range(self.gm.h):
                for x in range(self.gm.w):
                    colour = C_WALL if (x, y) in self.gm.walls else C_FLOOR
                    pygame.draw.rect(surf, colour, (x * ts, y * ts, ts, ts))
            self.floor_cache[key] = surf
        return self.floor_cache[key]

    def draw_board(self):
        s, gm, sim = self.screen, self.gm, self.sim
        ax, ay, aw, ah = MAP_AREA
        ts = min(aw // gm.w, ah // gm.h)
        ox, oy = ax + (aw - gm.w * ts) // 2, ay + (ah - gm.h * ts) // 2
        tile = lambda p: pygame.Rect(ox + p[0] * ts, oy + p[1] * ts, ts, ts)
        ctr = lambda p: tile(p).center

        # interpolate between the last and current positions for smoother movement
        slide = lambda a, b: ((a[0] + (b[0] - a[0]) * self.frac + 0.5) * ts + ox,
                              (a[1] + (b[1] - a[1]) * self.frac + 0.5) * ts + oy)

        self.text(f"{gm.name.upper()}   {gm.guard_summary()}   |   shortest route {gm.shortest}   |   tick {sim.t}",
                  self.f, C_DIM, (ax, 20))
        s.blit(self.floor(ts), (ox, oy))

        # shade the tiles that guards can currently see
        small = pygame.Surface((gm.w, gm.h), pygame.SRCALPHA)
        for gi, g in enumerate(sim.gs):
            gd = gm.guards[gi]
            risk = gd.risk[g.idx] if g.mode == IDLE else gm.cone(g.pos, g.facing, gd.rng)[1]
            colour = (255, 170, 40) if g.mode == CHASE else (255, 60, 70)
            for c, r in risk.items():
                if small.get_at(c)[3] < 40 + 100 * r:
                    small.set_at(c, (*colour, int(40 + 100 * r)))
        s.blit(pygame.transform.smoothscale(small, (gm.w * ts, gm.h * ts)), (ox, oy))

        # mark the start, objective, and exit
        pygame.draw.circle(s, C_ACC, ctr(gm.start), ts // 3, 2)
        pygame.draw.rect(s, C_GOOD if sim.has_obj else C_DIM, tile(gm.exit).inflate(-ts // 3, -ts // 3), 0 if sim.has_obj else 2)
        if not sim.has_obj:
            cx, cy = ctr(gm.obj)
            pygame.draw.polygon(s, C_WARN, [(cx, cy - ts // 3), (cx + ts // 3, cy), (cx, cy + ts // 3), (cx - ts // 3, cy)])

        # show the path the agent has taken and its planned route
        if len(sim.trail) > 1:
            pygame.draw.lines(s, (0, 150, 75), False, [ctr(p) for p in sim.trail], 2)
        if sim.status == "running":
            for p in self.ctl.preview(sim)[1:]:
                pygame.draw.circle(s, C_ACC, ctr(p), 2)

        # draw each guard and the direction it's facing
        for gi, g in enumerate(sim.gs):
            col = {IDLE: (190, 50, 62), CHASE: (255, 50, 60)}.get(g.mode, (255, 160, 40))
            cx, cy = slide(self.prev[1][gi], g.pos)
            pygame.draw.circle(s, col, (cx, cy), ts * 0.36)
            fx, fy = g.facing
            pygame.draw.polygon(s, C_TEXT, [(cx + fx * ts * 0.45, cy + fy * ts * 0.45),
                                            (cx - fy * ts * 0.2, cy + fx * ts * 0.2), (cx + fy * ts * 0.2, cy - fx * ts * 0.2)])

        # draw the player and highlight them if a guard can see them
        ax_, ay_ = slide(self.prev[0], sim.pos)
        agent = {"caught": C_BAD, "escaped": C_GOOD}.get(sim.status, C_ACC)
        if sim.seen_now and sim.status == "running":
            pygame.draw.circle(s, C_BAD, (ax_, ay_), ts * 0.42, 2)
        pygame.draw.circle(s, agent, (ax_, ay_), ts * 0.3)
        if sim.has_obj:
            pygame.draw.circle(s, C_WARN, (ax_, ay_), max(2, ts // 8))

        self.text("SPACE start/pause   N step   R reset   Up/Down algorithm   1-3 map   +/- speed   L lock timing", self.f_s, C_DIM, (ax, 676))

    def draw_problem(self):
        """Shows a message if the selected algorithm isn't ready to run."""

        s = self.screen
        ax, ay, aw, ah = MAP_AREA
        card = pygame.Rect(ax + 90, ay + 180, aw - 180, 150)
        pygame.draw.rect(s, C_CARD, card, border_radius=10)
        pygame.draw.rect(s, C_WARN, card, 1, border_radius=10)
        self.text("This algorithm can't run yet", self.f_title, C_WARN, (card.x + 24, card.y + 18))

        words, lines, line = self.problem.split(), [], ""
        for word in words:
            if len(line) + len(word) > 62:
                lines.append(line)
                line = ""
            line += word + " "
        lines.append(line)

        for i, text in enumerate(lines[:3]):
            self.text(text, self.f, C_TEXT, (card.x + 24, card.y + 62 + i * 22))
        self.text("Finish it in pathfinding.py, then restart the game.", self.f_s, C_DIM,
                  (card.x + 24, card.bottom - 28))

    def draw_progress(self):
        """Shows how far along the benchmark runs are."""

        s, b = self.screen, self.batch
        ax, ay, aw, ah = MAP_AREA
        card = pygame.Rect(ax + 120, ay + 200, aw - 240, 150)
        pygame.draw.rect(s, C_CARD, card, border_radius=10)
        pygame.draw.rect(s, C_LINE, card, 1, border_radius=10)
        self.text("Running every algorithm on every map...", self.f_b, C_TEXT, (card.x + 24, card.y + 20))
        name, label = b.current
        self.text(f"{name} map  -  {label}", self.f, C_DIM, (card.x + 24, card.y + 50))
        bar = pygame.Rect(card.x + 24, card.y + 88, card.w - 48, 14)
        pygame.draw.rect(s, C_SEL, bar, border_radius=7)
        pygame.draw.rect(s, C_ACC, (bar.x, bar.y, max(8, bar.w * b.i // b.total), bar.h), border_radius=7)
        self.text(f"{b.i} / {b.total} games     (press Cancel on the right to stop)", self.f_s, C_DIM, (card.x + 24, card.y + 114))

    def draw_results(self):
        """Shows the benchmark results for the currently selected map."""

        s = self.screen
        ax, ay, aw, ah = MAP_AREA
        rows = [r for r in self.rows if r["map"] == self.gm.name]
        if not rows:
            self.text("Nothing to show: no algorithm is finished yet.", self.f_b, C_WARN, (ax, ay + 20))
            return

        card = pygame.Rect(ax, ay, aw, 130 + 34 * len(rows))
        pygame.draw.rect(s, C_CARD, card, border_radius=10)
        pygame.draw.rect(s, C_LINE, card, 1, border_radius=10)
        self.text(f"RESULTS - {self.gm.name.upper()} MAP", self.f_title, C_TEXT, (card.x + 20, card.y + 16))
        self.text(f"{rows[0]['runs']} games per algorithm, every algorithm gets the same guard timings", self.f_s, C_DIM,
                  (card.x + 20, card.y + 50))

        cols = [("Escaped", 340, "escaped_pct", "{:.0f}%"), ("Caught", 420, "caught_pct", "{:.0f}%"),
                ("Time", 490, "avg_time_escaped", "{:.1f}"), ("Alerts", 565, "avg_alerts", "{:.2f}"),
                ("Risk", 635, "avg_risk", "{:.1f}"), ("Nodes", 715, "avg_nodes", "{:.0f}"), ("ms", 765, "avg_ms", "{:.1f}")]
        y = card.y + 82
        self.text("Algorithm", self.f_b, C_DIM, (card.x + 20, y))
        for title, x, _, _ in cols:
            self.text(title, self.f_b, C_DIM, (card.x + x, y), "topright")

        best = max(r["escaped_pct"] for r in rows)
        for i, r in enumerate(rows):
            y += 34
            colour = C_WARN if r["escaped_pct"] == best else (120, 200, 140)
            self.text(r["algorithm"], self.f, colour, (card.x + 20, y))
            for _, x, key, fmt in cols:
                self.text("-" if r[key] is None else fmt.format(r[key]), self.f, colour, (card.x + x, y), "topright")

        self.text(f"Saved to {self.saved}.  Time = average ticks of the games that escaped.", self.f_s, C_DIM, (ax, card.bottom + 14))
        self.text("Pick another map to see its table. Start / Step / Reset goes back to the game.", self.f_s, C_DIM, (ax, card.bottom + 34))

        if self.skipped:
            names = ", ".join(label for label, _ in self.skipped)
            self.text(f"Skipped (not finished): {names}"[:105], self.f_s, C_WARN, (ax, card.bottom + 60))

    def draw_panel(self):
        s = self.screen
        pygame.draw.rect(s, C_CARD, (PX - 14, 8, PW + 28, WIN_H - 16), border_radius=10)
        pygame.draw.rect(s, C_LINE, (PX - 14, 8, PW + 28, WIN_H - 16), 1, border_radius=10)
        self.text("ESCAPE", self.f_title, C_TEXT, (PX, 14))
        self.text("ALGORITHM", self.f_s, C_DIM, (PX, 100))

        for i, alg in enumerate(ALGORITHMS):
            r = pygame.Rect(PX, ROW_TOP + i * ROW_H, PW, ROW_H - 4)
            if i == self.alg_idx:
                pygame.draw.rect(s, C_SEL, r, border_radius=6)
                pygame.draw.rect(s, C_ACC, r, 1, border_radius=6)

            todo = alg.problem() is not None
            self.text(alg.label, self.f_b if i == self.alg_idx else self.f, C_DIM if todo else C_TEXT, (r.x + 10, r.centery), "midleft")
            if todo:
                self.text("todo", self.f_s, C_WARN, (r.right - 10, r.centery), "midright")

        for b in self.buttons:
            on = b.selected() if b.selected else False
            pygame.draw.rect(s, C_SEL if on else C_CARD, b.rect, border_radius=6)
            pygame.draw.rect(s, C_ACC if on else C_LINE, b.rect, 1, border_radius=6)
            self.text(b.label() if callable(b.label) else b.label, self.f_b, C_ACC if on else C_TEXT, b.rect.center, "center")

        # show the current game stats
        sim, y = self.sim, self.card_y
        colour, label = {"running": (C_ACC, "Running"), "escaped": (C_GOOD, "Escaped"),
                         "caught": (C_BAD, "Caught"), "timeout": (C_WARN, "Timed out")}[sim.status]
        if self.problem:
            colour, label = C_WARN, "Not ready"

        self.text(label, self.f_big, colour, (PX, y))
        self.text("timing: " + ("locked" if self.lock_timing else "random"), self.f_s, C_DIM, (PX + PW, y + 14), "topright")
        rows = [("Tick", sim.t), ("Alerts", sim.alerts), ("Guards chasing", sim.alert), ("Risk taken", f"{sim.risk_taken:.1f}"),
                ("Steps / waits", f"{sim.steps} / {sim.waits}"), ("Nodes explored", self.ctl.nodes),
                ("Speed", f"{SPEEDS[self.speed_idx]} ticks/s")]

        for i, (k, v) in enumerate(rows):
            self.text(k, self.f, C_DIM, (PX, y + 40 + i * 20))
            self.text(v, self.f_b, C_TEXT, (PX + PW, y + 40 + i * 20), "topright")