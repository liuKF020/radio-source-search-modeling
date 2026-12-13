"""Self-contained local evaluation of Q3 ablations and the final Q4 method."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import sys
sys.dont_write_bytecode = True
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'solvers'))
from simulator import LocalSimulator
import platform
import scipy
import shapely



import numpy as np
from shapely.geometry import Point
from radio_search.q3 import Q3_ABLATIONS, build_q3
from radio_search.q3_sensitivity import Q3_SENSITIVITY_LEVELS, build_q3_sensitivity
from radio_search.q4 import Q4_VARIANTS, build_q4


def run_case(problem, seed, variant, folder):
    oracle = LocalSimulator(seed, problem, 'uniform')
    case = {str(c): [g.tolist(), r, a, d] for c, (g, r, a, d) in sorted(oracle._truth.items())}
    fingerprint = hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()
    (folder / 'case.json').write_text(json.dumps(dict(
        problem=problem, seed=seed, case_fingerprint=fingerprint, sources=case), indent=2))
    actions = []
    near = None
    checks = 0

    def act(kind, q, c):
        nonlocal near
        if near is not None:
            assert kind == 'clear' and c == near[1] and np.array_equal(q, near[0])
            near = None
        ans = getattr(oracle, kind)(q, c)
        actions.append(dict(action=kind, q=list(q), channel=c, result=ans, t=oracle.t))
        if kind == 'measure' and ans[0] == 'near':
            near = (np.array(q), c)
        return ans

    def observer(policy, *args):
        nonlocal checks
        for c in oracle._alive:
            checks += 1
            assert policy.P[c].covers(Point(oracle._truth[c][0])), f'truth excluded: {c}'
            assert getattr(policy, 'radius_lower', {}).get(c, 1000.) <= oracle._truth[c][1] + 1e-5

    measure = lambda q, c: act('measure', q, c)
    clear = lambda q, c: act('clear', q, c)
    started = time.perf_counter()
    policy = ((build_q3(measure, clear, observer, ablation=variant)
               if variant in Q3_ABLATIONS else
               build_q3_sensitivity(measure, clear, observer, level=variant)) if problem == 3
              else build_q4(measure, clear, observer, variant=variant))
    policy.run()
    assert oracle.result()['complete'] and near is None
    if problem == 4:
        assert policy.ledger.obligations_valid(policy, policy.pending)
    return dict(oracle.result(), problem=problem, seed=seed, variant=variant, checks=checks,
                case_fingerprint=fingerprint, elapsed_s=time.perf_counter()-started), actions


def worker(task):
    problem, seed, variant, output = task
    folder = Path(output) / f'q{problem}_{seed}_{variant}'
    folder.mkdir()
    try:
        row, actions = run_case(problem, seed, variant, folder)
        (folder / 'actions.jsonl').write_text(''.join(json.dumps(a)+'\n' for a in actions))
        row['error'] = None
    except Exception as exc:
        import traceback
        (folder / 'traceback.txt').write_text(traceback.format_exc())
        row = dict(problem=problem, seed=seed, variant=variant, complete=False, error=repr(exc))
    (folder / 'summary.json').write_text(json.dumps(row, indent=2))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--problem', type=int, choices=(3, 4), required=True)
    parser.add_argument('--start', type=int, help='默认Q3为40000，Q4为60000')
    parser.add_argument('--count', type=int, default=200)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--variants', nargs='+', default=None,
                        help='Q3默认四组消融；Q4默认final，可指定all运行全部Q4参数与消融')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.start is None:
        args.start = 40000 if args.problem == 3 else 60000
    configurations = ({**Q3_ABLATIONS, **Q3_SENSITIVITY_LEVELS}
                      if args.problem == 3 else Q4_VARIANTS)
    if args.variants == ['all']:
        args.variants = list(configurations)
    elif args.variants is None:
        args.variants = list(Q3_ABLATIONS) if args.problem == 3 else ['final']
    if any(v not in configurations for v in args.variants):
        parser.error(f'Q{args.problem}可选方案：{", ".join(configurations)}')
    if args.count < 1 or args.workers < 1:
        parser.error('count和workers必须为正整数')
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / 'manifest.json').write_text(json.dumps(dict(
        problem=args.problem, start=args.start, count=args.count, variants=args.variants,
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
        shapely=shapely.__version__,
        configurations={v: asdict(configurations[v]) for v in args.variants},
        q3_configuration='official' if args.problem == 3 else None,
        q3_parameters=dict(scan_radius=50.,reuse_radius=40.,reuse_gain=.65,route_tries=6) if args.problem == 3 else None), indent=2, ensure_ascii=False))
    tasks = [(args.problem, seed, variant, str(args.output))
             for seed in range(args.start, args.start+args.count) for variant in args.variants]
    rows = []
    with (args.output / 'runs.jsonl').open('w') as stream, ProcessPoolExecutor(args.workers) as pool:
        for future in as_completed([pool.submit(worker, task) for task in tasks]):
            row = future.result(); rows.append(row)
            stream.write(json.dumps(row)+'\n'); stream.flush()
            if len(rows) % 12 == 0 or row['error']:
                print(f"{len(rows)}/{len(tasks)}, failures={sum(r['error'] is not None for r in rows)}", flush=True)
    summary = {}
    for variant in args.variants:
        group = sorted((r for r in rows if r['variant'] == variant), key=lambda r: r['seed'])
        complete = sum(r['complete'] for r in group)
        summary[variant] = dict(cases=len(group), complete=complete,
            mean_avg=float(np.mean([r['avg'] for r in group])) if complete==len(group) else None)
    result = dict(variants=summary)
    (args.output / 'summary.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2), flush=True)
    return 0 if all(r['error'] is None for r in rows) else 1


if __name__ == '__main__':
    raise SystemExit(main())
