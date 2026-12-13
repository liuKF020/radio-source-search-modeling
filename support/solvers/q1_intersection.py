"""读取第一问JSON观测数据，输出交会顶点、区域直径和直径圆。"""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'solvers'))
from radio_locator.geometry import Observation, locate

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='JSON with observations [{x,y,bearing_deg}] and optional error_deg')
    args = parser.parse_args()
    data = json.loads(args.input.read_text())
    result = locate([Observation(**o) for o in data['observations']], data.get('error_deg', 1.0))
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
