"""Verify the archived Q4 coverage certificate.

The solver directory is not imported as a package here because its package
initializers load optional runtime components that are irrelevant to the
standalone certificate check.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


SUPPORT_DIR = Path(__file__).resolve().parents[1]
CERTIFICATE_PATH = SUPPORT_DIR / "certificates" / "q4" / "q4_coverage_certificate.json"
VERIFIER_PATH = SUPPORT_DIR / "solvers" / "radio_search" / "certificate.py"


def load_verifier():
    spec = importlib.util.spec_from_file_location("q4_certificate_verifier", VERIFIER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load verifier: {VERIFIER_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.verify


def main() -> None:
    certificate = json.loads(CERTIFICATE_PATH.read_text(encoding="utf-8"))
    result = load_verifier()(certificate)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
