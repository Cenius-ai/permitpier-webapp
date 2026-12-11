"""The offline demo script must exercise the whole flow unattended."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash")


@pytest.mark.skipif(BASH is None, reason="bash is required to run demo.sh")
def test_demo_runs_end_to_end_offline(tmp_path):
    demo_data = tmp_path / "demo" / "data.json"
    env = {key: value for key, value in os.environ.items() if key != "PERMITPIER_DATA"}
    env["DEMO_DATA"] = str(demo_data)
    env["NO_COLOR"] = "1"

    completed = subprocess.run(
        [BASH, str(ROOT / "demo.sh")],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
        timeout=300,
    )

    output = completed.stdout + completed.stderr
    assert completed.returncode == 0, output
    assert "Tidal zone setback reference - 5 zones" in output
    assert "3 of 8 done" in output
    assert "1 of 5 signed" in output
    assert "exit code: 1" in output
    assert "demo complete" in output
    assert "Traceback" not in output
    assert demo_data.exists()
