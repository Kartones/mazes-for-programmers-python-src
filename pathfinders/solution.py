from typing import TypeVar

from base.distance_grid import DistanceGrid
import pathfinders.dijkstra as Dijkstra
import pathfinders.longest_path as LongestPath


SolvableGrid = TypeVar("SolvableGrid", bound=DistanceGrid)


def store_solution(grid: SolvableGrid) -> SolvableGrid:
    start, end = LongestPath.calculate(grid)
    Dijkstra.calculate_distances(grid, start, end)
    return grid
