import random
from collections import deque
from collections.abc import Iterator
from random import Random
from typing import cast

import pytest

from algorithms.base_algorithm import Algorithm
from base.cell import Cell
from base.colored_grid import ColoredGrid
from base.grid import Grid
from demos.demo_utils import ALGORITHMS
from exporters.quake.arrows import ArrowSign, exit_directions, place_arrows
from exporters.quake.brushes import Box
from exporters.quake.directions import Direction, neighbour_at
from exporters.quake.fixtures import arrow_brushes
from exporters.quake.layout import MazeLayout
from exporters.quake.themes import get_theme
import pathfinders.longest_path as LongestPath

from test.quake_grids import build_grid, build_serpentine_grid, build_spiral_grid, SPIRAL_EXIT


Key = tuple[int, int]

MAZE_SEED = 4242
SEEDS = range(40)
NO_USED_WALLS: dict[Key, set[Direction]] = {}

# (0, 0) is the exit. (0, 1) is a junction with a free north wall
T_LINKS = (((0, 0), (0, 1)), ((0, 1), (0, 2)), ((0, 1), (1, 1)), ((1, 1), (2, 1)))
T_EXIT = (0, 0)

# One straight corridor along the middle row. (1, 0) is the exit
MIDDLE_ROW_LINKS = (((1, 0), (1, 1)), ((1, 1), (1, 2)))
MIDDLE_ROW_EXIT = (1, 0)


@pytest.fixture
def seeded_mazes() -> Iterator[None]:
    state = random.getstate()
    random.seed(MAZE_SEED)
    yield
    random.setstate(state)


def steps_to_exit(grid: Grid, end: Key) -> dict[Key, int]:
    steps = {end: 0}
    queue = deque([cast(Cell, grid[end])])

    while queue:
        cell = queue.popleft()
        for linked in cell.links:
            if (linked.row, linked.column) not in steps:
                steps[(linked.row, linked.column)] = steps[(cell.row, cell.column)] + 1
                queue.append(linked)

    return steps


def assert_sign_is_valid(grid: Grid, end: Key, sign: ArrowSign) -> None:
    steps = steps_to_exit(grid, end)
    cell = cast(Cell, grid[sign.row, sign.column])
    next_cell = neighbour_at(cell, sign.pointing)

    assert next_cell is not None and cell.linked_to(next_cell)
    assert steps[(next_cell.row, next_cell.column)] == steps[(sign.row, sign.column)] - 1
    assert sign.wall not in (sign.pointing, sign.pointing.opposite)
    assert not cell.linked_to(neighbour_at(cell, sign.wall))


def is_candidate(grid: Grid, end: Key, cell: Cell) -> bool:
    steps = steps_to_exit(grid, end)
    key = (cell.row, cell.column)
    if key == end or key not in steps:
        return False

    toward_exit = [
        direction for direction in Direction
        if cell.linked_to(neighbour_at(cell, direction))
        and steps[(cast(Cell, neighbour_at(cell, direction)).row, cast(Cell, neighbour_at(cell, direction)).column)]
        < steps[key]
    ]
    parallel_walls = [wall for wall in Direction if wall not in (toward_exit[0], toward_exit[0].opposite)]

    return any(not cell.linked_to(neighbour_at(cell, wall)) for wall in parallel_walls)


def test_every_reachable_cell_but_the_exit_has_the_direction_of_its_next_step_to_the_exit() -> None:
    assert exit_directions(build_spiral_grid(), SPIRAL_EXIT) == {
        (1, 1): Direction.WEST,
        (1, 0): Direction.SOUTH,
        (2, 0): Direction.EAST,
        (2, 1): Direction.EAST,
        (2, 2): Direction.NORTH,
        (1, 2): Direction.NORTH,
        (0, 2): Direction.WEST,
        (0, 1): Direction.WEST,
    }


def test_cells_that_cannot_reach_the_exit_have_no_direction() -> None:
    grid = build_grid(3, 3, MIDDLE_ROW_LINKS)

    assert exit_directions(grid, MIDDLE_ROW_EXIT) == {(1, 1): Direction.WEST, (1, 2): Direction.WEST}


@pytest.mark.parametrize("seed", SEEDS)
def test_small_map_gets_one_arrow_that_points_to_the_exit_from_a_wall_along_the_way(seed: int) -> None:
    grid = build_spiral_grid()

    signs = place_arrows(grid, SPIRAL_EXIT, NO_USED_WALLS, Random(seed))

    assert len(signs) == 1
    assert_sign_is_valid(grid, SPIRAL_EXIT, signs[0])


def test_arrow_wall_is_random_when_both_walls_along_the_way_are_free() -> None:
    grid = build_grid(3, 3, MIDDLE_ROW_LINKS)

    signs = {place_arrows(grid, MIDDLE_ROW_EXIT, NO_USED_WALLS, Random(seed))[0] for seed in SEEDS}

    assert signs == {
        ArrowSign(1, 1, Direction.NORTH, Direction.WEST),
        ArrowSign(1, 1, Direction.SOUTH, Direction.WEST),
        ArrowSign(1, 2, Direction.NORTH, Direction.WEST),
        ArrowSign(1, 2, Direction.SOUTH, Direction.WEST),
    }


@pytest.mark.parametrize("seed", SEEDS)
def test_junction_gets_the_arrow_before_the_other_cells(seed: int) -> None:
    signs = place_arrows(build_grid(3, 3, T_LINKS), T_EXIT, NO_USED_WALLS, Random(seed))

    assert signs == (ArrowSign(0, 1, Direction.NORTH, Direction.WEST),)


