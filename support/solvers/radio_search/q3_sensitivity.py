"""仅供本地评测使用的第三问单因素参数敏感性方案。"""
from dataclasses import dataclass
import numpy as np
from shapely.geometry import Point
from shapely.ops import unary_union

from .core import open_route
from .q3 import FINAL_Q3
from .strategy import OmnidirectionalSearchPolicy


@dataclass(frozen=True)
class Q3SensitivityParameters:
    scan_radius: float = 50.0
    reuse_radius: float = 40.0
    reuse_gain: float = 0.65
    route_tries: int = 6


FORMAL_Q3_PARAMETERS = Q3SensitivityParameters()
Q3_SENSITIVITY_LEVELS = {
    "formal": FORMAL_Q3_PARAMETERS,
    "scan40": Q3SensitivityParameters(scan_radius=40.0),
    "scan60": Q3SensitivityParameters(scan_radius=60.0),
    "reuse30": Q3SensitivityParameters(reuse_radius=30.0),
    "reuse50": Q3SensitivityParameters(reuse_radius=50.0),
    "gain55": Q3SensitivityParameters(reuse_gain=0.55),
    "gain75": Q3SensitivityParameters(reuse_gain=0.75),
    "tries3": Q3SensitivityParameters(route_tries=3),
    "tries9": Q3SensitivityParameters(route_tries=9),
}


class Q3SensitivityPolicy(OmnidirectionalSearchPolicy):
    def __init__(self, measure, clear, observer=None, *, parameters=FORMAL_Q3_PARAMETERS):
        self.parameters = parameters
        super().__init__(measure, clear, FINAL_Q3, observer)
        self.scan_radius = parameters.scan_radius

    def scan_site(self, site):
        self.planning_due = True
        q = self.sites[site]
        heard = []
        unknown = [c for c in range(1, 21) if c not in self.found and not self.P[c].is_empty]
        active = [c for c in sorted(self.active)
                  if self.target_rep(c)[1] > self.parameters.scan_radius]
        for channel in sorted(unknown + active, key=lambda c: c != self.receiver):
            if channel not in self.found and len(self.found) == 16:
                continue
            if self.P[channel].distance(Point(q)) > 1500.000001:
                continue
            if self.measure(q, channel, site=site) == "direction":
                heard.append(channel)
        self.fullscan_positions.append(q.copy())
        self.pending.discard(site)
        if self.search.scan_pair and self.pending:
            todo = [c for c in heard if c in self.active and self.target_rep(c)[1] > 75]
            if todo:
                _, coords, order = self.task_route()
                if order:
                    vector = coords[order[0]] - q
                    distance = np.linalg.norm(vector)
                    if distance > 100:
                        auxiliary = q + vector / distance * min(self.search.pair_step, 0.5 * distance)
                        for channel in todo:
                            if channel in self.active:
                                self.measure(auxiliary, channel)

    def task_route(self):
        tasks, coords = [], []
        for site in sorted(self.pending):
            tasks.append(("scan", site)); coords.append(self.sites[site])
        for channel in sorted(self.active):
            point, radius = self.target_rep(channel)
            if not self.pending or radius <= self.ready_radius:
                tasks.append(("clear", channel)); coords.append(point)
        if not tasks:
            return tasks, coords, []
        order = open_route(self.pos, coords, tries=self.parameters.route_tries, relocate=True)
        return tasks, coords, order

    def post_clear(self):
        q = self.pos.copy()
        for channel in sorted(self.active):
            center, radius = self.target_rep(channel)
            distance = np.linalg.norm(center - q)
            if radius <= self.parameters.reuse_radius or distance > 1200 or distance < 1e-7:
                continue
            vertices = np.asarray(self.P[channel].convex_hull.exterior.coords)[:-1]
            covariance = (vertices - center).T @ (vertices - center)
            _, vectors = np.linalg.eigh(covariance)
            axis = vectors[:, -1]
            sightline = (center - q) / distance
            sine = abs(axis[0] * sightline[1] - axis[1] * sightline[0])
            predicted = distance * np.tan(np.radians(1.0051)) / max(sine, 0.001)
            if predicted < self.parameters.reuse_gain * radius:
                self.measure(q, channel)
        unknown = [c for c in range(1, 21) if c not in self.found]
        if len(self.found) == 16:
            self.pending.clear()
        elif unknown:
            for site in self.fixed_order:
                if site not in self.pending:
                    continue
                coverage = unary_union([self.site_disks[k] for k in self.pending if k != site])
                if unary_union([self.P[c] for c in unknown]).difference(coverage).is_empty:
                    self.pending.discard(site)


def build_q3_sensitivity(measure, clear, observer=None, *, level="formal"):
    return Q3SensitivityPolicy(measure, clear, observer,
                               parameters=Q3_SENSITIVITY_LEVELS[level])
