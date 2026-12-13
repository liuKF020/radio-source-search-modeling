"""公开动作与观测的数据类型，以及用于规划的不可变频道状态。"""
from dataclasses import dataclass, field
from math import dist, isfinite
from typing import Any, Literal
import unicodedata

Point = tuple[float,float]
Status = Literal['unknown','active','cleared','absent','absent_by_count']


def identifier(value: str, limit: int) -> str:
    if not isinstance(value,str) or not 1<=len(value.encode('utf-8'))<=limit or any(
            unicodedata.category(ch) in ('Cc','Cf') for ch in value):
        raise ValueError('invalid protocol identifier')
    return value


@dataclass(frozen=True)
class Action:
    kind: Literal['enter','measure','clear','exit']
    position: Point | None = None
    channel: int | None = None

    def __post_init__(self):
        if self.kind not in ('enter','measure','clear','exit'):
            raise ValueError('unknown public action')
        if self.kind in ('enter','exit'):
            if self.position is not None or self.channel is not None:
                raise ValueError('enter/exit have no position or channel')
        else:
            if type(self.channel) is not int or not 1<=self.channel<=20:
                raise ValueError('channel must be an integer in 1..20')
            if self.position is None or len(self.position)!=2 or any(
                    isinstance(x,bool) or not isinstance(x,(int,float)) or not isfinite(x) or abs(x)>2_000_000
                    for x in self.position):
                raise ValueError('invalid action coordinates')


@dataclass(frozen=True)
class Observation:
    action: Action
    result: str
    evidence_id: str
    bearing_deg: float | None = None
    halfwidth_deg: float = 1.0051


@dataclass(frozen=True)
class Channel:
    status: Status = 'unknown'
    observations: tuple[Observation,...] = ()
    version: int = 0
    extra_measures: int = 0
    absence_proof: Any = None


@dataclass
class World:
    problem: int
    position: Point = (0.,0.)
    receiver_channel: int = 1
    virtual_time_s: float = 0.
    channels: dict[int,Channel] = field(default_factory=lambda:{c:Channel() for c in range(1,21)})
    pending_near: Action | None = None
    pending_request_id: str | None = None
    applied: dict[str,str] = field(default_factory=dict)
    state_version: int = 0
    entered: bool = False
    exited: bool = False
    fault: str | None = None
    deadline_s: float = float('inf')
    virtual_limit_s: float = 360000.
    movement_m: float = 0.
    measures: int = 0
    switches: int = 0
    clear_failures: int = 0
    clear_successes: int = 0

    @property
    def discovered(self):
        return {c for c,s in self.channels.items() if s.status in ('active','cleared')}

    @property
    def active(self):
        return {c for c,s in self.channels.items() if s.status=='active'}

    @property
    def unknown(self):
        return {c for c,s in self.channels.items() if s.status=='unknown'}

    @property
    def complete(self):
        return (self.entered and not self.exited and not self.fault and not self.pending_near
                and not self.pending_request_id and not self.active and 10<=len(self.discovered)<=16
                and (len(self.discovered)==16 or not self.unknown))


def action_cost(action: Action, position: Point, receiver: int, result: str) -> float:
    if action.kind in ('enter','exit'):
        return 0.
    movement = dist(position,action.position)/5
    return movement+(5+(action.channel!=receiver) if action.kind=='measure' else 5 if result=='success' else 3)
