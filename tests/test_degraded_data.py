"""Tampered or empty projects must degrade to a clear line, never a crash."""

from __future__ import annotations

import json


def _write(data_path, projects):
    data_path.write_text(
        json.dumps({"schema_version": 1, "projects": projects}), encoding="utf-8"
    )


def test_project_with_no_checklist_items_still_renders(cli, data_path):
    _write(
        data_path,
        [
            {
                "key": "bay-dock",
                "name": "Bay Dock",
                "created_at": "",
                "checklist": [],
                "inspections": {},
            }
        ],
    )

    result = cli("checklist", "--project", "bay-dock")

    assert result.code == 0
    assert "No checklist items - recreate the project" in result.stdout


def test_toggle_on_an_item_less_project_is_a_one_line_error(cli, data_path):
    _write(
        data_path,
        [
            {
                "key": "bay-dock",
                "name": "Bay Dock",
                "created_at": "",
                "checklist": [],
                "inspections": {},
            }
        ],
    )

    result = cli("checklist", "toggle", "1", "--project", "bay-dock")

    assert result.code == 1
    assert "no checklist items" in result.stderr
    assert "Traceback" not in result.stderr


def test_project_with_no_inspections_shows_five_pending(cli, data_path):
    _write(
        data_path,
        [
            {
                "key": "bay-dock",
                "name": "Bay Dock",
                "created_at": "",
                "checklist": [],
                "inspections": {},
            }
        ],
    )

    result = cli("inspections", "--project", "bay-dock")

    assert result.code == 0
    assert result.stdout.count("[PENDING]") == 5
    assert "0 of 5 signed" in result.stdout


def test_json_project_list_of_an_empty_store_is_an_empty_array(cli):
    result = cli("--json", "project", "list")

    assert result.code == 0
    assert result.json == []
