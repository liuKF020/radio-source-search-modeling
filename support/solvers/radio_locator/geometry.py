"""第一问角域交会与直径圆判定的基础几何算法。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import combinations
from math import cos, hypot, radians, sin
from typing import Literal

Point = tuple[float, float]
EPS = 1e-9


@dataclass(frozen=True)
class Observation:
    """固定检测位置处的方位观测，角度单位为度。"""

    x: float
    y: float
    bearing_deg: float


@dataclass(frozen=True)
class DiameterCircle:
    endpoints: tuple[Point, Point]
    center: Point
    radius: float
    covers_polygon: bool


@dataclass(frozen=True)
class LocalizationResult:
    status: Literal["bounded", "empty", "degenerate", "unbounded"]
    vertices: tuple[Point, ...]
    diameter: float | None
    diameter_circles: tuple[DiameterCircle, ...]
    diameter_circle_cover: bool | None

    def to_dict(self) -> dict:
        """按固定字段输出可序列化为JSON的定位结果。"""
        return asdict(self)


def _cross(a: Point, b: Point) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def _direction(angle_deg: float) -> Point:
    angle = radians(angle_deg)
    return (cos(angle), sin(angle))


def _normalise(angle_deg: float) -> float:
    return angle_deg % 360.0


def _inside_sector(point: Point, obs: Observation, error_deg: float) -> bool:
    """以叉积判断点是否位于逆时针角域内，角域张角不超过180度。"""
    relative = _sub(point, (obs.x, obs.y))
    lower = _direction(obs.bearing_deg - error_deg)
    upper = _direction(obs.bearing_deg + error_deg)
    return _cross(lower, relative) >= -EPS and _cross(relative, upper) >= -EPS


def _line_intersection(p: Point, r: Point, q: Point, s: Point) -> Point | None:
    denominator = _cross(r, s)
    if abs(denominator) <= EPS:
        return None
    t = _cross(_sub(q, p), s) / denominator
    return (p[0] + t * r[0], p[1] + t * r[1])


def _deduplicate(points: list[Point]) -> list[Point]:
    unique: list[Point] = []
    for point in points:
        if not any(hypot(point[0] - old[0], point[1] - old[1]) <= EPS for old in unique):
            unique.append(point)
    return unique


def _convex_hull(points: list[Point]) -> list[Point]:
    """采用Andrew单调链重建凸包，去除边上的共线中间点。"""
    ordered = sorted(_deduplicate(points))
    if len(ordered) <= 1:
        return ordered

    def build_half(sequence: list[Point]) -> list[Point]:
        half: list[Point] = []
        for point in sequence:
            while len(half) >= 2 and _cross(_sub(half[-1], half[-2]), _sub(point, half[-1])) <= EPS:
                half.pop()
            half.append(point)
        return half

    return build_half(ordered)[:-1] + build_half(list(reversed(ordered)))[:-1]


def _has_common_forward_direction(observations: list[Observation], error_deg: float) -> bool:
    """判断交集是否存在非零无界延伸方向。

    公共方向必须属于每个观测角区间；枚举区间端点与中点进行检验，
    方向向量和叉积表示同时处理跨越0度与360度的情形。
    """
    candidates: list[float] = []
    for obs in observations:
        candidates.extend(
            [
                _normalise(obs.bearing_deg - error_deg),
                _normalise(obs.bearing_deg + error_deg),
                _normalise(obs.bearing_deg),
            ]
        )
    for angle in candidates:
        direction = _direction(angle)
        if all(
            _cross(_direction(obs.bearing_deg - error_deg), direction) >= -EPS
            and _cross(direction, _direction(obs.bearing_deg + error_deg)) >= -EPS
            for obs in observations
        ):
            return True
    return False


def _diameter_circles(vertices: list[Point]) -> tuple[float, tuple[DiameterCircle, ...]]:
    # 保留全部并列最远顶点对，逐一核验对应直径圆是否覆盖整个凸多边形。
    max_distance = -1.0
    endpoint_pairs: list[tuple[Point, Point]] = []
    for first, second in combinations(vertices, 2):
        distance = hypot(first[0] - second[0], first[1] - second[1])
        if distance > max_distance + EPS:
            max_distance, endpoint_pairs = distance, [(first, second)]
        elif abs(distance - max_distance) <= EPS:
            endpoint_pairs.append((first, second))

    circles: list[DiameterCircle] = []
    for first, second in endpoint_pairs:
        center = ((first[0] + second[0]) / 2, (first[1] + second[1]) / 2)
        radius = max_distance / 2
        covers = all(hypot(vertex[0] - center[0], vertex[1] - center[1]) <= radius + EPS for vertex in vertices)
        circles.append(DiameterCircle((first, second), center, radius, covers))
    return max_distance, tuple(circles)


def locate(observations: list[Observation], error_deg: float = 1.0) -> LocalizationResult:
    """计算角域交会多边形，并判断是否存在覆盖全部顶点的直径圆。

    第一问仅使用测向误差角域约束。加入1800米源域圆盘会引入圆弧边界，
    因而此处不将该圆盘加入题目要求的多边形交会模型。
    """
    if not observations:
        raise ValueError("at least one observation is required")
    if not 0 < error_deg < 90:
        raise ValueError("error_deg must be between 0 and 90 degrees")

    boundaries: list[tuple[Point, Point]] = []
    for obs in observations:
        origin = (obs.x, obs.y)
        boundaries.append((origin, _direction(obs.bearing_deg - error_deg)))
        boundaries.append((origin, _direction(obs.bearing_deg + error_deg)))

    # 角域顶点和边界交点组成候选集，随后以全部观测约束筛选真实交集顶点。
    candidates = [(obs.x, obs.y) for obs in observations]
    for (p, r), (q, s) in combinations(boundaries, 2):
        intersection = _line_intersection(p, r, q, s)
        if intersection is not None:
            candidates.append(intersection)

    feasible = [
        point
        for point in _deduplicate(candidates)
        if all(_inside_sector(point, obs, error_deg) for obs in observations)
    ]
    if not feasible:
        return LocalizationResult("empty", (), None, (), None)

    # 先检查无界延伸方向，再区分退化交集；有界非退化情形才计算直径圆。
    vertices = _convex_hull(feasible)
    if _has_common_forward_direction(observations, error_deg):
        return LocalizationResult("unbounded", tuple(vertices), None, (), None)
    if len(vertices) < 3:
        return LocalizationResult("degenerate", tuple(vertices), None, (), None)

    diameter, circles = _diameter_circles(vertices)
    return LocalizationResult("bounded", tuple(vertices), diameter, circles, any(c.covers_polygon for c in circles))
