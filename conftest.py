"""Shared pytest fixtures for the PermitPier suite.

Every test runs the real CLI in a subprocess against its own temporary data
file, so atomic saves, exit codes and stdout/stderr routing are exercised
exactly the way a user triggers them.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import pytest

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "permitpier.py"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

UNSET = object()


class CliResult:
    def __init__(self, completed: subprocess.CompletedProcess) -> None:
        self.code: int = completed.returncode
        self.stdout: str = completed.stdout
        self.stderr: str = completed.stderr

    @property
    def json(self) -> Any:
        return json.loads(self.stdout)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return "CliResult(code=%r, stdout=%r, stderr=%r)" % (
            self.code,
            self.stdout,
            self.stderr,
        )


def _base_env(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key != "PERMITPIER_DATA"}
    env.pop("PERMITPIER_DEBUG", None)
    env["NO_COLOR"] = "1"
    if extra:
        env.update(extra)
    return env


@pytest.fixture
def cli(tmp_path: Path):
    """Run permitpier in a subprocess.

    data: ``UNSET`` (default) uses ``tmp_path/data.json``; ``None`` omits
    ``--data`` so the env var / default path resolution is exercised.
    """
    default_path = tmp_path / "data.json"

    def run(
        *args: Any,
        data: Any = UNSET,
        stdin: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
        cwd: Optional[Path] = None,
    ) -> CliResult:
        command = [sys.executable, str(SCRIPT)]
        if data is UNSET:
            command += ["--data", str(default_path)]
        elif data is not None:
            command += ["--data", str(data)]
        command += [str(arg) for arg in args]
        completed = subprocess.run(
            command,
            input=stdin,
            capture_output=True,
            text=True,
            env=_base_env(env),
            cwd=str(cwd or tmp_path),
            timeout=120,
        )
        return CliResult(completed)

    return run


@pytest.fixture
def data_path(tmp_path: Path) -> Path:
    return tmp_path / "data.json"
