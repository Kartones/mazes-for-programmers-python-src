import argparse
import random
from collections.abc import Sequence
from time import gmtime, strftime
from typing import cast

from base.colored_grid import ColoredGrid
from exporters.png_exporter import PNGExporter
from exporters.quake.themes import THEMES
from exporters.quake_exporter import QuakeExporter
from pathfinders.solution import store_solution

from demos.demo_utils import ALGORITHM_NAMES, get_algorithm, get_exporter


DEFAULT_EXPORTER = "QuakeExporter"
AVAILABLE_EXPORTERS = ["QuakeExporter"]
AVAILABLE_ALGORITHMS = ALGORITHM_NAMES
AVAILABLE_THEMES = list(THEMES)


def parse_arguments(arguments: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render a maze as a Quake map")
    parser.add_argument("rows", type=int, help="number of rows")
    parser.add_argument("columns", type=int, help="number of columns")
    parser.add_argument("algorithm", type=str, help="algorithm to use")
    parser.add_argument("-t", "--theme", type=str, default=None, choices=AVAILABLE_THEMES,
                        help="textures theme to use (default: a random one)")
    parser.add_argument("-f", "--filename", type=str, default=None, help="file name to use, without extension")
    parser.add_argument("--seed", type=int, default=None,
                        help="seed to get the same maze and the same map contents again")

    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    args = parse_arguments(arguments)
    algorithm = get_algorithm(args.algorithm, AVAILABLE_ALGORITHMS)
    exporter = cast(QuakeExporter, get_exporter(DEFAULT_EXPORTER, AVAILABLE_EXPORTERS))
    filename = args.filename or strftime("%d%H%M%S", gmtime())

    print("Algorithm: {}\nRows: {}\ncolumns: {}\nExporter: {}".format(
        args.algorithm, args.rows, args.columns, DEFAULT_EXPORTER))

    if args.seed is not None:
        random.seed(args.seed)

    grid = ColoredGrid(args.rows, args.columns)
    algorithm.on(grid)

    exporter.render(grid, filename=filename, theme=args.theme, seed=args.seed)

    print("Theme: {}".format(exporter.theme_name))
    print("Monsters per skill: easy {}, normal {}, hard/nightmare {}".format(*exporter.monsters_per_skill))
    print("Generated maze map has {} doors, {} weapons, {} health packs and {} arrows".format(
        exporter.doors_count, exporter.weapons_count, exporter.health_count, exporter.arrows_count))

    grid = store_solution(grid)
    PNGExporter().render(grid, coloring=True, filename=filename)


if __name__ == "__main__":
    main()
