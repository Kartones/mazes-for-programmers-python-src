from collections.abc import Collection, Iterable
from random import Random

from exporters.quake.arrows import ArrowSign
from exporters.quake.brushes import Box, Brush, Entity
from exporters.quake.directions import Direction
from exporters.quake.doors import Door
from exporters.quake.entities import door, light, wall_torch
from exporters.quake.layout import (
    FLOOR_Z, MazeLayout, panel_texture_offset, panel_texture_y_offset, WALL_HEIGHT, WALL_THICKNESS
)
from exporters.quake.lights import LightSpot
from exporters.quake.themes import LightFixture, pick_wall_texture, Theme


PANEL_THICKNESS = 8
TELEPORT_WIDTH = 128
TELEPORT_HEIGHT = 128
TRIGGER_THICKNESS = 16
DOOR_THICKNESS = 16
FULL_SCALE = 1.0

TELEPORT_TEXTURE = "*teleport"
TRIGGER_TEXTURE = "trigger"

WALL_TOP_Z = FLOOR_Z + WALL_HEIGHT
CENTER_LIGHT_Z = FLOOR_Z + 72
WALL_LIGHT_Z = FLOOR_Z + 64
WALL_LIGHT_DISTANCE = 16
TORCH_Z = FLOOR_Z + 64
TORCH_WALL_DISTANCE = 8

LAMP_TEXTURE = "tlight05"
LAMP_WIDTH = 32
LAMP_HEIGHT = 64
LAMP_THICKNESS = 4
LAMP_BOTTOM_Z = FLOOR_Z + 32

# Signs are square pictures. The arrow of the arrow pictures points to the right
SIGN_TEXTURE_SIZE = 32
SIGN_SCALE = 1
SIGN_SIZE = SIGN_TEXTURE_SIZE * SIGN_SCALE
SIGN_THICKNESS = 4
ARROW_CENTER_Z = FLOOR_Z + 88
EXIT_SIGN_CENTER_Z = FLOOR_Z + 104
ARROW_BOTTOM_Z = ARROW_CENTER_Z - SIGN_SIZE // 2
EXIT_SIGN_BOTTOM_Z = EXIT_SIGN_CENTER_Z - SIGN_SIZE // 2
EXIT_SIGN_TEXTURE = "z_exit"

# With a positive x scale, the right side of a picture is at the east end of a north or south wall,
# and at the north end of an east or west wall
RIGHT_SIDE_DIRECTIONS = frozenset({Direction.EAST, Direction.NORTH})

# With a positive x scale, the player reads a text correctly on these walls. It is mirrored on the other walls
READABLE_WALLS = frozenset({Direction.NORTH, Direction.WEST})


def start_door_brushes(
    layout: MazeLayout, row: int, column: int, wall: Direction, theme: Theme, rng: Random
) -> tuple[Brush, ...]:
    """
    Closed door on a wall of the start cell, plus a wall panel above it when the door is lower than the wall
    """
    door_top = _door_top(theme)
    box = layout.wall_panel_box(
        row, column, wall, width=theme.door_width, height=door_top - FLOOR_Z, thickness=PANEL_THICKNESS
    )
    door_brush = _door_textured_brush(box, wall, theme)

    if door_top >= WALL_TOP_Z:
        return (door_brush,)

    top_box = layout.wall_panel_box(
        row, column, wall, width=theme.door_width, height=WALL_TOP_Z - door_top,
        thickness=PANEL_THICKNESS, bottom=door_top,
    )

    return door_brush, Brush(top_box, pick_wall_texture(theme, rng))


def teleport_brush(layout: MazeLayout, row: int, column: int, wall: Direction) -> Brush:
    box = layout.wall_panel_box(
        row, column, wall, width=TELEPORT_WIDTH, height=TELEPORT_HEIGHT, thickness=PANEL_THICKNESS
    )

    return Brush(box, TELEPORT_TEXTURE)


def trigger_brush(layout: MazeLayout, row: int, column: int, wall: Direction) -> Brush:
    box = layout.wall_panel_box(
        row, column, wall,
        width=TELEPORT_WIDTH, height=TELEPORT_HEIGHT, thickness=TRIGGER_THICKNESS, gap=PANEL_THICKNESS,
    )

    return Brush(box, TRIGGER_TEXTURE)


def door_entities(layout: MazeLayout, doors: Iterable[Door], theme: Theme) -> tuple[Entity, ...]:
    return tuple(door(_door_brush(layout, placed, theme), theme.door_sounds) for placed in doors)


def lintel_brushes(layout: MazeLayout, doors: Iterable[Door], theme: Theme, rng: Random) -> tuple[Brush, ...]:
    """
    Wall above each door, for the themes whose door is lower than the wall
    """
    door_top = _door_top(theme)

    if door_top >= WALL_TOP_Z:
        return ()

    return tuple(
        Brush(
            layout.doorway_box(placed.row, placed.column, placed.wall, WALL_THICKNESS, bottom=door_top, top=WALL_TOP_Z),
            pick_wall_texture(theme, rng),
        )
        for placed in doors
    )


