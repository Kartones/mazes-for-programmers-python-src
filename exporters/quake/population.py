from collections.abc import Iterable

from exporters.quake.brushes import Entity, Point
from exporters.quake.entities import item, monster
from exporters.quake.items import WeaponSpot
from exporters.quake.layout import FLOOR_Z, MazeLayout
from exporters.quake.monsters import Monster


Key = tuple[int, int]

POINT_ENTITY_Z = FLOOR_Z + 24
MID_AIR_Z = FLOOR_Z + 56
WEAPON_SHIFT = 32

HEALTH_CLASSNAME = "item_health"

# Ammo and health boxes have their origin at the minimum corner of their 32x32 box, and they drop to the floor
ITEM_BOX_HALF_SIZE = 16
ITEM_BOX_Z = FLOOR_Z + 8


def point_entity_origin(layout: MazeLayout, row: int, column: int) -> Point:
    return (*layout.cell_center(row, column), POINT_ENTITY_Z)


def mid_air_origin(layout: MazeLayout, row: int, column: int) -> Point:
    return (*layout.cell_center(row, column), MID_AIR_Z)


def monster_entities(layout: MazeLayout, monsters: Iterable[Monster]) -> tuple[Entity, ...]:
    return tuple(
        monster(
            placed.classname, point_entity_origin(layout, placed.row, placed.column), placed.facing, placed.spawnflags
        )
        for placed in monsters
    )


def weapon_entities(layout: MazeLayout, weapons: Iterable[WeaponSpot]) -> tuple[Entity, ...]:
    """
    Each weapon stands at the west side of its cell, and its ammo box at the east side
    """
    return tuple(entity for spot in weapons for entity in _weapon_with_ammo(layout, spot))


def health_entities(layout: MazeLayout, cells: Iterable[Key]) -> tuple[Entity, ...]:
    return tuple(item(HEALTH_CLASSNAME, _item_box_origin(*layout.cell_center(*key))) for key in cells)


def _weapon_with_ammo(layout: MazeLayout, spot: WeaponSpot) -> tuple[Entity, Entity]:
    x, y = layout.cell_center(spot.row, spot.column)

    return (
        item(spot.weapon, (x - WEAPON_SHIFT, y, POINT_ENTITY_Z)),
        item(spot.ammo, _item_box_origin(x + WEAPON_SHIFT, y)),
    )


def _item_box_origin(center_x: int, center_y: int) -> Point:
    return center_x - ITEM_BOX_HALF_SIZE, center_y - ITEM_BOX_HALF_SIZE, ITEM_BOX_Z
