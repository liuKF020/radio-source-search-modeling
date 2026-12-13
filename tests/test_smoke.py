"""Fast, deterministic checks for the public project archive."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def run_json(*args: str) -> dict:
    completed = subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)


class PublicArchiveSmokeTests(unittest.TestCase):
    def test_q1_case_a(self) -> None:
        result = run_json(
            "support/solvers/q1_intersection.py",
            "examples/q1_case_a.json",
        )
        self.assertAlmostEqual(result["diameter"], 34.9207694917, places=6)

    def test_q1_case_b(self) -> None:
        result = run_json(
            "support/solvers/q1_intersection.py",
            "examples/q1_case_b.json",
        )
        self.assertAlmostEqual(result["diameter"], 48.9412664170, places=6)

    def test_q2_low_resolution_search(self) -> None:
        result = run_json(
            "support/solvers/q2_feedback_bounds.py",
            "--grid-steps",
            "200",
            "--search-angle-step",
            "5",
            "--verify-angle-step",
            "2",
        )
        self.assertGreater(result["grids"][0]["candidate_count"], 0)
        self.assertTrue(all(row["safe"] for row in result["comparisons"]))

    def test_q4_coverage_certificate(self) -> None:
        result = run_json("support/scripts/verify_q4_certificate.py")
        self.assertTrue(result["exact_integer_verification_passed"])
        self.assertEqual(result["checked_boxes"], 5916)
        self.assertEqual(result["tree_nodes"], 15093)

    def test_q3_q4_local_simulators(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for problem in (3, 4):
                result = run_json(
                    "support/experiments/run.py",
                    "--problem",
                    str(problem),
                    "--count",
                    "1",
                    "--workers",
                    "1",
                    "--variants",
                    "final",
                    "--output",
                    str(Path(directory) / f"q{problem}"),
                )
                summary = result["variants"]["final"]
                self.assertEqual(summary["cases"], 1)
                self.assertEqual(summary["complete"], 1)

    def test_local_summary_matches_archived_data(self) -> None:
        with (ROOT / "support/results/local_summary.csv").open(
            encoding="utf-8", newline=""
        ) as stream:
            index = {int(row["problem"]): row for row in csv.DictReader(stream)}

        with (ROOT / "support/data/B_Q3_Q4_v3/results/summary.csv").open(
            encoding="utf-8", newline=""
        ) as stream:
            q3_rows = list(csv.DictReader(stream))
        q3 = next(
            row
            for row in q3_rows
            if row["problem"] == "3"
            and row["group"] == "holdout200"
            and row["split"] == "all"
            and row["label"] == "release"
        )

        q4_analysis = json.loads(
            (ROOT / "support/data/B_Q4_Rebuild/results/analysis.json").read_text(
                encoding="utf-8"
            )
        )
        q4 = next(row for row in q4_analysis["holdout"] if row["label"] == "phase_route")

        self.assertAlmostEqual(
            float(index[3]["mean_seconds_per_source"]), float(q3["mean_avg"]), places=10
        )
        self.assertAlmostEqual(
            float(index[4]["mean_seconds_per_source"]), q4["mean_s_per_source"], places=10
        )


if __name__ == "__main__":
    unittest.main()
