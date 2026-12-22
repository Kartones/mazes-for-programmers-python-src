from collections.abc import Iterable
from dataclasses import dataclass
from typing import NamedTuple


Point = tuple[int, int, int]
Face = tuple[Point, Point, Point]

FACE_FORMAT = "( {} {} {} ) ( {} {} {} ) ( {} {} {} ) {} {} {} 0 {} {}"
SCALE_FORMAT = ".6g"
BLOCK_START = "{"
BLOCK_END = "}"
PROPERTY_FORMAT = '"{}" "{}"'
LINE_SEPARATOR = "\n"


@dataclass(frozen=True, slots=True)
class Box:
    x1: int
    y1: int
    z1: int
    x2: int
    y2: int
    z2: int

    def __post_init__(self) -> None:
        if self.x1 >= self.x2 or self.y1 >= self.y2 or self.z1 >= self.z2:
            raise ValueError("Box without volume: {}".format(self))


class Brush(NamedTuple):
    box: Box
    texture: str
    x_offset: int = 0
    y_offset: int = 0
    x_scale: float = 1
    y_scale: float = 1


class Entity(NamedTuple):
    properties: tuple[tuple[str, str], ...]
    brushes: tuple[Brush, ...] = ()


def box_faces(box: Box) -> tuple[Face, ...]:
    x1, y1, z1 = box.x1, box.y1, box.z1
    x2, y2, z2 = box.x2, box.y2, box.z2

    return (
        ((x1, y1, z1), (x1, y1 + 1, z1), (x1, y1, z1 + 1)),
        ((x1, y1, z1), (x1, y1, z1 + 1), (x1 + 1, y1, z1)),
        ((x1, y1, z1), (x1 + 1, y1, z1), (x1, y1 + 1, z1)),
        ((x2, y2, z2), (x2, y2 + 1, z2), (x2 + 1, y2, z2)),
        ((x2, y2, z2), (x2 + 1, y2, z2), (x2, y2, z2 + 1)),
        ((x2, y2, z2), (x2, y2, z2 + 1), (x2, y2 + 1, z2)),
    )


def serialize_brush(brush: Brush) -> str:
    alignment = (
        brush.x_offset, brush.y_offset, format(brush.x_scale, SCALE_FORMAT), format(brush.y_scale, SCALE_FORMAT)
    )
    face_lines = [
        FACE_FORMAT.format(*first, *second, *third, brush.texture, *alignment)
        for first, second, third in box_faces(brush.box)
    ]

    return LINE_SEPARATOR.join([BLOCK_START, *face_lines, BLOCK_END])


def serialize_entity(entity: Entity) -> str:
    property_lines = [PROPERTY_FORMAT.format(key, value) for key, value in entity.properties]
    brush_blocks = [serialize_brush(brush) for brush in entity.brushes]

    return LINE_SEPARATOR.join([BLOCK_START, *property_lines, *brush_blocks, BLOCK_END])


def serialize_map(entities: Iterable[Entity]) -> str:
    return "".join(serialize_entity(entity) + LINE_SEPARATOR for entity in entities)
