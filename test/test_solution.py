from typing import cast

from base.cell import Cell
from pathfinders.solution import store_solution

from test.quake_grids import build_spiral_grid, SPIRAL_EXIT, SPIRAL_START


def test_store_solution_keeps_the_longest_path_distances_in_the_grid() -> None:
    grid = build_spiral_grid()

    solved_grid = store_solution(grid)

    assert solved_grid is grid
    assert grid.distances is not None
    assert grid.distances[cast(Cell, grid[SPIRAL_START])] == 0
    assert grid.distances[cast(Cell, grid[SPIRAL_EXIT])] == 8
    assert grid.maximum == 8
    assert len(grid.distances.cells) == 9
