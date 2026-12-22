from typing import cast

import pytest

from base.cell import Cell
from exporters.quake.brushes import Box
from exporters.quake.directions import Direction, linked_directions
from exporters.quake.layout import (
    MAX_COLUMNS, MAX_ROWS, MazeLayout, panel_texture_offset, panel_texture_y_offset
)

from test.quake_grids import build_grid, build_spiral_grid


MAX_COORDINATE = 4096


def test_cell_centers_put_the_maze_center_on_the_origin_with_row_zero_at_north() -> None:
    layout = MazeLayout(rows=2, columns=4)

    assert layout.cell_center(0, 0) == (-240, 80)
    assert layout.cell_center(0, 3) == (240, 80)
    assert layout.cell_center(1, 0) == (-240, -80)
    assert layout.cell_center(1, 3) == (240, -80)


def test_ceiling_covers_the_maze_and_its_outer_walls() -> None:
    layout = MazeLayout(rows=3, columns=3)

    assert layout.ceiling_box() == Box(-256, -256, 152, 256, 256, 184)


def test_cell_floors_reach_under_the_outer_walls_at_the_maze_border() -> None:
    layout = MazeLayout(rows=3, columns=3)

    assert layout.floor_box(0, 0) == Box(-256, 80, -32, -80, 256, 0)
    assert layout.floor_box(0, 1) == Box(-80, 80, -32, 80, 256, 0)
    assert layout.floor_box(1, 1) == Box(-80, -80, -32, 80, 80, 0)
    assert layout.floor_box(2, 2) == Box(80, -256, -32, 256, -80, 0)


def test_cell_floors_cover_the_same_extent_as_the_ceiling_without_overlap() -> None:
    layout = MazeLayout(rows=4, columns=7)
    ceiling = layout.ceiling_box()

    floors = [layout.floor_box(row, column) for row in range(4) for column in range(7)]
    floors_area = sum((box.x2 - box.x1) * (box.y2 - box.y1) for box in floors)

    assert floors_area == (ceiling.x2 - ceiling.x1) * (ceiling.y2 - ceiling.y1)
    assert min(box.x1 for box in floors) == ceiling.x1
    assert max(box.x2 for box in floors) == ceiling.x2
    assert min(box.y1 for box in floors) == ceiling.y1
    assert max(box.y2 for box in floors) == ceiling.y2
    assert len({(box.x1, box.y1) for box in floors}) == len(floors)


def test_outer_walls_have_one_segment_for_each_border_cell_and_overlap_at_corners() -> None:
    layout = MazeLayout(rows=3, columns=3)

    boxes = layout.outer_wall_boxes()

    assert len(boxes) == 12
    assert set(boxes) == {
        Box(-256, 224, 0, -64, 256, 152),
        Box(-96, 224, 0, 96, 256, 152),
        Box(64, 224, 0, 256, 256, 152),
        Box(-256, -256, 0, -64, -224, 152),
        Box(-96, -256, 0, 96, -224, 152),
        Box(64, -256, 0, 256, -224, 152),
        Box(224, 64, 0, 256, 256, 152),
        Box(224, -96, 0, 256, 96, 152),
        Box(224, -256, 0, 256, -64, 152),
        Box(-256, 64, 0, -224, 256, 152),
        Box(-256, -96, 0, -224, 96, 152),
        Box(-256, -256, 0, -224, -64, 152),
    }


def test_inner_walls_exist_only_between_unlinked_neighbours() -> None:
    layout = MazeLayout(rows=3, columns=3)

    boxes = layout.inner_wall_boxes(build_spiral_grid())

    assert len(boxes) == 4
    assert set(boxes) == {
        Box(64, -96, 0, 96, 96, 152),
        Box(-256, 64, 0, -64, 96, 152),
        Box(-96, 64, 0, 96, 96, 152),
        Box(-96, -96, 0, 96, -64, 152),
    }


def test_inner_walls_of_a_grid_without_links_separate_every_cell() -> None:
    layout = MazeLayout(rows=2, columns=3)

    boxes = layout.inner_wall_boxes(build_grid(2, 3, links=()))

    assert set(boxes) == {
        Box(-96, -16, 0, -64, 176, 152),
        Box(64, -16, 0, 96, 176, 152),
        Box(-96, -176, 0, -64, 16, 152),
        Box(64, -176, 0, 96, 16, 152),
        Box(-256, -16, 0, -64, 16, 152),
        Box(-96, -16, 0, 96, 16, 152),
        Box(64, -16, 0, 256, 16, 152),
    }


@pytest.mark.parametrize("wall, expected", [
    (Direction.EAST, Box(56, -64, 0, 64, 64, 192)),
    (Direction.WEST, Box(-64, -64, 0, -56, 64, 192)),
    (Direction.NORTH, Box(-64, 56, 0, 64, 64, 192)),
    (Direction.SOUTH, Box(-64, -64, 0, 64, -56, 192)),
])
def test_wall_panel_is_centered_and_flush_against_the_wall_face(wall: Direction, expected: Box) -> None:
    layout = MazeLayout(rows=3, columns=3)

    assert layout.wall_panel_box(row=1, column=1, wall=wall, width=128, height=192, thickness=8) == expected


def test_wall_panel_with_gap_stands_in_front_of_a_flush_panel() -> None:
    layout = MazeLayout(rows=3, columns=3)

    box = layout.wall_panel_box(row=0, column=0, wall=Direction.WEST, width=128, height=128, thickness=16, gap=8)

    assert box == Box(-216, 96, 0, -200, 224, 128)


