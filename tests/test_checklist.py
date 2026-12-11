"""Checklist: seeded template, list view, toggle, range validation."""

from __future__ import annotations

import json

import permitpier

EXPECTED_TITLES = [
    "Site plan showing dock location and dimensions",
    "Proof of riparian or littoral ownership",
    "Piling, anchor and fastener specification",
    "Deck load and flotation calculations",
    "Setback distance to the tidal zone line",
    "Erosion and sediment control plan",
    "Electrical and utility routing approval",
    "Neighbour notice and harbourmaster sign-off",
]


def test_template_has_eight_items_numbered_one_to_eight():
    assert [item.item_id for item in permitpier.CHECKLIST_TEMPLATE] == list(range(1, 9))
    assert [item.title for item in permitpier.CHECKLIST_TEMPLATE] == EXPECTED_TITLES


def test_new_project_lists_all_eight_items_unchecked(cli):
    cli("project", "new", "Bay Dock")

    result = cli("checklist", "--project", "bay-dock")

    assert result.code == 0
    for number, title in enumerate(EXPECTED_TITLES, start=1):
        assert "  %d. [ ] %s" % (number, title) in result.stdout
    assert "0 of 8 done" in result.stdout
    assert "permitpier checklist toggle <item> --project bay-dock" in result.stdout


def test_toggle_marks_the_item_and_persists(cli, data_path):
    cli("project", "new", "Bay Dock")

    toggled = cli("checklist", "toggle", "3", "--project", "bay-dock")
    assert toggled.code == 0
    assert "[x]" in toggled.stdout
    assert "1 of 8 done" in toggled.stdout

    listed = cli("checklist", "--project", "bay-dock")
    assert "  3. [x] Piling, anchor and fastener specification" in listed.stdout
    assert "1 of 8 done" in listed.stdout

    stored = json.loads(data_path.read_text(encoding="utf-8"))
    item = stored["projects"][0]["checklist"][2]
    assert item["done"] is True
    assert item["done_at"]

    untoggled = cli("checklist", "toggle", "3", "--project", "bay-dock")
    assert untoggled.code == 0
    assert "0 of 8 done" in untoggled.stdout
    stored = json.loads(data_path.read_text(encoding="utf-8"))
    assert stored["projects"][0]["checklist"][2]["done_at"] is None


def test_out_of_range_item_names_the_range_and_changes_nothing(cli, data_path):
    cli("project", "new", "Bay Dock")
    before = data_path.read_text(encoding="utf-8")

    result = cli("checklist", "toggle", "9", "--project", "bay-dock")

    assert result.code == 1
    assert "between 1 and 8" in result.stderr
    assert result.stdout == ""
    assert "Traceback" not in result.stderr
    assert data_path.read_text(encoding="utf-8") == before


def test_zero_is_out_of_range_too(cli):
    cli("project", "new", "Bay Dock")

    result = cli("checklist", "toggle", "0", "--project", "bay-dock")

    assert result.code == 1
    assert "between 1 and 8" in result.stderr


def test_unknown_project_lists_the_known_keys(cli):
    cli("project", "new", "Bay Dock")
    cli("project", "new", "Kelp Point Landing")

    result = cli("checklist", "--project", "nope")

    assert result.code == 1
    assert "unknown project 'nope'" in result.stderr
    assert "bay-dock" in result.stderr
    assert "kelp-point-landing" in result.stderr
    assert result.stdout == ""


def test_missing_project_flag_is_a_user_error(cli):
    cli("project", "new", "Bay Dock")

    result = cli("checklist")

    assert result.code == 1
    assert "no project given" in result.stderr
    assert "bay-dock" in result.stderr


def test_json_checklist_is_an_item_array(cli):
    cli("project", "new", "Bay Dock")
    cli("checklist", "toggle", "1", "--project", "bay-dock")

    result = cli("--json", "checklist", "--project", "bay-dock")

    assert result.code == 0
    items = result.json
    assert isinstance(items, list) and len(items) == 8
    assert items[0] == {
        "item_id": 1,
        "title": EXPECTED_TITLES[0],
        "done": True,
        "done_at": items[0]["done_at"],
    }
    assert items[1]["done"] is False
