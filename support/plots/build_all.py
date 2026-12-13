"""Run from any directory: python /path/to/figures/build_all.py."""
from pathlib import Path
import subprocess,sys
HERE=Path(__file__).resolve().parent
for script in ['build_q3_coverage.py','build_q3_feasible_updates.py','build_q3_dynamic_examples.py','build_q4_figures.py','build_result_figures.py']:
    result=subprocess.run([sys.executable,str(HERE/script)],capture_output=True,text=True)
    if result.returncode:
        print(result.stdout);print(result.stderr,file=sys.stderr);raise SystemExit(result.returncode)
    print(f'完成：{script}')
    if 'Glyph' in result.stderr:raise RuntimeError(result.stderr)
