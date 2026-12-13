"""第四问正式采用的定向源搜索策略。"""
from pathlib import Path
from dataclasses import dataclass, replace
import json
import numpy as np

from .core import open_route
from .coverage import CoverageLedger
from .outer_route import choose_outer_route
from .routing import ordered_improve
from .strategy import StrategySettings, DirectionalSearchBase

DATA_DIR = Path(__file__).resolve().parents[2] / "certificates/q4"


@dataclass(frozen=True)
class Q4Parameters:
    pair_step: float = 150.0
    ready_radius: float = 200.0
    pair_trigger_radius: float = 50.0
    outer_reorder: bool = True


FINAL_Q4 = Q4Parameters()
Q4_VARIANTS = {
    "final": FINAL_Q4,
    "pair125": replace(FINAL_Q4, pair_step=125.0),
    "pair175": replace(FINAL_Q4, pair_step=175.0),
    "ready160": replace(FINAL_Q4, ready_radius=160.0),
    "ready240": replace(FINAL_Q4, ready_radius=240.0),
    "trigger40": replace(FINAL_Q4, pair_trigger_radius=40.0),
    "trigger60": replace(FINAL_Q4, pair_trigger_radius=60.0),
    "no_outer_reorder": replace(FINAL_Q4, outer_reorder=False),
    "pair_ready": replace(FINAL_Q4, pair_step=125.0, ready_radius=240.0),
    "pair_ready_trigger": replace(FINAL_Q4, pair_step=125.0, ready_radius=240.0,
                                  pair_trigger_radius=40.0),
}


class DirectionalSearchPolicy(DirectionalSearchBase):
    """在固定点位覆盖保证下执行搜索，并依据反馈调整外圈访问次序。"""
    def __init__(self, measure, clear, sites, observer=None, *, parameters=FINAL_Q4):
        self.parameters = parameters
        self.pair_trigger_radius = parameters.pair_trigger_radius
        settings = StrategySettings(belief=True, pair="next", pair_step=parameters.pair_step,
                                    ready=parameters.ready_radius)
        super().__init__(measure, clear, sites, settings, observer)
        self.ledger = CoverageLedger(DATA_DIR / "q4_coverage_certificate.json")
        if not np.array_equal(self.sites, np.asarray(self.ledger.points)):
            raise ValueError("scan coordinates differ from coverage certificate")
        self.phase_cache, self.phase_events = {}, []
        self.coverage_metrics = {"scans": 0}

    def route_for(self, pending):
        tasks = [("scan", i) for i in sorted(pending)]
        coords = [self.sites[i] for i in sorted(pending)]
        for channel in sorted(self.active):
            point, radius = self.target_rep(channel)
            if pending and radius > self.ready_radius:
                continue
            tasks.append(("clear", channel)); coords.append(point)
        if not tasks:
            return tasks, coords, []
        scan_order = [i for i in self.fixed_order if i in pending]
        scan_tasks = [tasks.index(("scan", i)) for i in scan_order]
        clear_tasks = [i for i, task in enumerate(tasks) if task[0] == "clear"]
        plans = [{"entry": np.asarray(point), "exit": np.asarray(point),
                  "cost": 5.0 if task[0] == "clear" else 0.0}
                 for task, point in zip(tasks, coords)]
        if self.parameters.outer_reorder and pending and all(9 <= i <= 20 for i in pending):
            # 仅在剩余检测点全部位于外圈时启动重排，内圈阶段沿用原先序。
            order = choose_outer_route(self, tasks, coords, plans, scan_tasks)
        else:
            order = ordered_improve(self.pos, coords, scan_tasks, clear_tasks)
        return tasks, coords, order

    def task_route(self):
        return self.route_for(self.pending)

    def scan_site(self, site):
        super().scan_site(site)
        self.coverage_metrics["scans"] += 1
        if not self.ledger.obligations_valid(self, self.pending):
            raise RuntimeError("scan failed to discharge certified duties")

    def run(self):
        ids = sorted(self.pending)
        route = open_route(self.pos, [self.sites[i] for i in ids], tries=4)
        self.fixed_order = [ids[j] for j in route]
        self.scan_site(0)
        for _ in range(1500):
            # 达到16个已发现频道即可由题设数量上界结束未知源搜索。
            if len(self.found) == 16:
                self.pending.clear()
            if not (self.pending or self.active): break
            tasks, coords, order = self.task_route()
            if not order: raise RuntimeError("live duties without route")
            kind, item = tasks[order[0]]
            self.next_anchor = coords[order[1]] if len(order) > 1 else None
            self.scan_site(item) if kind == "scan" else self.service(item)
        else:
            raise RuntimeError("scheduler budget exhausted")
        if self.active or self.pending: raise RuntimeError("unfinished duties")
        if not 10 <= len(self.found) <= 16: raise RuntimeError("source count inconsistent")
        if len(self.found) < 16 and not self.ledger.obligations_valid(self, set()):
            # 未达到数量上界时，必须以已实际完成的扫描覆盖证明搜索结束。
            raise RuntimeError("absence certificate has unexecuted observations")


def build_q4(measure, clear, observer=None, *, variant="final"):
    sites_doc = json.loads((DATA_DIR / "q4_scan_sites.json").read_text())
    sites = [[site["x"], site["y"]] for site in sites_doc["sites"]]
    # 覆盖管理器核验保证数据，策略构造函数再逐点比对实际检测坐标。
    return DirectionalSearchPolicy(measure, clear, sites, observer, parameters=Q4_VARIANTS[variant])
