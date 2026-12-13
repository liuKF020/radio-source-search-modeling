"""分别记录已完成观测和待执行检测任务，核验剩余搜索义务。

检测点使用六位小数坐标。每个通过核验的矩形均位于一组检测点的凸包内，
且这些检测点到矩形各角点的距离均不超过1000米。
该条件保证任意闭发射半平面内均有可接收检测点，无需概率性不存在判定。"""
import json
from pathlib import Path

class CoverageLedger:
    def __init__(self,certificate):
        from .certificate import verify
        self.base=json.loads(Path(certificate).read_text());verify(self.base)
        self.points=[list(q) for q in self.base['sites']]
        self.enabled=set(range(len(self.points)))
        self.rows=[list(row[:5])+[list(row[5])] for row in self.base['leaves']]
        self.epoch=0


    def obligations_valid(self,policy,pending):
        # 达到题设源数上限即可结束；否则，已执行点须留下每个未发现频段的阴性记录。
        if len(policy.found)==16:return True
        completed=self.enabled-set(pending)
        return all(completed.issubset(policy.negative[c]) for c in range(1,21) if c not in policy.found)

    def export(self):
        return dict(self.base,sites=self.points,leaves=self.rows,accepted_boxes=len(self.rows),
                    enabled_nodes=sorted(self.enabled),ledger_epoch=self.epoch)
