import re
from typing import NamedTuple

from exporters.quake.brushes import Box


Point = tuple[int, int, int]

BLOCK_START = "{"
BLOCK_END = "}"
ENTITY_DEPTH = 1
BRUSH_DEPTH = 2
AXES = 3
FACES_PER_BRUSH = 6

INTEGER = r"(-?\d+)"
POINT = r"\( {0} {0} {0} \)".format(INTEGER)
DECIMAL = r"(-?\d+(?:\.\d+)?)"
FACE_PATTERN = re.compile(r"^{0} {0} {0} (\S+) {1} {1} {1} {2} {2}$".format(POINT, INTEGER, DECIMAL))
PROPERTY_PATTERN = re.compile(r'^"([^"]+)" "([^"]*)"$')


class ParsedFace(NamedTuple):
    points: tuple[Point, Point, Point]
    texture: str
    x_offset: int
    y_offset: int
    x_scale: float
    y_scale: float


class ParsedBrush(NamedTuple):
    faces: tuple[ParsedFace, ...]

    @property
    def textures(self) -> set[str]:
        return {face.texture for face in self.faces}

    @property
    def x_offsets(self) -> set[int]:
        return {face.x_offset for face in self.faces}

    @property
    def y_offsets(self) -> set[int]:
        return {face.y_offset for face in self.faces}

    @property
    def x_scales(self) -> set[float]:
        return {face.x_scale for face in self.faces}

    @property
    def y_scales(self) -> set[float]:
        return {face.y_scale for face in self.faces}

    @property
    def box(self) -> Box:
        """
        Bounds from the plane of each face, so it does not depend on which points the exporter picks on that plane
        """
        assert len(self.faces) == FACES_PER_BRUSH

        planes: list[list[int]] = [[] for _ in range(AXES)]
        for face in self.faces:
            axis = _normal_axis(face)
            planes[axis].append(face.points[0][axis])

        assert all(len(axis_planes) == 2 for axis_planes in planes)
        (x1, x2), (y1, y2), (z1, z2) = (sorted(axis_planes) for axis_planes in planes)

        return Box(x1, y1, z1, x2, y2, z2)


class ParsedEntity(NamedTuple):
    properties: dict[str, str]
    brushes: tuple[ParsedBrush, ...]

    @property
    def classname(self) -> str:
        return self.properties["classname"]

    @property
    def origin(self) -> Point:
        x, y, z = (int(value) for value in self.properties["origin"].split(" "))
        return x, y, z


def parse_map(text: str) -> list[ParsedEntity]:
    entities: list[ParsedEntity] = []
    properties: dict[str, str] = {}
    brushes: list[ParsedBrush] = []
    faces: list[ParsedFace] = []
    depth = 0

    for line in text.splitlines():
        if line == BLOCK_START:
            depth += 1
            assert depth <= BRUSH_DEPTH, "Block nested too deep"
        elif line == BLOCK_END:
            assert depth > 0, "Block end without block start"
            if depth == BRUSH_DEPTH:
                brushes.append(ParsedBrush(tuple(faces)))
                faces = []
            else:
                entities.append(ParsedEntity(properties, tuple(brushes)))
                properties, brushes = {}, []
            depth -= 1
        elif depth == BRUSH_DEPTH:
            faces.append(_parse_face(line))
        else:
            assert depth == ENTITY_DEPTH, "Property outside of an entity: {}".format(line)
            assert not brushes, "Property after a brush: {}".format(line)
            key, value = _parse_property(line)
            assert key not in properties, "Duplicated property: {}".format(key)
            properties[key] = value

    assert depth == 0, "Unbalanced braces"

    return entities


def _parse_face(line: str) -> ParsedFace:
    match = FACE_PATTERN.match(line)
    assert match is not None, "Invalid face line: {}".format(line)

    numbers = [int(value) for value in match.groups()[:9]]
    first, second, third = (
        (numbers[index], numbers[index + 1], numbers[index + 2]) for index in range(0, len(numbers), AXES)
    )

    return ParsedFace(
        points=(first, second, third),
        texture=match.group(10),
        x_offset=int(match.group(11)),
        y_offset=int(match.group(12)),
        x_scale=float(match.group(14)),
        y_scale=float(match.group(15)),
    )


def _parse_property(line: str) -> tuple[str, str]:
    match = PROPERTY_PATTERN.match(line)
    assert match is not None, "Invalid property line: {}".format(line)

    return match.group(1), match.group(2)


def _normal_axis(face: ParsedFace) -> int:
    first, second, third = face.points
    u = [second[axis] - first[axis] for axis in range(AXES)]
    v = [third[axis] - first[axis] for axis in range(AXES)]
    normal = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])

    non_zero_axes = [axis for axis in range(AXES) if normal[axis] != 0]
    assert len(non_zero_axes) == 1, "Face is not axis aligned: {}".format(face)

    return non_zero_axes[0]
