## Disclaimer on Prior Work (Dan Tran)

Some parts of this project were adapted from code I had written or worked on previously, including work from my internship, previous UMN classes, and personal projects.

- **Internship work (co-developed):** `benchmark.py`, `make_figures.py`, and some general code in `agents.py`, including `run_episode()` and the statistics collection, were from my internship.
- **Personal projects and previous UMN classes:** The general game logic and environment were adapted from code I had worked on in earlier projects and coursework. The original version was a maze game that followed similar logic, with the map treated as a graph.

For most of this, I reused and adapted the code to fit this project. I also left comments at the top of each file where the code wasn't 100% mine.

## Setup
Algorithms used: A*, risk-aware A* (weights 5 to 100), space-time A*, D* Lite, and repeated A*.

You need Python 3 and all the .py files in one folder

Windows:
    py -m pip install pygame matplotlib numpy

Mac or Linux:
    python3 -m venv venv
    source venv/bin/activate
    python -m pip install pygame matplotlib numpy

## Run

To start the game, run:

    python main.py

This will bring up the game menu. From there, you can run each algorithm and see how it handles the escape game.

To get statistics from the algorithms, run:

    python main.py --bench

This runs all the benchmark games and saves the results to `results.csv` (50 runs per algorithm per map).

Once that finishes, run:

    python make_figures.py

This uses `results.csv` to generate the figures in the `figures/` folder.

## Files

Here is a general breakdown of what each file does:

- `main.py`: Starts the game and brings up the game menu. Also handles running the benchmarks.
- `environment.py`: Contains the game rules and guard behavior.
- `maps.py`: Contains the maps, guard patrols, and guard vision.
- `pathfinding.py`: Contains the different pathfinding algorithms.
- `agents.py`: Controls how each agent picks its moves and plays the game.
- `benchmark.py`: Runs every algorithm on every map and collects statistics.
- `make_figures.py`: Uses the benchmark results to create figures.
- `gui.py`: Handles the game window and menu.
- `settings.py`: Contains shared settings and constants used throughout the project.