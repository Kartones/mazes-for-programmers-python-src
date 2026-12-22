# Mazes For Programmers Python Sources

[![CircleCI](https://circleci.com/gh/Kartones/mazes-for-programmers-python-src/tree/master.svg?style=svg)](https://circleci.com/gh/Kartones/mazes-for-programmers-python-src/tree/master)

## Introduction

I'm reading the [Mazes for Programmers](http://www.mazesforprogrammers.com) book, but source code comes in Ruby and I like Python, so I decided to rewrite them as I read. And along the way add tests, both to make sure the conversion is ok and to see a more continuous way than having to write all basic stuff and an "ASCII renderer" before being able to see anything.

A small remark: Code is not a 1:1 copy of the book's. For example I built exporters instead of adding `to_s` and `to_png` methods, pathfinding is also a module that works over traversable grids (those with distances calculated), and a few other changes and extras.

## Implemented algorithms

- `AldousBroder`
- `BinaryTree`
- `HuntAndKill`
- `RecursiveBacktracker`
- `Sidewinder`
- `Wilson`

Note: This list will grow as I progress with the book.

## Implemented exporters

- `ASCIIExporter`: outputs to console
```
+---+---+---+---+---+---+
|                       |
+   +   +   +---+---+   +
|   |   |   |           |
+---+   +---+---+   +   +
|       |           |   |
+---+---+---+---+   +   +
|                   |   |
+   +---+   +   +---+   +
|   |       |   |       |
+   +   +   +   +---+   +
|   |   |   |   |       |
+---+---+---+---+---+---+
```

- `PNGExporter`: outputs to a PNG file on the project root folder (filename will be current datetime)

![](doc/sample_binary_tree.png)

Depending on the pathfinding and coloring flags combination can draw the colored solution path or a "distance-colored map" from the center.

![](doc/sample_colored_pathfinding.png)

![](doc/sample_colored_maze.png)


- `UnicodeExporter`: outputs to console (prettier than raw ASCII)
```
┏━━━━━━━━━━━━━━━━━━━━━━━┓
┃                       ┃
┃           ┏━━━━━━━    ┃
┃   ┃   ┃   ┃           ┃
┣━━━┛   ┣━━━┻━━━        ┃
┃       ┃           ┃   ┃
┣━━━━━━━┻━━━━━━━    ┃   ┃
┃                   ┃   ┃
┃   ┏━━━        ┏━━━┛   ┃
┃   ┃       ┃   ┃       ┃
┃   ┃       ┃   ┣━━━    ┃
┃   ┃   ┃   ┃   ┃       ┃
┗━━━┻━━━┻━━━┻━━━┻━━━━━━━┛
```

#### Wolfenstein 3D Exporter

Special section for my small hack that I'm fond of, a "different" exporter:

- `Wolf3DExporter`: outputs to a LEV file, to be used from [NMAP](http://toastytech.com/files/nmap.html) tool to import as a [Wolfenstein 3D](https://en.wikipedia.org/wiki/Wolfenstein_3D) map. Level exit is at the pathfinding end (most distant cell from starting position), and on each dead-end there is an enemy soldier (when you attack one all will start to move around the map). Also outputs a PNG file with the maze solution. **To be used with** `game_map_demo.py` **demo runner**.


![](doc/nmap_sample_map.png)
![](doc/nmap_sample_helper_map.png)

Sample small map playthrough (start at blue, end at red, enemy on deadend at white zone):

![hint map](doc/wolf3d_sample_hintmap.png)
![Wolfenstein3D playthrough](doc/wolf3d_sample.gif)


#### Quake Exporter

- `QuakeExporter`: outputs to a MAP file, the text map format of the first [Quake](https://en.wikipedia.org/wiki/Quake_(video_game)). A compile step converts the MAP file into a BSP file, which is the format that the game loads. The player starts in front of a closed door, at one end of the longest path of the maze. A slipgate at the other end of the path ends the level. Random monsters stand along the maze, and one map serves all the skill levels of the game: a higher skill adds more monsters, and more dangerous ones. Some passages have a door that opens when the player comes near. The maze also contains weapons, each one with a box of its ammo, and health packs. Torches or wall lamps light the maze. Arrow signs on some walls point along the way to the exit, and the exit room has EXIT signs. Also outputs a PNG file with the maze solution. **To be used with** `quake_map_demo.py` **demo runner**.

The demo runner has two optional parameters:

- `--theme`: `medieval`, `metal` or `base`. If you do not give a theme, the exporter picks one of the three at random for the map. The theme sets the textures of the walls, the floors, the ceiling and the doors, and the type of the lights. The walls and the floors use a random mix of some textures of the theme.
- `--seed`: a number. The same seed with the same size, algorithm and theme gives the same MAP file again. Without a seed, each run gives a different maze. With `make`, pass it as `seed=--seed=42`.

The maximum maze size is 50 rows and 50 columns, because of the coordinate limits of the game. A bigger maze also has more monsters, doors, weapons and health packs.

You must own the original Quake to build a playable map. The repository contains no game data and no compile tools. The Quake textures, the MAP files and the BSP files stay in `/tmp/mazes-for-programmers-quake`, outside of the repository. To use a different folder, set the `QUAKE_WORK_DIR` environment variable. The compile tools are [ericw-tools](https://github.com/ericwa/ericw-tools). They live in a separate Docker image, and `make` builds that image only when you run a Quake command.

1. Extract the textures from your copy of the game. Give the path to the Quake folder (the folder that contains `id1`), not the path to `id1`. You do this step one time only, unless the system deletes the `/tmp` folder.
```bash
make quake-textures quake_path=<path to Quake>
```
2. Generate the MAP file. The `name` parameter is the file name without the extension, and its default value is `maze`.
```bash
make demo-quake-map rows=10 cols=10 algorithm=RecursiveBacktracker name=maze

# example with the optional param
make demo-quake-map rows=20 cols=20 algorithm=Wilson name=maze theme=--theme=metal
```
3. Compile the MAP file into a BSP file.
```bash
make quake-compile name=maze
```
4. Copy the BSP file into the `id1/maps` folder of the game. If the `maps` folder does not exist, create it.
```bash
mkdir -p <path to Quake>/id1/maps
cp /tmp/mazes-for-programmers-quake/maze.bsp <path to Quake>/id1/maps/
```
5. Start the game, open the console and type `map maze`. As an alternative, start the game with the parameters `+map maze`. To change the skill level, type `skill 0` (easy), `skill 1` (normal), `skill 2` (hard) or `skill 3` (nightmare) in the console before `map maze`. Hard and nightmare have the same monsters.


## Implemented pathfinding algorithms

- `Dijkstra`: Uses cell distances to calculate maze solution. The actual "core" logic lives at `Distances` base class.
- `LongestPath`: Calculates "a longest path" of the maze. There can be many as it selects a cell as starting point and could be other longer ones.

## Setup

You just need to have installed `make`, `docker` and `docker-compose`. Dependencies are managed with [uv](https://docs.astral.sh/uv/) inside the containers (`pyproject.toml` and `uv.lock`). Run `make outdated-deps` to list the dependencies that have a newer version.

## Execute

Easiest way is to run the corresponding `demo-xxxx` make command, e.g.:
```bash
make demo-terminal rows=<value> cols=<value> algorithm=<value>

# example
make demo-terminal rows=10 cols=10 algorithm=AldousBroder

# examples of how to send optional params through make
make demo-terminal rows=15 cols=15 algorithm=AldousBroder pathfinding=-p=true
make demo-image rows=25 cols=25 algorithm=AldousBroder pathfinding=-p=true coloring=-c=true
```
Run without arguments to see all available options

Available make commands that run algorithms:
- `demo-terminal`
- `demo-image`
- `demo-game-map`
- `demo-quake-map`
- `run-stats`


An alternative is to open a shell into the container and then run from the inside any demo:

```bash
# start and enter into container
make shell

# then run desired demo
python3 demos/<filename>
```

Available demo runners:
- `terminal_demo.py`
- `game_map_demo.py`
- `quake_map_demo.py`
- `image_demo.py`
- `stats_demo.py`

And read the instructions of required and optional parameters (run without arguments and it will explain usage).

Usually you have to choose a desired grid size (in number of rows and columns) and the algorithm to use. Optionally you can select a few other parameters.

Stats demo runs all available algorithms a certain number of times and gathers statistics and metrics, careful with launching it with big mazes as might take a while.
Sample output:
```
PYTHONPATH=. python3 demos/stats_demo.py 25 25 --pathfinding
Rows: 25
columns: 25
Total cells: 625
Runs per algorithm: 100
Pathfinding: True
> running AldousBroder
> running BinaryTree
> running HuntAndKill
> running RecursiveBacktracker
> running Sidewinder
> running Wilson

Average dead-ends (deadends/total-cells, sorted by % desc):
           AldousBroder: 182/625 (29.12%)
                 Wilson: 181/625 (28.93%)
             Sidewinder: 171/625 (27.29%)
             BinaryTree: 156/625 (24.97%)
   RecursiveBacktracker: 065/625 (10.47%)
            HuntAndKill: 061/625 (9.73%)

Generation speed benchmark (seconds, sorted by average desc):
                 Wilson: avg: 0.641611 min: 0.235594 max: 2.173624
            HuntAndKill: avg: 0.078919 min: 0.059095 max: 0.101278
           AldousBroder: avg: 0.038898 min: 0.015946 max: 0.180922
   RecursiveBacktracker: avg: 0.005492 min: 0.005383 max: 0.006105
             BinaryTree: avg: 0.002130 min: 0.002074 max: 0.002359
             Sidewinder: avg: 0.002105 min: 0.002039 max: 0.002320

Pathfinding speed benchmark (seconds, sorted by average desc):
           AldousBroder: avg: 0.014295 min: 0.011494 max: 0.035487
   RecursiveBacktracker: avg: 0.012775 min: 0.012238 max: 0.014378
            HuntAndKill: avg: 0.012100 min: 0.011589 max: 0.013740
                 Wilson: avg: 0.011712 min: 0.011262 max: 0.013362
             Sidewinder: avg: 0.011641 min: 0.011314 max: 0.013308
             BinaryTree: avg: 0.011561 min: 0.011267 max: 0.013016

```

## Testing

Note: Runs also linter tests, to conform with both `ty` and `ruff`.

```bash
make test
```

## Roadmap & TODOs

- Of course finish the book and implement all main code and algorithms
- Check to improve Wolf3DExporter drawing of tiles so I can have bigger maps (each cell now uses 2x2 map tiles)
- Implement more pathfinders? e.g. recursive backtracking as a maze solving algorithm

## Additional Resources

- [Visual A* Pathfinding and Maze Generation in Python](https://github.com/Dicklesworthstone/visual_astar_python): Great visualization system, advanced maze generation algorithms (15 different ones!), and great details and metrics in the A* implementation used for the path finding.