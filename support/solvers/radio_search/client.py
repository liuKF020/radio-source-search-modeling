"""正式模拟器的串行HTTP接口，仅使用公开响应，不读取隐藏状态。"""
from __future__ import annotations
import argparse
import csv
from http.client import HTTPException
import json
import hashlib
import math
import platform
import re
import socket
import sys
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = Path(__file__).resolve().parent


class ClientError(RuntimeError):
    pass


class UncertainAction(ClientError):
    """上一动作可能已经执行；结果未确认前禁止发送不同动作。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SessionOutputs:
    """按追加方式保存一次正式测试的请求、动作与策略状态。"""
    action_columns = ('run_id', 'experiment_name', 'run_label', 'strategy_id',
                      'action_index', 'path', 'request_id', 'channel', 'x_m', 'y_m',
                      'from_x_m', 'from_y_m', 'move_distance_m', 'move_time_s',
                      'receiver_before', 'receiver_after', 'channel_switch_s',
                      'virtual_time_before_s', 'virtual_time_after_s', 'virtual_increment_s',
                      'http_status', 'accepted', 'real_timestamp_ms', 'measure_result', 'svd_deg', 'clear_result')

    def __init__(self, output_dir, stem, configuration):
        self.directory = output_dir / stem
        self.directory.mkdir(parents=True, exist_ok=False)
        self.raw_path = self.directory / 'raw_events.jsonl'
        self.actions_path = self.directory / 'actions.csv'
        self.states_path = self.directory / 'policy_states.jsonl'
        self.raw = self.raw_path.open('x', encoding='utf-8')
        self.states = self.states_path.open('x', encoding='utf-8')
        self.actions = self.actions_path.open('x', newline='', encoding='utf-8')
        self.writer = csv.DictWriter(self.actions, fieldnames=self.action_columns)
        self.writer.writeheader()
        self.action_index = 0
        self.policy_state_index = 0
        self.identifiers = {key: configuration[key] for key in
                            ('run_id', 'experiment_name', 'run_label', 'strategy_id')}
        metadata = dict(schema_version=1, created_unix_s=time.time(),
                        python=sys.version, platform=platform.platform(), **configuration,
                        source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                                       for p in sorted(SOURCE_DIR.glob('*.py'))},
                        files=dict(raw_events='raw_events.jsonl', actions='actions.csv',
                                   policy_states='policy_states.jsonl', summary='summary.json'))
        (self.directory / 'metadata.json').write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')

    def raw_event(self, **event):
        self.raw.write(json.dumps(dict(self.identifiers, wall_time_unix_s=time.time(), **event), ensure_ascii=False) + '\n')
        self.raw.flush()

    def action(self, **row):
        self.action_index += 1
        row.update(self.identifiers)
        row['action_index'] = self.action_index
        self.writer.writerow({key: row.get(key) for key in self.action_columns})
        self.actions.flush()

    def policy_state(self, policy, action, q, channel, result):
        self.policy_state_index += 1
        region = policy.P[channel]
        if region.is_empty:
            representative = None
            bounds = None
            geometry_wkt = 'GEOMETRYCOLLECTION EMPTY'
        else:
            center, radius = policy.target_rep(channel)
            representative = dict(x_m=float(center[0]), y_m=float(center[1]), enclosing_radius_m=float(radius))
            bounds = [float(v) for v in region.bounds]
            geometry_wkt = region.wkt
        state = dict(self.identifiers, policy_state_index=self.policy_state_index, action_index=self.action_index,
                     action=action, channel=int(channel),
                     position=dict(x_m=float(q[0]), y_m=float(q[1])), result=result,
                     policy_position=dict(x_m=float(policy.pos[0]), y_m=float(policy.pos[1])),
                     receiver_channel=int(policy.receiver), found_channels=sorted(policy.found),
                     active_channels=sorted(policy.active), cleared_channels=sorted(policy.cleared),
                     pending_site_indices=sorted(policy.pending), observation_count=int(policy.obs[channel]),
                     positive_observation_positions_m=[[float(v) for v in p] for p in policy.posobs[channel]],
                     negative_observation_positions_m=[[float(v) for v in p] for p in policy.negobs[channel]],
                     negative_fixed_site_indices=sorted(policy.negative[channel]),
                     feasible_region_area_m2=float(region.area), feasible_region_bounds_m=bounds,
                     feasible_region_wkt=geometry_wkt, representative=representative)
        state['directional_metrics']=getattr(policy,'metrics',None)
        self.states.write(json.dumps(state, ensure_ascii=False) + '\n')
        self.states.flush()

    def write_json(self, filename, content):
        if isinstance(content, dict):
            content = dict(self.identifiers, **content)
        (self.directory / filename).write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding='utf-8')

    def close(self):
        for handle in (self.raw, self.actions, self.states):
            handle.close()


def safe_label(value, option):
    value = value.strip()
    if not value or len(value) > 64 or not re.fullmatch(r'[A-Za-z0-9_-]+', value):
        raise ValueError(f'{option} 只能包含1至64个字母、数字、下划线或连字符')
    return value


class Client:
    def __init__(self, url, robot_id, recorder, timeout=5., retries=2, reserve=10., max_actions=6000):
        self.url = url.rstrip('/')
        self.robot_id = robot_id
        self.recorder = recorder
        self.timeout, self.retries, self.reserve = timeout, retries, reserve
        self.max_actions = max_actions
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.deadline = None
        self.entered = False
        self.uncertain = False
        self.virtual_time = 0.
        self.max_virtual = 360000.
        self.position = (0., 0.)
        self.receiver = 1
        self.actions = 0
        self.cleared = set()

    def record(self, **event):
        self.recorder.raw_event(**event)

    def post(self, path, extra=None):
        if self.uncertain:
            raise UncertainAction('上一动作结果不确定，禁止发送新动作')
        payload = dict(arena_id='default', robot_id=self.robot_id, request_id=uuid.uuid4().hex)
        payload.update(extra or {})
        data = json.dumps(payload, allow_nan=False).encode('utf-8')
        # 每个新动作生成唯一编号；同一动作重试复用序列化内容，避免重复执行。
        # 从发送enter之前计时，避免将响应延迟额外计入可用现实时间。
        started = time.monotonic()
        for attempt in range(self.retries + 1):
            available = self.timeout
            if self.deadline is not None:
                available = min(available, self.deadline - time.monotonic() - (0 if path == '/exit' else self.reserve))
            if available <= 0:
                if attempt:
                    self.uncertain = True
                    raise UncertainAction('重试期间达到时间预算，上一动作可能已执行')
                raise ClientError('达到现实时间预算')
            attempt_started = time.monotonic()
            self.record(event='request', path=path, payload=payload, attempt=attempt,
                        timeout_s=available)
            try:
                request = Request(self.url + path, data=data, headers={'Content-Type': 'application/json'}, method='POST')
                try:
                    with self.opener.open(request, timeout=available) as response:
                        status, raw = response.status, response.read()
                except HTTPError as exc:
                    status, raw = exc.code, exc.read()
                raw_text = raw.decode('utf-8', errors='replace')
                try:
                    body = json.loads(raw_text)
                except json.JSONDecodeError:
                    self.record(event='malformed_response', path=path, request_id=payload['request_id'],
                                status=status, body_text=raw_text,
                                elapsed_s=time.monotonic()-attempt_started)
                    raise
                self.record(event='response', path=path, request_id=payload['request_id'], status=status,
                            body=body, elapsed_s=time.monotonic()-attempt_started)
                if status != 200 or body.get('accepted') is not True:
                    # 重试失败不能证明先前超时请求未执行，因此保留结果不确定状态。
                    if attempt or status >= 500 or status == 409:
                        self.uncertain = True
                        raise UncertainAction(f'{path}: HTTP {status}, accepted={body.get("accepted")}')
                    raise ClientError(f'{path}: HTTP {status}, accepted={body.get("accepted")}')
                virtual_before = self.virtual_time
                vt = float(body['virtual_time_s'])
                if not math.isfinite(vt) or vt < self.virtual_time:
                    raise ValueError('invalid virtual clock')
                self.virtual_time = vt
                # 计费时钟以模拟器返回值为准，本地耗时仅用于检查现实时间截止。
                if path == '/enter':
                    remaining = float(body['remaining_real_duration_s'])
                    self.max_virtual = float(body['max_virtual_duration_s'])
                    if not math.isfinite(remaining) or remaining <= 0 or not math.isfinite(self.max_virtual) or self.max_virtual <= 0:
                        raise ValueError('invalid enter budget')
                    self.deadline = started + remaining
                    self.entered = True
                if path == '/exit' and body.get('exit_reason') != 'user_exit':
                    raise ValueError('invalid exit response')
                self.last_request_id = payload['request_id']
                self.last_http_status = status
                self.last_body = body
                if path in ('/enter', '/exit'):
                    self.recorder.action(path=path, request_id=payload['request_id'], channel=None,
                                         x_m=None, y_m=None, from_x_m=self.position[0], from_y_m=self.position[1],
                                         move_distance_m=0, move_time_s=0, receiver_before=self.receiver,
                                         receiver_after=self.receiver, channel_switch_s=0,
                                         virtual_time_before_s=virtual_before, virtual_time_after_s=self.virtual_time,
                                         virtual_increment_s=self.virtual_time-virtual_before, http_status=status,
                                         accepted=True, real_timestamp_ms=body.get('real_timestamp_ms'), measure_result=None,
                                         svd_deg=None, clear_result=None)
                return body
            except KeyboardInterrupt:
                self.uncertain = True
                raise
            except (URLError, TimeoutError, socket.timeout, ConnectionError, OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError) as exc:
                self.record(event='transport_or_protocol_error', path=path, error=repr(exc), attempt=attempt)
                if attempt == self.retries:
                    self.uncertain = True
                    raise UncertainAction(f'{path}: 重试耗尽；动作结果未知') from exc
                # 重试始终复用同一请求内容和请求编号，中间不插入其他动作。
        raise AssertionError('unreachable')

    def action(self, path, q, channel):
        x, y = map(float, q)
        channel = int(channel)
        if not all(math.isfinite(v) and abs(v) <= 2000000 for v in (x, y)) or not 1 <= channel <= 20:
            raise ClientError('非法坐标或频道')
        previous_position = self.position
        previous_receiver = self.receiver
        previous_virtual_time = self.virtual_time
        distance = math.dist(previous_position, (x, y))
        move_time = distance / 5
        switch_time = 1 if path == '/measure' and channel != previous_receiver else 0
        cost = move_time + 5 + switch_time
        if self.actions >= self.max_actions or self.virtual_time + cost >= self.max_virtual:
            raise ClientError('达到动作或虚拟时间预算')
        body = self.post(path, dict(position=dict(x=x, y=y), channel=channel))
        # 仅在请求被接纳后更新位置与动作计数，并将公开响应转换为策略所需格式。
        self.actions += 1
        self.position = (x, y)
        if path == '/measure':
            self.receiver = channel
            result = body.get('measure_result')
            angle = body.get('svd_deg')
            if result not in ('near', 'no_signal', 'direction') or (result == 'direction' and
                    (not isinstance(angle, (int, float)) or isinstance(angle, bool) or not math.isfinite(angle) or not 0 <= angle < 360)):
                self.uncertain = True
                raise UncertainAction('检测响应格式错误')
            self.recorder.action(path=path, request_id=self.last_request_id, channel=channel,
                                 x_m=x, y_m=y, from_x_m=previous_position[0], from_y_m=previous_position[1],
                                 move_distance_m=distance, move_time_s=move_time,
                                 receiver_before=previous_receiver, receiver_after=self.receiver,
                                 channel_switch_s=switch_time, virtual_time_before_s=previous_virtual_time,
                                 virtual_time_after_s=self.virtual_time,
                                 virtual_increment_s=self.virtual_time-previous_virtual_time,
                                 http_status=self.last_http_status, accepted=True,
                                 real_timestamp_ms=self.last_body.get('real_timestamp_ms'),
                                 measure_result=result, svd_deg=angle, clear_result=None)
            return result, angle if result == 'direction' else None
        result = body.get('clear_result')
        if result not in ('success', 'no_target_in_range'):
            self.uncertain = True
            raise UncertainAction('清除响应格式错误')
        if result == 'success':
            self.cleared.add(channel)
            print(f'已清除 {len(self.cleared)} 个；频道 {channel}；虚拟时间 {self.virtual_time:.2f} 秒', flush=True)
        self.recorder.action(path=path, request_id=self.last_request_id, channel=channel,
                             x_m=x, y_m=y, from_x_m=previous_position[0], from_y_m=previous_position[1],
                             move_distance_m=distance, move_time_s=move_time,
                             receiver_before=previous_receiver, receiver_after=self.receiver,
                             channel_switch_s=0, virtual_time_before_s=previous_virtual_time,
                             virtual_time_after_s=self.virtual_time,
                             virtual_increment_s=self.virtual_time-previous_virtual_time,
                             http_status=self.last_http_status, accepted=True,
                             real_timestamp_ms=self.last_body.get('real_timestamp_ms'),
                             measure_result=None, svd_deg=None, clear_result=result)
        return result

    def measure(self, q, channel):
        return self.action('/measure', q, channel)

    def clear(self, q, channel):
        return self.action('/clear', q, channel)


def make_policy(problem, client, recorder=None, *, q3_ablation="final", q4_variant="final"):
    # 策略仅接收measure和clear回调，决策代码与HTTP通信实现解耦。
    observer = recorder.policy_state if recorder else None
    if problem == 3:
        from .q3 import build_q3
        policy = build_q3(client.measure, client.clear, observer, ablation=q3_ablation)
        layout, mode = "center_plus_six_1150", f"q3_{q3_ablation}"
    else:
        from .q4 import build_q4
        policy = build_q4(client.measure, client.clear, observer, variant=q4_variant)
        layout, mode = "certified_21_sites", f"q4_{q4_variant}"
    if recorder is not None:
        if problem == 3:
            recorder.write_json('q3_parameters.json', dict(configuration='official',
                scan_radius=50., reuse_radius=40., reuse_gain=.65, route_tries=6))
        if problem == 4:
            recorder.write_json('q4_parameters.json', __import__('dataclasses').asdict(policy.parameters))
        recorder.write_json('policy_initial_state.json', dict(
            problem=problem, layout=layout, mode=mode, ready_radius_m=policy.ready_radius,
            fixed_sites_m=[[float(x), float(y)] for x, y in policy.sites],
            scan_radius_m=policy.scan_radius,
            policy_class=type(policy).__name__,
            strategy_settings=__import__('dataclasses').asdict(policy.search)))
    return policy


def main(argv=None):
    from .q3 import Q3_ABLATIONS
    from .q4 import Q4_VARIANTS
    parser = argparse.ArgumentParser(description='B题官方模拟器客户端（先在模拟器中启动对应问题的演练）')
    parser.add_argument('--problem', type=int, choices=(3, 4), required=True)
    parser.add_argument('--q3-ablation', choices=Q3_ABLATIONS, default='final',
                        help='Q3消融：final完整方法，no_pair去沿途补测，no_deform去形变，no_pair_no_deform两项皆去')
    parser.add_argument('--q4-variant', choices=Q4_VARIANTS, default='final',
                        help='Q4固定21点的参数候选或外圈重排消融，默认完整方法')
    parser.add_argument('--robot-id', required=True, help='当前登录模拟器的参赛队号')
    parser.add_argument('--base-url', default='http://127.0.0.1:2026')
    parser.add_argument('--experiment-name', default='official',
                        help='实验组名称，例如 official；写入目录名及所有输出记录')
    parser.add_argument('--run-label', default='trial',
                        help='同策略重复实验标签，例如 trial01；写入目录名及所有输出记录')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'outputs',
                        help='每局结果包的父目录；将新建一个带时间和随机标识的子目录')
    parser.add_argument('--log-dir', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--timeout', type=float, default=5.)
    parser.add_argument('--retries', type=int, default=2)
    args = parser.parse_args(argv)
    if args.problem != 3 and args.q3_ablation != 'final':
        parser.error('--q3-ablation 仅适用于第三问')
    if args.problem != 4 and args.q4_variant != 'final':
        parser.error('--q4-variant 仅适用于第四问')
    if not math.isfinite(args.timeout) or args.timeout <= 0 or args.retries < 0:
        parser.error('timeout 必须为正有限数，retries 必须非负')
    if not args.robot_id.strip() or args.robot_id.startswith('<'):
        parser.error('请填入真实参赛队号')
    try:
        experiment_name = safe_label(args.experiment_name, '--experiment-name')
        run_label = safe_label(args.run_label, '--run-label')
    except ValueError as exc:
        parser.error(str(exc))
    strategy_id = f'q3_{args.q3_ablation}' if args.problem == 3 else f'q4_{args.q4_variant}'
    output_dir = args.log_dir if args.log_dir is not None else args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    run_id = f'{experiment_name}_{strategy_id}_{run_label}_{time.strftime("%Y%m%d_%H%M%S")}_{uuid.uuid4().hex[:8]}'
    outputs = SessionOutputs(output_dir, run_id, dict(
        run_id=run_id, experiment_name=experiment_name, run_label=run_label,
        strategy_id=strategy_id, problem=args.problem, robot_id=args.robot_id,
        base_url=args.base_url, timeout_s=args.timeout, retries=args.retries))
    print(f'结果包：{outputs.directory}', flush=True)
    success, error, exit_error = False, None, None
    client = Client(args.base_url, args.robot_id, outputs, args.timeout, args.retries)
    try:
        # 几何布局和策略准备在进入正式计时会话之前完成。
        policy = make_policy(args.problem, client, outputs, q3_ablation=args.q3_ablation,
                             q4_variant=args.q4_variant)
        client.record(event='configuration', problem=args.problem, mode=policy.mode,
                      strategy_settings=__import__('dataclasses').asdict(policy.search),
                      policy_class=type(policy).__name__)
        client.post('/enter')
        print('已进入测试，开始自动搜索。', flush=True)
        policy.run()
        success = True
    except (Exception, KeyboardInterrupt) as exc:
        error = repr(exc)
        print(f'未确认完成：{error}', flush=True)
        client.record(event='failure', error=error)
    finally:
        if client.entered and not client.uncertain and time.monotonic() < client.deadline:
            try:
                client.post('/exit')
            except (Exception, KeyboardInterrupt) as exc:
                exit_error = repr(exc)
        else:
            exit_error = '未进入、接口状态不确定或已到截止时间，未发送 /exit'
        if 'policy' in locals() and hasattr(policy, 'metrics'):
            outputs.write_json('policy_diagnostics.json', dict(metrics=policy.metrics,
                geometry_fallback_events=getattr(policy,'geometry_fallback_events',[]),
                radius_lower_bounds_m=getattr(policy, 'radius_lower', {})))
        if 'policy' in locals() and hasattr(policy,'search_metrics'):
            outputs.write_json('strategy_diagnostics.json',dict(metrics=policy.search_metrics,
                config=__import__('dataclasses').asdict(policy.search)))
        if 'policy' in locals() and hasattr(policy,'ledger'):
            outputs.write_json('q4_diagnostics.json',dict(metrics=policy.coverage_metrics,
                phase_events=policy.phase_events))
            outputs.write_json('final_coverage_certificate.json',policy.ledger.export())
        summary = dict(problem=args.problem, strategy_id=strategy_id,
                       strategy_completed=success, exit_confirmed=exit_error is None,
                       cleared_count=len(client.cleared), cleared_channels=sorted(client.cleared),
                       virtual_time_s=client.virtual_time,
                       average_time_s=client.virtual_time / len(client.cleared) if client.cleared else None,
                       action_count=client.actions, error=error, exit_error=exit_error,
                       action_result_uncertain=client.uncertain)
        outputs.write_json('summary.json', summary)
        outputs.close()
        print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
        print(f'汇总：{outputs.directory / "summary.json"}', flush=True)
    return 0 if success and exit_error is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