def light_entities(layout: MazeLayout, spots: Iterable[LightSpot], fixture: LightFixture) -> tuple[Entity, ...]:
    return tuple(_light_entity(layout, spot, fixture) for spot in spots)


def lamp_brushes(layout: MazeLayout, spots: Iterable[LightSpot], fixture: LightFixture) -> tuple[Brush, ...]:
    """
    Lamp panels of all the wall lights, for the themes that have lamp panels
    """
    if fixture != LightFixture.LAMP_PANEL:
        return ()

    return tuple(_lamp_brush(layout, spot.row, spot.column, spot.wall) for spot in spots if spot.wall is not None)


def arrow_brushes(layout: MazeLayout, signs: Iterable[ArrowSign], theme: Theme) -> tuple[Brush, ...]:
    return tuple(
        _sign_brush(
            layout, sign.row, sign.column, sign.wall, theme.arrow, ARROW_BOTTOM_Z,
            mirrored=sign.pointing not in RIGHT_SIDE_DIRECTIONS,
        )
        for sign in signs
    )


def exit_sign_brushes(
    layout: MazeLayout, row: int, column: int, link: Direction, fixture_walls: Collection[Direction]
) -> tuple[Brush, ...]:
    """
    One sign on each side wall of the exit cell (a dead end), but not on a wall with a light fixture
    """
    taken = {link, link.opposite, *fixture_walls}

    return tuple(
        _sign_brush(
            layout, row, column, wall, EXIT_SIGN_TEXTURE, EXIT_SIGN_BOTTOM_Z, mirrored=wall not in READABLE_WALLS
        )
        for wall in Direction
        if wall not in taken
    )


def _door_top(theme: Theme) -> int:
    return FLOOR_Z + min(theme.door_height, WALL_HEIGHT)


def _door_textured_brush(box: Box, wall: Direction, theme: Theme) -> Brush:
    """
    A door texture taller than the wall is scaled down, so that the whole door picture fits in the brush
    """
    y_scale = min(FULL_SCALE, WALL_HEIGHT / theme.door_height)

    return Brush(
        box,
        theme.door,
        x_offset=panel_texture_offset(box, wall, theme.door_width),
        y_offset=panel_texture_y_offset(box.z2, y_scale, theme.door_height),
        y_scale=y_scale,
    )


def _door_brush(layout: MazeLayout, placed: Door, theme: Theme) -> Brush:
    box = layout.doorway_box(
        placed.row, placed.column, placed.wall, DOOR_THICKNESS, bottom=FLOOR_Z, top=_door_top(theme)
    )

    return _door_textured_brush(box, placed.wall, theme)


def _light_entity(layout: MazeLayout, spot: LightSpot, fixture: LightFixture) -> Entity:
    if spot.wall is None:
        return light((*layout.cell_center(spot.row, spot.column), CENTER_LIGHT_Z))

    if fixture == LightFixture.TORCH:
        return wall_torch(layout.wall_point(spot.row, spot.column, spot.wall, TORCH_WALL_DISTANCE, TORCH_Z))

    return light(layout.wall_point(spot.row, spot.column, spot.wall, WALL_LIGHT_DISTANCE, WALL_LIGHT_Z))


def _lamp_brush(layout: MazeLayout, row: int, column: int, wall: Direction) -> Brush:
    box = layout.wall_panel_box(
        row, column, wall, width=LAMP_WIDTH, height=LAMP_HEIGHT, thickness=LAMP_THICKNESS, bottom=LAMP_BOTTOM_Z
    )

    return Brush(
        box,
        LAMP_TEXTURE,
        x_offset=panel_texture_offset(box, wall, LAMP_WIDTH),
        y_offset=panel_texture_y_offset(box.z2, FULL_SCALE, LAMP_HEIGHT),
    )


def _sign_brush(
    layout: MazeLayout, row: int, column: int, wall: Direction, texture: str, bottom: int, mirrored: bool
) -> Brush:
    box = layout.wall_panel_box(
        row, column, wall, width=SIGN_SIZE, height=SIGN_SIZE, thickness=SIGN_THICKNESS, bottom=bottom
    )
    x_scale = -SIGN_SCALE if mirrored else SIGN_SCALE

    return Brush(
        box,
        texture,
        x_offset=panel_texture_offset(box, wall, SIGN_TEXTURE_SIZE, x_scale),
        y_offset=panel_texture_y_offset(box.z2, SIGN_SCALE, SIGN_TEXTURE_SIZE),
        x_scale=x_scale,
        y_scale=SIGN_SCALE,
    )
