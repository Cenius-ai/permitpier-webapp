"""Tidal zone reference table and single-zone lookup (in-code constant)."""

from __future__ import annotations

import permitpier


def test_zone_table_is_five_aligned_rows_plus_the_disclaimer(cli):
    result = cli("zones")

    assert result.code == 0
    lines = result.stdout.splitlines()
    assert lines[0] == "Tidal zone setback reference - 5 zones"
    for zone in permitpier.TIDAL_ZONES:
        row = [line for line in lines if line.startswith(zone.zone_key + " ")]
        assert len(row) == 1, zone.zone_key
        assert zone.name in row[0]
        assert "%.1f m" % zone.setback_m in row[0]
        assert zone.note in row[0]
    disclaimer = (
        "reference only: setback values are a fixed reference table, not a code ruling."
    )
    assert disclaimer in result.stdout
    assert "not a code ruling" in result.stdout


def test_zone_rows_share_one_column_layout(cli):
    lines = cli("zones").stdout.splitlines()
    zone_keys = {zone.zone_key for zone in permitpier.TIDAL_ZONES}
    rows = [line for line in lines if line.split("  ")[0] in zone_keys]
    assert len(rows) == 5
    prefixes = ("Low", "Mid", "High", "Splash", "Back")
    widths = {row.index(prefix) for row, prefix in zip(rows, prefixes)}
    assert len(widths) == 1


def test_zone_table_never_exceeds_a_terminal_width(cli):
    for line in cli("zones").stdout.splitlines():
        assert len(line) <= 100, line


def test_zone_show_prints_name_setback_and_note(cli):
    result = cli("zones", "show", "high")

    assert result.code == 0
    assert "high - High intertidal" in result.stdout
    assert "9.5 m" in result.stdout
    assert "Cobble and rock; line above the wrack mark" in result.stdout
    assert "not a code ruling" in result.stdout


def test_unknown_zone_lists_the_five_valid_keys(cli):
    result = cli("zones", "show", "swamp")

    assert result.code == 1
    assert result.stdout == ""
    assert "unknown zone 'swamp'" in result.stderr
    for key in ("low", "mid", "high", "splash", "backshore"):
        assert key in result.stderr
    assert "Traceback" not in result.stderr


def test_zones_works_with_no_data_file_at_all(cli):
    result = cli("zones", data=None)

    assert result.code == 0
    assert "Tidal zone setback reference" in result.stdout


def test_json_zone_table_and_detail(cli):
    table = cli("--json", "zones")
    assert table.code == 0
    zones = table.json
    assert [zone["zone_key"] for zone in zones] == ["low", "mid", "high", "splash", "backshore"]
    assert zones[2]["setback_m"] == 9.5

    detail = cli("--json", "zones", "show", "high")
    assert detail.code == 0
    assert detail.json["zone_key"] == "high"
    assert detail.json["setback_m"] == 9.5


def test_json_unknown_zone_keeps_stdout_empty(cli):
    result = cli("--json", "zones", "show", "swamp")

    assert result.code == 1
    assert result.stdout == ""
    assert "unknown zone" in result.stderr
