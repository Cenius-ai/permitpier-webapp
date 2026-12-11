"""Inspection stages: ordered PENDING/SIGNED list and interactive sign-offs."""

from __future__ import annotations

import json
from datetime import date


def _create(cli, name="Bay Dock"):
    result = cli("project", "new", name)
    assert result.code == 0


def test_five_stages_in_the_fixed_order(cli):
    _create(cli)

    result = cli("inspections", "--project", "bay-dock")

    assert result.code == 0
    expected = ["footings", "framing", "flotation", "electrical", "final"]
    positions = [result.stdout.index(stage) for stage in expected]
    assert positions == sorted(positions)
    assert result.stdout.count("[PENDING]") == 5
    assert "0 of 5 signed" in result.stdout
    assert "permitpier inspections signoff <stage> --project bay-dock" in result.stdout
    assert "Framing & Deck" in result.stdout
    assert "Electrical & Utilities" in result.stdout


def test_signoff_with_flags_persists_the_stage(cli, data_path):
    _create(cli)

    signed = cli(
        "inspections", "signoff", "flotation",
        "--project", "bay-dock",
        "--inspector", "Dana Whitfield",
        "--date", "2026-05-18",
    )

    assert signed.code == 0
    assert "Dana Whitfield" in signed.stdout
    assert "2026-05-18" in signed.stdout
    assert "1 of 5 signed" in signed.stdout

    listed = cli("inspections", "--project", "bay-dock")
    assert "[SIGNED ]" in listed.stdout
    assert "Dana Whitfield, 2026-05-18" in listed.stdout
    assert "1 of 5 signed" in listed.stdout

    stored = json.loads(data_path.read_text(encoding="utf-8"))
    record = stored["projects"][0]["inspections"]["flotation"]
    assert record["inspector"] == "Dana Whitfield"
    assert record["date"] == "2026-05-18"
    assert record["signed_at"].endswith("Z")


def test_interactive_signoff_defaults_the_date_to_today(cli, data_path):
    _create(cli)

    result = cli(
        "inspections", "signoff", "flotation", "--project", "bay-dock",
        stdin="Dana Whitfield\n\n",
    )

    assert result.code == 0
    assert "Inspector name:" in result.stderr
    assert "Date [YYYY-MM-DD]" in result.stderr
    stored = json.loads(data_path.read_text(encoding="utf-8"))
    assert stored["projects"][0]["inspections"]["flotation"]["date"] == date.today().isoformat()


def test_empty_inspector_is_refused_and_nothing_is_written(cli, data_path):
    _create(cli)
    before = data_path.read_text(encoding="utf-8")

    result = cli(
        "inspections", "signoff", "flotation", "--project", "bay-dock",
        stdin="\n",
    )

    assert result.code == 1
    assert "inspector name is required" in result.stderr
    assert result.stdout == ""
    assert data_path.read_text(encoding="utf-8") == before


def test_empty_inspector_flag_is_also_refused(cli):
    _create(cli)

    result = cli(
        "inspections", "signoff", "flotation", "--project", "bay-dock",
        "--inspector", "   ",
    )

    assert result.code == 1
    assert "inspector name is required" in result.stderr


def test_unknown_stage_lists_the_five_valid_keys(cli):
    _create(cli)

    result = cli("inspections", "signoff", "roofing", "--project", "bay-dock")

    assert result.code == 1
    assert "unknown stage 'roofing'" in result.stderr
    for key in ("footings", "framing", "flotation", "electrical", "final"):
        assert key in result.stderr
    assert result.stdout == ""
    assert "Traceback" not in result.stderr


def test_resigning_prints_an_overwrite_notice_and_replaces(cli, data_path):
    _create(cli)
    cli(
        "inspections", "signoff", "footings", "--project", "bay-dock",
        "--inspector", "Dana Whitfield", "--date", "2026-05-02",
    )

    again = cli(
        "inspections", "signoff", "footings", "--project", "bay-dock",
        "--inspector", "Marisol Vega", "--date", "2026-05-20",
    )

    assert again.code == 0
    assert "already signed off by Dana Whitfield on 2026-05-02" in again.stderr
    assert "overwriting" in again.stderr
    assert "Marisol Vega, 2026-05-20" in cli("inspections", "--project", "bay-dock").stdout
    stored = json.loads(data_path.read_text(encoding="utf-8"))
    assert stored["projects"][0]["inspections"]["footings"]["inspector"] == "Marisol Vega"


def test_invalid_date_is_a_one_line_error(cli, data_path):
    _create(cli)
    before = data_path.read_text(encoding="utf-8")

    result = cli(
        "inspections", "signoff", "final", "--project", "bay-dock",
        "--inspector", "Dana Whitfield", "--date", "18/05/2026",
    )

    assert result.code == 1
    assert "date must be YYYY-MM-DD" in result.stderr
    assert data_path.read_text(encoding="utf-8") == before


def test_json_inspections_and_signoff(cli):
    _create(cli)

    listed = cli("--json", "inspections", "--project", "bay-dock")
    assert listed.code == 0
    rows = listed.json
    assert [row["stage_key"] for row in rows] == [
        "footings", "framing", "flotation", "electrical", "final",
    ]
    assert all(row["status"] == "PENDING" for row in rows)
    assert rows[1]["title"] == "Framing & Deck"

    signed = cli(
        "--json", "inspections", "signoff", "framing", "--project", "bay-dock",
        "--inspector", "Dana Whitfield", "--date", "2026-05-18",
    )
    assert signed.code == 0
    payload = signed.json
    assert payload["project"] == "bay-dock"
    assert payload["stage_key"] == "framing"
    assert payload["stage"] == "Framing & Deck"
    assert payload["inspector"] == "Dana Whitfield"
    assert payload["date"] == "2026-05-18"
    assert payload["overwritten"] is False
    assert payload["inspections_signed"] == 1
    assert payload["inspections_total"] == 5
