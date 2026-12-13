"""Reproduce Q1 diameter-circle coverage under area-uniform station sampling."""
import argparse
import csv
import json
import math
from pathlib import Path
import random
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'solvers'))
from radio_locator.geometry import Observation, locate


def group(task):
    n, count, seed, output = task
    rng = random.Random(seed + n)
    totals = dict(bounded=0, unbounded=0, empty=0, degenerate=0, covered=0)
    path = Path(output) / f'n{n}_trials.csv'
    with path.open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['trial', 'status', 'vertex_count', 'diameter_m', 'covered'])
        for trial in range(count):
            observations = []
            for _ in range(n):
                radius = math.sqrt(rng.uniform(1000**2, 1500**2))
                angle = rng.uniform(0, 2 * math.pi)
                x, y = radius * math.cos(angle), radius * math.sin(angle)
                observations.append(Observation(x, y, math.degrees(math.atan2(-y, -x)) % 360))
            result = locate(observations)
            totals[result.status] += 1
            if result.status == 'bounded':
                totals['covered'] += int(result.diameter_circle_cover)
            writer.writerow([trial, result.status, len(result.vertices), result.diameter, result.diameter_circle_cover])
    assert totals['empty'] == totals['degenerate'] == 0, totals
    return dict(n=n, trials=count, seed=seed+n, **totals,
                coverage_percent=100 * totals['covered'] / totals['bounded'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=20000)
    parser.add_argument('--seed', type=int, default=20260913)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(group, [(n, args.count, args.seed, str(args.output)) for n in range(2, 9)]))
    report = dict(station_distribution='independent uniform area in annulus 1000..1500 m',
                  source=[0, 0], bearings='exact true bearing; no rounding or random observation error',
                  sector_halfwidth_deg=1, coverage='exists a diameter whose circle covers every polygon vertex',
                  denominator='bounded trials only', python=sys.version,
                  groups=rows)
    (args.output/'summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    with (args.output/'summary.csv').open('w', newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps(rows, indent=2), flush=True)

if __name__ == '__main__':
    main()
