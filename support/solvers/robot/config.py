"""不可变的物理规则与可配置的路径规划参数。"""
from dataclasses import asdict, dataclass, field, fields
import json
from pathlib import Path


@dataclass(frozen=True)
class Physics:
    domain_radius_m: float = 1800.
    speed_mps: float = 5.
    receive_min_m: float = 1000.
    receive_max_m: float = 1500.
    near_radius_m: float = 5.
    clear_radius_m: float = 20.
    source_min: int = 10
    source_max: int = 16
    channels: int = 20


PHYSICS = Physics()


@dataclass(frozen=True)
class ProtocolConfig:
    base_url: str = 'http://127.0.0.1:2026'
    robot_id: str = 'TEAM_ID'
    timeout_s: float = 5.
    retry_limit: int = 3
    retry_backoff_s: float = .1
    exit_reserve_s: float = 5.
    reconciliation_tolerance_s: float = 2e-5


@dataclass(frozen=True)
class SafetyConfig:
    bearing_halfwidth_deg: float = 1.0051
    cert_receive_radius_m: float = 999.99
    guaranteed_clear_radius_m: float = 19.99
    cell_side_m: float = 20.
    proof_budget_s: float = .1
    proof_max_fragments: int = 3000
    no_progress_limit: int = 8


@dataclass(frozen=True)
class PlanningConfig:
    particles_per_target: int = 256
    representative_scenarios: int = 24
    lookahead_depth: int = 2
    beam_width: int = 6
    max_candidates: int = 16
    route_prefix_segments: int = 2
    candidate_spacing_m: float = 150.
    normal_budget_s: float = .25
    route_budget_s: float = 1.
    rotation_step_deg: float = 5.
    hysteresis_m: float = 10.
    max_extra_measures: int = 8
    working_prior: str = 'area'


@dataclass(frozen=True)
class Features:
    joint_route: bool = True
    along_route_clear: bool = True
    early_measure: bool = True
    feedback_lookahead: bool = True
    optimize_service_position: bool = True
    dynamic_coverage: bool = False
    pair_insertion: bool = False


@dataclass(frozen=True)
class Config:
    problem: int = 3
    protocol: ProtocolConfig = field(default_factory=ProtocolConfig)
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    planning: PlanningConfig = field(default_factory=PlanningConfig)
    features: Features = field(default_factory=Features)

    def validate(self):
        from math import isfinite, sqrt
        from urllib.parse import urlparse
        if self.problem not in (3,4):
            raise ValueError('problem must be 3 or 4')
        url = urlparse(self.protocol.base_url)
        if url.scheme!='http' or url.hostname not in ('127.0.0.1','localhost','::1') or url.path not in ('','/') or url.query:
            raise ValueError('official endpoint must be a loopback HTTP base URL')
        for group in (self.protocol,self.safety,self.planning):
            for item in fields(group):
                value = getattr(group,item.name)
                if isinstance(value,(int,float)) and (not isfinite(value) or value<0):
                    raise ValueError(f'invalid nonnegative setting {item.name}')
        if not 1.005<=self.safety.bearing_halfwidth_deg<90:
            raise ValueError('bearing bound must include rounding')
        if not 0<self.safety.cert_receive_radius_m<1000 or not 0<self.safety.guaranteed_clear_radius_m<20:
            raise ValueError('proof radii must be strictly inside physical radii')
        if not 0<self.safety.cell_side_m<=20:
            raise ValueError('cell_side_m must be in (0,20]')
        if self.safety.cell_side_m/sqrt(2)>self.safety.guaranteed_clear_radius_m:
            raise ValueError('configured leaf cells must fit inside a guaranteed clear disk')
        if self.planning.lookahead_depth not in (1,2,3) or self.planning.working_prior not in ('area','edge'):
            raise ValueError('unsupported lookahead depth or working prior')
        for name in ('particles_per_target','representative_scenarios','beam_width','max_candidates','route_prefix_segments'):
            if getattr(self.planning,name)<1:
                raise ValueError(f'{name} must be positive')
        if min(self.protocol.timeout_s,self.planning.candidate_spacing_m,self.planning.rotation_step_deg)<=0:
            raise ValueError('timeout and spatial increments must be positive')

    def to_dict(self):
        return dict(asdict(self),physics_read_only=asdict(PHYSICS))


def load_config(path: Path | None, problem: int | None = None) -> Config:
    data = json.loads(path.read_text(encoding='utf-8')) if path else {}
    allowed = {'problem','protocol','safety','planning','features','physics_read_only'}
    if set(data)-allowed:
        raise ValueError(f'unknown config sections: {set(data)-allowed}')
    if 'physics_read_only' in data and data['physics_read_only']!=asdict(PHYSICS):
        raise ValueError('physical constants are not tuning parameters')
    config = Config(problem if problem is not None else data.get('problem',3),
                    ProtocolConfig(**data.get('protocol',{})),SafetyConfig(**data.get('safety',{})),
                    PlanningConfig(**data.get('planning',{})),Features(**data.get('features',{})))
    config.validate()
    return config
