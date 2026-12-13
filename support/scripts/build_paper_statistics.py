"""Verify and summarize complete archived cases, without running policies."""
from pathlib import Path
import csv
import json
import statistics
import numpy as np

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / 'data'

def read(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s.strip()]

def selected(rows, label):
    rows = sorted((r for r in rows if r['label'] == label), key=lambda r: r['seed'])
    assert rows and len({r['seed'] for r in rows}) == len(rows)
    for r in rows:
        assert r['complete'] and r['K'] == r['N'] and not r.get('error')
        assert abs(r['T'] / r['K'] - r['avg']) < 1e-8
        predicted = r['L']/5 + r['S'] + 5*r['M'] + 3*r['F'] + 5*r['K']
        assert abs(predicted-r['T']) < 1e-6
    return rows

def compare(rows, reference, candidate, bootstrap_seed=20260912):
    left, right = selected(rows, reference), selected(rows, candidate)
    assert len(left) == len(right)
    for a,b in zip(left,right):
        assert (a['seed'],a['case_fingerprint']) == (b['seed'],b['case_fingerprint'])
    delta = np.array([a['avg']-b['avg'] for a,b in zip(left,right)])
    # Replay the documented bootstrap seed for each research stage.
    rng = np.random.default_rng(bootstrap_seed)
    means = delta[rng.integers(len(delta),size=(10000,len(delta)))].mean(axis=1)
    return {'n':len(delta),'reference':reference,'candidate':candidate,
            'reference_mean':statistics.mean(r['avg'] for r in left),
            'candidate_mean':statistics.mean(r['avg'] for r in right),
            'saved':float(delta.mean()),
            'paired_bootstrap_ci95':np.quantile(means,[.025,.975]).tolist(),
            'wins':int((delta>1e-8).sum()),'ties':int((abs(delta)<=1e-8).sum()),
            'losses':int((delta < -1e-8).sum())}

def main():
    results={}
    for key,path,reference,candidate in [
        ('q3_independent','B_Q3_Q4_v3/experiments/q3_holdout200/runs.jsonl','baseline','release'),
        ('q3_regression','B_Q3_Q4_v3/experiments/q3_old200/runs.jsonl','baseline','release'),
        ('q4_independent','B_Q4_Rebuild/experiments/holdout_200/runs.jsonl','release','phase_route'),
        ('q4_regression','B_Q4_Rebuild/experiments/previous_200/runs.jsonl','release','phase_route')]:
        results[key]=compare(read(DATA/path),reference,candidate,
                             bootstrap_seed=731159 if key.startswith('q4') else 20260912)
    external=selected(read(DATA/'q3_external_200_baseline.jsonl'),'baseline')
    results['q3_external']={'n':len(external),'mean':statistics.mean(r['avg'] for r in external)}
    certificate=json.loads((BASE/'geometry/q4_21_exact_verification.json').read_text())
    results['certificate']=certificate
    stage=json.loads((DATA/'B_Q4_Rebuild/results/inner_clear_timing/summary.json').read_text())
    results['stage_audit']=stage
    with (DATA/'B_Q4_Rebuild/results/inner_clear_timing/per_case.csv').open() as f:
        cases=[r for r in csv.DictReader(f) if r['label']=='phase_route']
    with (DATA/'B_Q4_Rebuild/results/inner_clear_timing/per_source.csv').open() as f:
        sources=[r for r in csv.DictReader(f) if r['label']=='phase_route']
    inner=[r for r in sources if r['inside_995']=='True']
    cleared=sum(r['cleared_before_outer']=='True' for r in inner)
    outer=[r for r in cases if r['needed_outer']=='True']
    waiting=sum(int(r['all_found_before'])-int(r['all_cleared_before']) for r in outer)
    assert (len(cases),len(outer),len(inner),cleared,waiting)==(400,392,1579,1553,1943)
    results['stage_recomputed']={'cases':len(cases),'entered_outer':len(outer),
        'inner_sources':len(inner),'inner_cleared_before':cleared,
        'inner_fraction':cleared/len(inner),'known_waiting_total':waiting,
        'known_waiting_conditional_mean':waiting/len(outer)}
    out=BASE/'generated';out.mkdir(exist_ok=True)
    (out/'verified_statistics.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print(json.dumps(results,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
