import pytest

from exporters.quake.brushes import Box
from exporters.quake.directions import Direction
from exporters.quake.fixtures import exit_sign_brushes
from exporters.quake.layout import MazeLayout


NORTH_SIGN = (Box(-16, 140, 88, 16, 144, 120), 1, 16)
SOUTH_SIGN = (Box(-16, 16, 88, 16, 20, 120), -1, 16)
EAST_SIGN = (Box(60, 64, 88, 64, 96, 120), -1, 0)
WEST_SIGN = (Box(-64, 64, 88, -60, 96, 120), 1, 0)

Sign = tuple[Box, int, int]


@pytest.mark.parametrize("link, expected", [
    (Direction.EAST, [NORTH_SIGN, SOUTH_SIGN]),
    (Direction.WEST, [NORTH_SIGN, SOUTH_SIGN]),
    (Direction.NORTH, [EAST_SIGN, WEST_SIGN]),
    (Direction.SOUTH, [EAST_SIGN, WEST_SIGN]),
])
def test_exit_cell_has_a_readable_sign_on_each_side_wall(link: Direction, expected: list[Sign]) -> None:
    brushes = exit_sign_brushes(MazeLayout(rows=2, columns=3), row=0, column=1, link=link, fixture_walls=())

    signs = [(brush.box, brush.x_scale, brush.x_offset) for brush in brushes]

    assert sorted(signs, key=str) == sorted(expected, key=str)
    assert all(brush.texture == "z_exit" for brush in brushes)
    assert all((brush.y_scale, brush.y_offset) == (1, 24) for brush in brushes)


@pytest.mark.parametrize("link, fixture_wall, expected", [
    (Direction.EAST, Direction.NORTH, SOUTH_SIGN),
    (Direction.EAST, Direction.SOUTH, NORTH_SIGN),
    (Direction.SOUTH, Direction.EAST, WEST_SIGN),
    (Direction.NORTH, Direction.WEST, EAST_SIGN),
])
def test_side_wall_with_a_light_fixture_gets_no_exit_sign(
    link: Direction, fixture_wall: Direction, expected: Sign
) -> None:
    brush, = exit_sign_brushes(MazeLayout(rows=2, columns=3), row=0, column=1, link=link, fixture_walls=[fixture_wall])

    assert (brush.box, brush.x_scale, brush.x_offset) == expected
