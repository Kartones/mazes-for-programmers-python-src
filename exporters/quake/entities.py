from collections.abc import Iterable

from exporters.quake.brushes import Brush, Entity, Point
from exporters.quake.directions import Direction
from exporters.quake.themes import Theme


WAD_FILE = "quake.wad"
NEXT_MAP = "start"
LIGHT_INTENSITY = 300

DOOR_ANGLE_UP = -1
DOOR_SPEED = 100
DOOR_WAIT_SECONDS = 3

CLASSNAME = "classname"
ORIGIN = "origin"
ANGLE = "angle"
LIGHT = "light"
SPAWNFLAGS = "spawnflags"


def worldspawn(theme: Theme, message: str, brushes: Iterable[Brush]) -> Entity:
    properties = (
        (CLASSNAME, "worldspawn"),
        ("wad", WAD_FILE),
        ("worldtype", str(theme.worldtype)),
        ("message", message),
    )

    return Entity(properties, tuple(brushes))


def player_start(origin: Point, facing: Direction) -> Entity:
    return _facing_entity("info_player_start", origin, facing)


def monster(classname: str, origin: Point, facing: Direction, spawnflags: int) -> Entity:
    entity = _facing_entity(classname, origin, facing)

    if not spawnflags:
        return entity

    return Entity((*entity.properties, (SPAWNFLAGS, str(spawnflags))))


def item(classname: str, origin: Point) -> Entity:
    return Entity(((CLASSNAME, classname), (ORIGIN, _format_origin(origin))))


def light(origin: Point) -> Entity:
    return _light_entity("light", origin)


def wall_torch(origin: Point) -> Entity:
    return _light_entity("light_torch_small_walltorch", origin)


def hull_fill_anchor(origin: Point) -> Entity:
    """
    Entity without effect in the game (it removes itself). qbsp removes the outside of the collision hulls
    only when a point entity is in their empty space, and the other entities are too near to a wall or to the floor
    """
    return item("info_null", origin)


def level_exit_trigger(brush: Brush) -> Entity:
    return Entity(((CLASSNAME, "trigger_changelevel"), ("map", NEXT_MAP)), (brush,))


def wall_panel(brush: Brush) -> Entity:
    return Entity(((CLASSNAME, "func_wall"),), (brush,))


def illusionary_detail(brushes: Iterable[Brush]) -> Entity:
    """
    ericw-tools entity: its brushes are drawn, but they have no collision and they do not split the vis leafs
    """
    return Entity(((CLASSNAME, "func_detail_illusionary"),), tuple(brushes))


def door(brush: Brush, sounds: int) -> Entity:
    properties = (
        (CLASSNAME, "func_door"),
        (ANGLE, str(DOOR_ANGLE_UP)),
        ("speed", str(DOOR_SPEED)),
        ("wait", str(DOOR_WAIT_SECONDS)),
        ("sounds", str(sounds)),
    )

    return Entity(properties, (brush,))


def _light_entity(classname: str, origin: Point) -> Entity:
    return Entity(((CLASSNAME, classname), (ORIGIN, _format_origin(origin)), (LIGHT, str(LIGHT_INTENSITY))))


def _facing_entity(classname: str, origin: Point, facing: Direction) -> Entity:
    return Entity(((CLASSNAME, classname), (ORIGIN, _format_origin(origin)), (ANGLE, str(facing.angle))))


def _format_origin(origin: Point) -> str:
    return "{} {} {}".format(*origin)
