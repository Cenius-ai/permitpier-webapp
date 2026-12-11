"""Project registry: create, list, duplicate rejection, JSON output."""

from __future__ import annotations

import json


def test_list_without_a_data_file_invites_the_first_project(cli):
    result = cli("project", "list")

    assert result.code == 0
    assert "No projects yet" in result.stdout
    assert "permitpier project new <name>" in result.stdout
    assert 'permitpier project new "Bay Dock"' in result.stdout


def test_create_prints_key_writes_the_file_and_lists_afterwards(cli, data_path):
    created = cli("project", "new", "Bay Dock")

    assert created.code == 0
    assert "bay-dock" in created.stdout
    assert data_path.exists()

    stored = json.loads(data_path.read_text(encoding="utf-8"))
    assert stored["schema_version"] == 1
    assert stored["projects"][0]["key"] == "bay-dock"
    assert stored["projects"][0]["name"] == "Bay Dock"
    assert len(stored["projects"][0]["checklist"]) == 8

    listed = cli("project", "list")
    assert listed.code == 0
    assert "bay-dock" in listed.stdout
    assert "checklist 0/8" in listed.stdout
    assert "inspections 0/5" in listed.stdout


def test_unquoted_multiword_name_becomes_a_slug_key(cli):
    result = cli("project", "new", "Kelp", "Point", "Landing")

    assert result.code == 0
    assert "kelp-point-landing" in result.stdout
    assert "Kelp Point Landing" in result.stdout


def test_duplicate_name_is_rejected_and_writes_nothing(cli, data_path):
    assert cli("project", "new", "Bay Dock").code == 0
    before = data_path.read_text(encoding="utf-8")

    duplicate = cli("project", "new", "bay dock")

    assert duplicate.code == 1
    assert "already exists" in duplicate.stderr
    assert "bay-dock" in duplicate.stderr
    assert "Traceback" not in duplicate.stderr
    assert data_path.read_text(encoding="utf-8") == before


def test_blank_name_is_rejected(cli):
    result = cli("project", "new", "   ")

    assert result.code == 1
    assert "project name is required" in result.stderr


def test_json_project_list_is_one_document(cli):
    cli("project", "new", "Bay Dock")
    cli("project", "new", "Kelp Point Landing")

    result = cli("--json", "project", "list")

    assert result.code == 0
    payload = result.json
    assert isinstance(payload, list)
    assert [row["key"] for row in payload] == ["bay-dock", "kelp-point-landing"]
    assert payload[0]["checklist_total"] == 8
    assert payload[0]["inspections_total"] == 5
    assert len(result.stdout.strip().splitlines()) > 1


def test_create_creates_missing_parent_directories(cli, tmp_path):
    nested = tmp_path / "deep" / "nested" / "data.json"

    result = cli("project", "new", "Bay Dock", data=nested)

    assert result.code == 0
    assert nested.exists()