@pytest.mark.parametrize("seed", SEEDS)
def test_arrow_does_not_go_on_a_used_wall(seed: int) -> None:
    grid = build_grid(3, 3, MIDDLE_ROW_LINKS)
    used_walls = {(1, 1): {Direction.NORTH}, (1, 2): {Direction.NORTH, Direction.SOUTH}}

    signs = place_arrows(grid, MIDDLE_ROW_EXIT, used_walls, Random(seed))

    assert signs == (ArrowSign(1, 1, Direction.SOUTH, Direction.WEST),)


def test_cell_without_free_wall_along_the_way_gets_no_arrow() -> None:
    grid = build_grid(3, 3, T_LINKS)
    used_walls = {(0, 1): {Direction.NORTH}}

    cells = {
        (sign.row, sign.column) for seed in SEEDS for sign in place_arrows(grid, T_EXIT, used_walls, Random(seed))
    }

    assert cells == {(0, 2), (1, 1), (2, 1)}


def test_map_without_candidate_cells_gets_no_arrow() -> None:
    assert place_arrows(build_grid(3, 3, links=()), (0, 0), NO_USED_WALLS, Random(1)) == ()


@pytest.mark.parametrize("rows, columns, expected_count", [(10, 10, 8), (20, 20, 32), (5, 5, 2)])
def test_arrows_count_grows_with_map_size(rows: int, columns: int, expected_count: int) -> None:
    grid = build_serpentine_grid(rows, columns)
    _, end = LongestPath.calculate(grid)

    signs = place_arrows(grid, end, NO_USED_WALLS, Random(7))

    assert len(signs) == expected_count
    assert len({(sign.row, sign.column) for sign in signs}) == expected_count


@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize("rows, columns", [(6, 6), (12, 9), (20, 20)])
def test_arrows_of_a_random_maze_point_to_the_exit_and_junctions_come_first(
    seeded_mazes: None, algorithm: type[Algorithm], rows: int, columns: int
) -> None:
    grid = ColoredGrid(rows, columns)
    algorithm().on(grid)
    _, end = LongestPath.calculate(grid)
    candidates = [cell for cell in grid.each_cell() if is_candidate(grid, end, cell)]
    junctions = {(cell.row, cell.column) for cell in candidates if len(cell.links) >= 3}
    expected_count = min(len(candidates), max(1, round(grid.size * 0.08)))

    signs = place_arrows(grid, end, NO_USED_WALLS, Random(MAZE_SEED))
    cells = [(sign.row, sign.column) for sign in signs]
    junction_arrows = min(len(junctions), expected_count)

    assert len(signs) == expected_count
    assert len(set(cells)) == len(cells)
    assert set(cells[:junction_arrows]) <= junctions
    assert not set(cells[junction_arrows:]) & junctions

    for sign in signs:
        assert_sign_is_valid(grid, end, sign)


def test_same_seed_gives_the_same_arrows_and_another_seed_does_not() -> None:
    grid = build_serpentine_grid(10, 10)
    _, end = LongestPath.calculate(grid)

    first = place_arrows(grid, end, NO_USED_WALLS, Random(3))

    assert first == place_arrows(grid, end, NO_USED_WALLS, Random(3))
    assert first != place_arrows(grid, end, NO_USED_WALLS, Random(4))


@pytest.mark.parametrize("sign, box, x_scale, x_offset", [
    (ArrowSign(0, 1, Direction.EAST, Direction.NORTH), Box(60, 64, 72, 64, 96, 104), 1, 0),
    (ArrowSign(0, 1, Direction.EAST, Direction.SOUTH), Box(60, 64, 72, 64, 96, 104), -1, 0),
    (ArrowSign(0, 1, Direction.WEST, Direction.NORTH), Box(-64, 64, 72, -60, 96, 104), 1, 0),
    (ArrowSign(0, 1, Direction.WEST, Direction.SOUTH), Box(-64, 64, 72, -60, 96, 104), -1, 0),
    (ArrowSign(0, 0, Direction.NORTH, Direction.EAST), Box(-176, 140, 72, -144, 144, 104), 1, 16),
    (ArrowSign(0, 0, Direction.NORTH, Direction.WEST), Box(-176, 140, 72, -144, 144, 104), -1, 16),
    (ArrowSign(1, 0, Direction.SOUTH, Direction.EAST), Box(-176, -144, 72, -144, -140, 104), 1, 16),
    (ArrowSign(1, 0, Direction.SOUTH, Direction.WEST), Box(-176, -144, 72, -144, -140, 104), -1, 16),
])
def test_arrow_brush_is_a_thin_panel_on_its_wall_with_the_picture_turned_to_its_direction(
    sign: ArrowSign, box: Box, x_scale: int, x_offset: int
) -> None:
    brush, = arrow_brushes(MazeLayout(rows=2, columns=3), [sign], get_theme("medieval"))

    assert brush.box == box
    assert brush.texture == "arrow_m"
    assert (brush.x_scale, brush.y_scale) == (x_scale, 1)
    assert (brush.x_offset, brush.y_offset) == (x_offset, 8)


@pytest.mark.parametrize("theme, texture", [("medieval", "arrow_m"), ("metal", "rune_a"), ("base", "rune_a")])
def test_arrow_texture_comes_from_the_theme(theme: str, texture: str) -> None:
    sign = ArrowSign(0, 0, Direction.NORTH, Direction.EAST)

    brush, = arrow_brushes(MazeLayout(rows=2, columns=3), [sign], get_theme(theme))

    assert brush.texture == texture
