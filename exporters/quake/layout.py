from dataclasses import dataclass

from base.cell import Cell
from base.grid import Grid
from exporters.quake.brushes import Box, Point
from exporters.quake.directions import Direction


CELL_SIZE = 160
WALL_THICKNESS = 32
WALL_HEIGHT = 152
SLAB_THICKNESS = 32
FLOOR_Z = 0

HALF_CELL = CELL_SIZE // 2
HALF_WALL = WALL_THICKNESS // 2
CELL_CENTER_TO_WALL_FACE = HALF_CELL - HALF_WALL
CEILING_Z = FLOOR_Z + WALL_HEIGHT

# Quake coordinates must stay inside +-4096
MAX_ROWS = 50
MAX_COLUMNS = 50

POSITIVE_AXIS_WALLS = frozenset({Direction.EAST, Direction.NORTH})
X_AXIS_WALLS = frozenset({Direction.EAST, Direction.WEST})

Span = tuple[int, int]


@dataclass(frozen=True, slots=True)
class MazeLayout:
    rows: int
    columns: int

    def __post_init__(self) -> None:
        if self.rows > MAX_ROWS:
            raise ValueError("Quake only allows maps with {} rows maximum".format(MAX_ROWS))
        if self.columns > MAX_COLUMNS:
            raise ValueError("Quake only allows maps with {} columns maximum".format(MAX_COLUMNS))

    @property
    def _east(self) -> int:
        return self.columns * HALF_CELL

    @property
    def _north(self) -> int:
        return self.rows * HALF_CELL

    def cell_center(self, row: int, column: int) -> tuple[int, int]:
        x = -self._east + column * CELL_SIZE + HALF_CELL
        y = self._north - row * CELL_SIZE - HALF_CELL

        return x, y

    def floor_box(self, row: int, column: int) -> Box:
        """
        Floor of a cell. At the maze border it reaches under the outer wall
        """
        x, y = self.cell_center(row, column)
        x_span = _floor_span(x, self._east)
        y_span = _floor_span(y, self._north)

        return Box(x_span[0], y_span[0], FLOOR_Z - SLAB_THICKNESS, x_span[1], y_span[1], FLOOR_Z)

    def ceiling_box(self) -> Box:
        east = self._east + HALF_WALL
        north = self._north + HALF_WALL

        return Box(-east, -north, CEILING_Z, east, north, CEILING_Z + SLAB_THICKNESS)

    def outer_wall_boxes(self) -> tuple[Box, ...]:
        west, east = _wall_span(-self._east), _wall_span(self._east)
        south, north = _wall_span(-self._north), _wall_span(self._north)
        column_spans = [_segment_span(self.cell_center(0, column)[0]) for column in range(self.columns)]
        row_spans = [_segment_span(self.cell_center(row, 0)[1]) for row in range(self.rows)]

        return (
            *(_wall_box(x_span, north) for x_span in column_spans),
            *(_wall_box(x_span, south) for x_span in column_spans),
            *(_wall_box(east, y_span) for y_span in row_spans),
            *(_wall_box(west, y_span) for y_span in row_spans),
        )

    def inner_wall_boxes(self, grid: Grid) -> tuple[Box, ...]:
        east_walls = [
            self._east_wall_box(cell) for cell in grid.each_cell() if cell.east and not cell.linked_to(cell.east)
        ]
        south_walls = [
            self._south_wall_box(cell) for cell in grid.each_cell() if cell.south and not cell.linked_to(cell.south)
        ]

        return tuple(east_walls + south_walls)

    def wall_panel_box(
        self, row: int, column: int, wall: Direction, width: int, height: int, thickness: int,
        gap: int = 0, bottom: int = FLOOR_Z,
    ) -> Box:
        """
        Box centered on one of the walls of a cell, `gap` units away from the wall face and `bottom` units high
        """
        across_center, along_center = self._wall_axes(row, column, wall)
        far = CELL_CENTER_TO_WALL_FACE - gap
        across = _directed_span(across_center, wall, far - thickness, far)
        along = (along_center - width // 2, along_center + width // 2)

        return _oriented_box(wall, across, along, (bottom, bottom + height))

    def doorway_box(self, row: int, column: int, wall: Direction, thickness: int, bottom: int, top: int) -> Box:
        """
        Box centered in the wall line between a cell and its neighbour, as wide as the opening between them
        """
        across_center, along_center = self._wall_axes(row, column, wall)
        half_thickness = thickness // 2
        across = _directed_span(across_center, wall, HALF_CELL - half_thickness, HALF_CELL + half_thickness)
        along = (along_center - CELL_CENTER_TO_WALL_FACE, along_center + CELL_CENTER_TO_WALL_FACE)

        return _oriented_box(wall, across, along, (bottom, top))

    def wall_point(self, row: int, column: int, wall: Direction, distance: int, z: int) -> Point:
        """
        Point centered on one of the walls of a cell, `distance` units away from the wall face
        """
        across_center, along_center = self._wall_axes(row, column, wall)
        reach = CELL_CENTER_TO_WALL_FACE - distance
        across, _ = _directed_span(across_center, wall, reach, reach)

        if wall in X_AXIS_WALLS:
            return across, along_center, z

        return along_center, across, z

    def _wall_axes(self, row: int, column: int, wall: Direction) -> tuple[int, int]:
        x, y = self.cell_center(row, column)

        return (x, y) if wall in X_AXIS_WALLS else (y, x)

    def _east_wall_box(self, cell: Cell) -> Box:
        x, y = self.cell_center(cell.row, cell.column)

        return _wall_box(_wall_span(x + HALF_CELL), _segment_span(y))

    def _south_wall_box(self, cell: Cell) -> Box:
        x, y = self.cell_center(cell.row, cell.column)

        return _wall_box(_segment_span(x), _wall_span(y - HALF_CELL))


def panel_texture_offset(box: Box, wall: Direction, texture_width: int, x_scale: float = 1) -> int:
    """
    X offset that makes the picture fill the panel from one side to the other. A negative scale mirrors the picture
    """
    horizontal_minimum, horizontal_maximum = (box.y1, box.y2) if wall in X_AXIS_WALLS else (box.x1, box.x2)

    if x_scale < 0:
        return round(horizontal_maximum / -x_scale) % texture_width

    return round(-horizontal_minimum / x_scale) % texture_width


def panel_texture_y_offset(z_top: int, y_scale: float, texture_height: int) -> int:
    return round(z_top / y_scale) % texture_height


def _wall_span(boundary: int) -> Span:
    return boundary - HALF_WALL, boundary + HALF_WALL


def _segment_span(cell_center: int) -> Span:
    reach = HALF_CELL + HALF_WALL

    return cell_center - reach, cell_center + reach


def _floor_span(cell_center: int, maze_border: int) -> Span:
    low = cell_center - HALF_CELL
    high = cell_center + HALF_CELL

    return (
        low - HALF_WALL if low == -maze_border else low,
        high + HALF_WALL if high == maze_border else high,
    )


def _wall_box(x_span: Span, y_span: Span) -> Box:
    return Box(x_span[0], y_span[0], FLOOR_Z, x_span[1], y_span[1], CEILING_Z)


def _directed_span(center: int, wall: Direction, near: int, far: int) -> Span:
    if wall in POSITIVE_AXIS_WALLS:
        return center + near, center + far

    return center - far, center - near


def _oriented_box(wall: Direction, across: Span, along: Span, z_span: Span) -> Box:
    x_span, y_span = (across, along) if wall in X_AXIS_WALLS else (along, across)

    return Box(x_span[0], y_span[0], z_span[0], x_span[1], y_span[1], z_span[1])
