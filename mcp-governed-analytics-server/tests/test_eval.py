import subprocess
import sys
from pathlib import Path


def test_eval_harness_passes(tmp_path):
    root = Path(__file__).resolve().parents[1]
    out = subprocess.run(
        [sys.executable, str(root / "eval/run_eval.py"), "--db", str(tmp_path / "a.duckdb")],
        capture_output=True, text=True, check=False,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert "8/8" in out.stdout
