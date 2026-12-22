import pytest

from exporters.quake.brushes import Box, Brush, Entity, serialize_brush, serialize_entity, serialize_map


# Point order of each face is the one verified to compile with ericw-tools qbsp
EXPECTED_BRUSH = "\n".join([
    "{",
    "( -16 -32 0 ) ( -16 -31 0 ) ( -16 -32 1 ) city4_7 0 0 0 1 1",
    "( -16 -32 0 ) ( -16 -32 1 ) ( -15 -32 0 ) city4_7 0 0 0 1 1",
    "( -16 -32 0 ) ( -15 -32 0 ) ( -16 -31 0 ) city4_7 0 0 0 1 1",
    "( 16 32 192 ) ( 16 33 192 ) ( 17 32 192 ) city4_7 0 0 0 1 1",
    "( 16 32 192 ) ( 17 32 192 ) ( 16 32 193 ) city4_7 0 0 0 1 1",
    "( 16 32 192 ) ( 16 32 193 ) ( 16 33 192 ) city4_7 0 0 0 1 1",
    "}",
])


def test_brush_serializes_six_faces_in_the_compilable_point_order() -> None:
    brush = Brush(box=Box(-16, -32, 0, 16, 32, 192), texture="city4_7")

    assert serialize_brush(brush) == EXPECTED_BRUSH


def test_brush_x_offset_applies_to_every_face() -> None:
    brush = Brush(box=Box(0, 0, 0, 8, 128, 192), texture="door03_2", x_offset=64)

    face_lines = serialize_brush(brush).splitlines()[1:-1]

    assert len(face_lines) == 6
    assert all(line.endswith(" door03_2 64 0 0 1 1") for line in face_lines)


def test_brush_y_offset_and_y_scale_apply_to_every_face() -> None:
    brush = Brush(box=Box(0, 0, 0, 8, 128, 152), texture="door03_2", x_offset=64, y_offset=32, y_scale=152 / 192)

    face_lines = serialize_brush(brush).splitlines()[1:-1]

    assert all(line.endswith(" door03_2 64 32 0 1 0.791667") for line in face_lines)


def test_brush_negative_x_scale_is_written_to_every_face() -> None:
    brush = Brush(
        box=Box(0, 0, 56, 64, 4, 120), texture="arrow_m", x_offset=16, y_offset=28, x_scale=-2, y_scale=2
    )

    face_lines = serialize_brush(brush).splitlines()[1:-1]

    assert all(line.endswith(" arrow_m 16 28 0 -2 2") for line in face_lines)


@pytest.mark.parametrize("coordinates", [
    (0, 0, 0, 0, 8, 8),
    (0, 0, 0, 8, 0, 8),
    (0, 0, 0, 8, 8, 0),
    (8, 0, 0, 0, 8, 8),
    (0, 8, 0, 8, 0, 8),
    (0, 0, 8, 8, 8, 0),
])
def test_box_without_volume_is_rejected(coordinates: tuple[int, int, int, int, int, int]) -> None:
    with pytest.raises(ValueError):
        Box(*coordinates)


def test_point_entity_serializes_its_properties_in_order() -> None:
    entity = Entity(properties=(("classname", "monster_dog"), ("origin", "128 128 24"), ("angle", "180")))

    assert serialize_entity(entity) == "\n".join([
        "{",
        '"classname" "monster_dog"',
        '"origin" "128 128 24"',
        '"angle" "180"',
        "}",
    ])


def test_brush_entity_serializes_its_brushes_after_its_properties() -> None:
    brush = Brush(box=Box(-16, -32, 0, 16, 32, 192), texture="city4_7")
    entity = Entity(properties=(("classname", "worldspawn"),), brushes=(brush, brush))

    assert serialize_entity(entity) == "\n".join([
        "{",
        '"classname" "worldspawn"',
        EXPECTED_BRUSH,
        EXPECTED_BRUSH,
        "}",
    ])


def test_map_serializes_entities_in_order_and_ends_with_a_newline() -> None:
    first = Entity(properties=(("classname", "worldspawn"),))
    second = Entity(properties=(("classname", "light"),))

    assert serialize_map([first, second]) == '{\n"classname" "worldspawn"\n}\n{\n"classname" "light"\n}\n'