def test_wall_panel_with_bottom_hangs_above_the_floor() -> None:
    layout = MazeLayout(rows=3, columns=3)

    box = layout.wall_panel_box(row=1, column=1, wall=Direction.NORTH, width=32, height=64, thickness=4, bottom=64)

    assert box == Box(-16, 60, 64, 16, 64, 128)


@pytest.mark.parametrize("wall, expected", [
    (Direction.EAST, Box(72, -64, 0, 88, 64, 192)),
    (Direction.WEST, Box(-88, -64, 0, -72, 64, 192)),
    (Direction.NORTH, Box(-64, 72, 0, 64, 88, 192)),
    (Direction.SOUTH, Box(-64, -88, 0, 64, -72, 192)),
])
def test_doorway_box_is_centered_in_the_wall_line_and_as_wide_as_the_opening(wall: Direction, expected: Box) -> None:
    layout = MazeLayout(rows=3, columns=3)

    assert layout.doorway_box(row=1, column=1, wall=wall, thickness=16, bottom=0, top=192) == expected


def test_doorway_box_with_the_wall_thickness_fills_the_opening_above_a_low_door() -> None:
    layout = MazeLayout(rows=3, columns=3)

    box = layout.doorway_box(row=1, column=1, wall=Direction.SOUTH, thickness=32, bottom=128, top=192)

    assert box == Box(-64, -96, 128, 64, -64, 192)


@pytest.mark.parametrize("wall, distance, z, expected", [
    (Direction.EAST, 8, 88, (56, 0, 88)),
    (Direction.WEST, 8, 88, (-56, 0, 88)),
    (Direction.NORTH, 16, 96, (0, 48, 96)),
    (Direction.SOUTH, 16, 96, (0, -48, 96)),
])
def test_wall_point_is_centered_on_the_wall_at_a_distance_from_its_face(
    wall: Direction, distance: int, z: int, expected: tuple[int, int, int]
) -> None:
    layout = MazeLayout(rows=3, columns=3)

    assert layout.wall_point(row=1, column=1, wall=wall, distance=distance, z=z) == expected


@pytest.mark.parametrize("wall, box, expected", [
    (Direction.EAST, Box(72, -64, 0, 80, 64, 192), 64),
    (Direction.WEST, Box(-80, 128, 0, -72, 256, 192), 0),
    (Direction.NORTH, Box(32, 72, 0, 160, 80, 192), 96),
    (Direction.SOUTH, Box(-160, -80, 0, -32, -72, 192), 32),
])
def test_panel_texture_offset_uses_the_horizontal_axis_of_the_wall(wall: Direction, box: Box, expected: int) -> None:
    assert panel_texture_offset(box, wall, texture_width=128) == expected


@pytest.mark.parametrize("wall, box, x_scale, expected", [
    (Direction.EAST, Box(60, 48, 56, 64, 112, 120), 2, 8),
    (Direction.EAST, Box(60, 48, 56, 64, 112, 120), -2, 24),
    (Direction.SOUTH, Box(-170, -144, 56, -106, -140, 120), 2, 21),
    (Direction.SOUTH, Box(-170, -144, 56, -106, -140, 120), -2, 11),
])
def test_panel_texture_offset_of_a_scaled_or_mirrored_picture_fills_the_panel(
    wall: Direction, box: Box, x_scale: float, expected: int
) -> None:
    assert panel_texture_offset(box, wall, texture_width=32, x_scale=x_scale) == expected


@pytest.mark.parametrize("z_top, y_scale, texture_height, expected", [
    (152, 152 / 192, 192, 0),
    (128, 1, 128, 0),
    (96, 1, 64, 32),
    (100, 1, 64, 36),
    (76, 0.5, 192, 152),
])
def test_panel_texture_y_offset_puts_the_top_of_the_picture_at_the_top_of_the_brush(
    z_top: int, y_scale: float, texture_height: int, expected: int
) -> None:
    assert panel_texture_y_offset(z_top, y_scale, texture_height) == expected


def test_linked_directions_follow_the_cell_links() -> None:
    grid = build_spiral_grid()

    assert linked_directions(cast(Cell, grid[1, 1])) == (Direction.WEST,)
    assert set(linked_directions(cast(Cell, grid[0, 2]))) == {Direction.WEST, Direction.SOUTH}
    assert set(linked_directions(cast(Cell, grid[2, 0]))) == {Direction.NORTH, Direction.EAST}


def test_direction_values_are_quake_angles() -> None:
    assert [direction.angle for direction in (Direction.EAST, Direction.NORTH, Direction.WEST, Direction.SOUTH)] == [
        0, 90, 180, 270
    ]
    assert Direction.EAST.opposite == Direction.WEST
    assert Direction.SOUTH.opposite == Direction.NORTH


def test_biggest_maze_stays_inside_quake_coordinate_limits() -> None:
    layout = MazeLayout(rows=MAX_ROWS, columns=MAX_COLUMNS)
    floors = [layout.floor_box(row, column) for row in (0, MAX_ROWS - 1) for column in (0, MAX_COLUMNS - 1)]

    for box in (layout.ceiling_box(), *floors, *layout.outer_wall_boxes()):
        coordinates = (box.x1, box.y1, box.z1, box.x2, box.y2, box.z2)
        assert all(abs(coordinate) <= MAX_COORDINATE for coordinate in coordinates)


@pytest.mark.parametrize("rows, columns", [(MAX_ROWS + 1, 2), (2, MAX_COLUMNS + 1)])
def test_maze_bigger_than_quake_coordinate_limits_is_rejected(rows: int, columns: int) -> None:
    assert (MAX_ROWS, MAX_COLUMNS) == (50, 50)

    with pytest.raises(ValueError):
        MazeLayout(rows, columns)
