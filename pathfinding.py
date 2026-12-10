import heapq
import itertools

# GOOD LUCK EDDIE SPAHGETTI
#you can delete all the comments after done just describing what variables are

#you might need this for spacetime search? idk
from settings import DIRS4, INF, PLAN_SEEN_BASE, PLAN_SEEN_COST, WAIT  
#DIRS4 = the 4 directions the agent can move (up, down, left, right)
#INF = a really big number used to represent infinity or an unreachable path
#PLAN_SEEN_BASE = extra cost for stepping onto a tile that a guard is watching
#PLAN_SEEN_COST = extra cost added based on how much the tile is being watched
#WAIT = the move that lets the agent stay in the same spot for one tick


def h_manhattan(a, b):
    #distance from a to b, never overestimates on this grid
    #took this from prboelm sets, not sure if we actually need this but keeping it here
    return abs(a[0] - b[0]) + abs(a[1] - b[1])

#gm = gamemap, 
def A_star_search(gm, start, goal, step_cost):

    # try to return a (path nodes)
    #where path is a list of tiles from start to goal, and nodes is how many tiles were checked

    #you can delete all the raise NotImplemntedError when done, just here so you can run main.py
    raise NotImplementedError("A_star_search in pathfinding.py is not finished yet")


#weights = w, exposure = how much each tile is watched by guards on average
def risk_aware_A_star_search(gm, start, goal, exposure, w):


    raise NotImplementedError("risk_aware_A_star_search in pathfinding.py is not finished yet")

#t0 = starting tick
def spacetime_search(world, start, goal, t0=0):
    #searches using both position and time, so the agent can wait for guards to look away


    raise NotImplementedError("spacetime_search in pathfinding.py is not finished yet")


class DStarLite:


    def __init__(self, gm, goal, start, cost):
        raise NotImplementedError("DStarLite in pathfinding.py is not finished yet")