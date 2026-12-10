# NOTE: This project is based in part on work from a previous internship.
# Some code and ideas were adapted and rewritten for this project.
#
# stores the shared settings and constants used throughout the game.

WAIT = (0, 0)  # (dx, dy) for movement. 0, 0 means stay in place.

# y increases downward on the screen, so up is -1
UP, DOWN, LEFT, RIGHT = (0, -1), (0, 1), (-1, 0), (1, 0)
DIRS4 = [RIGHT, DOWN, LEFT, UP]  # the four directions the search algorithms can move

MAX_TICKS = 600  # keeps the agent from running forever

# guards see in a 120-degree cone, with 60 degrees on each side
# squared cosine lets cone_vision() check the angle without calculating a square root
VISION_COS2 = 0.25  # cos(60) = 0.5, and 0.5 * 0.5 = 0.25

# --- guard behavior ---
IDLE, CHASE, RETURN = "idle", "chase", "return"
CATCH_DIST = 1  # how close a chasing guard needs to be to catch the agent
CHASE_MEMORY = 5  # how many ticks a guard keeps chasing after losing sight of the agent

# --- agent planning ---
RISK_WEIGHTS = (5, 10, 25, 50, 100)  # higher values make the agent more willing to take a longer, safer route
PLAN_SEEN_BASE = 100  # space-time A*: extra cost for each tick spent on a watched tile
PLAN_SEEN_COST = 100  # space-time A*: additional cost based on how risky the tile is
REACT_RISK = 40  # how strongly reactive agents avoid risky tiles
REACT_WINDOW = 10  # how many future ticks reactive agents look at when checking risk

RUN_COUNT = 50  # number of games each algorithm runs on each map during "Run all"

INF = float("inf")  # used when a search can't reach a tile


def sign(v):
    return (v > 0) - (v < 0)


# --- GUI colors and layout ---

# colors are RGB values, with a dark background and green text
# red and amber are used to show danger and warnings
C_BG, C_CARD, C_LINE = (0, 4, 1), (3, 12, 6), (14, 80, 40)
C_TEXT, C_DIM = (150, 255, 175), (60, 175, 100)
C_ACC, C_GOOD, C_BAD, C_WARN = (0, 230, 100), (90, 255, 150), (255, 64, 80), (255, 196, 50)
C_FLOOR, C_WALL, C_SEL = (2, 9, 4), (10, 52, 28), (8, 40, 20)

WIN_W, WIN_H = 1120, 700  # window size
PX, PW = 812, 292  # x position and width of the panel on the right
MAP_AREA = (16, 56, 780, 600)  # map area: x, y, width, height
SPEEDS = [2, 4, 8, 16, 32]  # playback speed in ticks per second