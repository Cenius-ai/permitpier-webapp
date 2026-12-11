"""Exit-code and stream-routing audit across the whole command surface."""

from __future__ import annotations

import json


def _seed(cli):
    assert cli("project", "new", "Bay Dock").code == 0


def test_success_is_zero_usage_is_two_user_error_is_one(cli):
    _seed(cli)

    assert cli("project", "list").code == 0
    assert cli("checklist", "--project", "bay-dock").code == 0
    assert cli("zones").code == 0

    assert cli("frobnicate").code == 2
    assert cli("checklist", "--bogus").code == 2

    assert cli("checklist", "--project", "nope").code == 1
    assert cli("checklist", "toggle", "99", "--project", "bay-dock").code == 1
    assert cli("zones", "show", "swamp").code == 1
    assert cli("inspections", "signoff", "roofing", "--project", "bay-dock").code == 1


def test_json_errors_keep_stdout_empty_and_stderr_one_line(cli):
    _seed(cli)

    for args in (
        ("checklist", "toggle", "9", "--project", "bay-dock"),
        ("zones", "show", "swamp"),
        ("inspections", "signoff", "roofing", "--project", "bay-dock"),
        ("checklist", "--project", "nope"),
    ):
        result = cli("--json", *args)
        assert result.code == 1, args
        assert result.stdout == "", args
        lines = [line for line in result.stderr.splitlines() if line.strip()]
        assert len(lines) == 1, args
        assert lines[0].startswith("error: "), args
        assert "Traceback" not in result.stderr, args


def test_json_read_commands_each_emit_one_document(cli):
    _seed(cli)
    calls = (
        ("--json", "project", "list"),
        ("--json", "checklist", "--project", "bay-dock"),
        ("--json", "zones"),
        ("--json", "zones", "show", "high"),
        ("--json", "inspections", "--project", "bay-dock"),
        (
            "--json", "inspections", "signoff", "final",
            "--project", "bay-dock", "--inspector", "Dana Whitfield",
            "--date", "2026-05-18",
        ),
    )
    for args in calls:
        result = cli(*args)
        assert result.code == 0, args
        json.loads(result.stdout)  # exactly one document, nothing else
        assert result.stdout.count("\n[") <= 1


def test_human_results_go_to_stdout_and_errors_to_stderr(cli):
    _seed(cli)

    ok = cli("project", "list")
    assert "bay-dock" in ok.stdout
    assert ok.stderr == ""

    bad = cli("zones", "show", "swamp")
    assert bad.stdout == ""
    assert "error: " in bad.stderr


def test_json_flag_works_before_and_after_the_subcommand(cli):
    _seed(cli)

    before = cli("--json", "project", "list")
    after = cli("project", "list", "--json")

    assert before.code == 0 and after.code == 0
    assert json.loads(before.stdout) == json.loads(after.stdout)


def test_no_command_ever_prints_a_traceback(cli, tmp_path):
    (tmp_path / "bad.json").write_text("<<<", encoding="utf-8")
    cases = (
        ("project", "list"),
        ("checklist", "--project", "bay-dock"),
        ("inspections", "--project", "bay-dock"),
        ("zones",),
        ("project", "new", ""),
        ("checklist", "toggle", "not-a-number", "--project", "bay-dock"),
        (
            "inspections", "signoff", "final", "--project", "bay-dock",
            "--inspector", "x", "--date", "nope",
        ),
    )
    for args in cases:
        result = cli(*args)
        assert "Traceback" not in result.stderr, args
        assert "Traceback" not in result.stdout, args
