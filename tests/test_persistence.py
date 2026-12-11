"""Data file: path resolution, corrupt-file recovery, safe write failures."""

from __future__ import annotations

import json
from pathlib import Path

import permitpier


def test_data_path_resolution_order(tmp_path, monkeypatch):
    monkeypatch.delenv("PERMITPIER_DATA", raising=False)
    assert permitpier.resolve_data_path(None) == Path.home() / ".permitpier" / "data.json"

    monkeypatch.setenv("PERMITPIER_DATA", str(tmp_path / "env.json"))
    assert permitpier.resolve_data_path(None) == tmp_path / "env.json"
    assert permitpier.resolve_data_path(str(tmp_path / "flag.json")) == tmp_path / "flag.json"


def test_env_var_is_honoured_by_the_cli(cli, tmp_path):
    target = tmp_path / "from-env.json"

    created = cli("project", "new", "Bay Dock", data=None, env={"PERMITPIER_DATA": str(target)})

    assert created.code == 0
    assert target.exists()


def test_flag_beats_env_var(cli, tmp_path):
    target = tmp_path / "from-flag.json"
    env_target = tmp_path / "from-env.json"

    result = cli(
        "project", "new", "Bay Dock",
        data=target,
        env={"PERMITPIER_DATA": str(env_target)},
    )

    assert result.code == 0
    assert target.exists()
    assert not env_target.exists()


def test_corrupt_data_file_warns_once_and_backs_up(cli, data_path):
    data_path.write_text("{not json at all", encoding="utf-8")

    result = cli("project", "list")

    assert result.code == 0
    assert "No projects yet" in result.stdout
    warnings = [line for line in result.stderr.splitlines() if line.strip()]
    assert len(warnings) == 1
    assert warnings[0].startswith("warning:")
    backup = data_path.with_name(data_path.name + ".bak")
    assert backup.exists()
    assert backup.read_text(encoding="utf-8") == "{not json at all"
    assert "Traceback" not in result.stderr


def test_after_recovery_a_new_project_writes_a_valid_file(cli, data_path):
    data_path.write_text("[1, 2, 3]", encoding="utf-8")

    created = cli("project", "new", "Bay Dock")
    assert created.code == 0

    stored = json.loads(data_path.read_text(encoding="utf-8"))
    assert stored["projects"][0]["key"] == "bay-dock"
    assert "bay-dock" in cli("project", "list").stdout


def test_unreadable_path_is_recovered_without_a_traceback(cli, tmp_path):
    directory_as_data = tmp_path / "data-dir"
    directory_as_data.mkdir()

    result = cli("project", "list", data=directory_as_data)

    assert result.code == 0
    assert "No projects yet" in result.stdout
    assert result.stderr.startswith("warning:")
    assert len([line for line in result.stderr.splitlines() if line.strip()]) == 1
    assert "Traceback" not in result.stderr


def test_unwritable_data_path_is_one_line_naming_the_resolved_path(cli, tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("i am a file, not a directory\n", encoding="utf-8")
    target = blocker / "data.json"

    result = cli("project", "new", "Bay Dock", data=target)

    assert result.code == 1
    assert str(target) in result.stderr
    assert result.stdout == ""
    assert "Traceback" not in result.stderr
    assert len([line for line in result.stderr.splitlines() if line.strip()]) == 1
