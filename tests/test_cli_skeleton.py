"""CLI skeleton: help, usage errors and the deterministic exit-code contract."""

from __future__ import annotations


def test_help_lists_the_four_command_groups(cli):
    result = cli("--help")

    assert result.code == 0
    for group in ("project", "checklist", "zones", "inspections"):
        assert group in result.stdout
    assert "0 success" in result.stdout
    assert "2 usage error" in result.stdout


def test_bare_invocation_prints_help_and_exits_zero(cli):
    result = cli()

    assert result.code == 0
    assert "usage: permitpier" in result.stdout


def test_unknown_command_is_a_usage_error(cli):
    result = cli("frobnicate")

    assert result.code == 2
    assert "invalid choice" in result.stderr
    assert result.stdout == ""


def test_global_flags_are_accepted_before_help(cli):
    result = cli("--data", "/tmp/permitpier-help.json", "--json", "--help")

    assert result.code == 0
    assert "unrecognized arguments" not in result.stderr
    assert "usage: permitpier" in result.stdout


def test_global_flags_are_accepted_after_the_command(cli):
    result = cli("zones", "--json")

    assert result.code == 0
    assert result.json[0]["zone_key"] == "low"


def test_version_flag(cli):
    result = cli("--version")

    assert result.code == 0
    assert result.stdout.strip().startswith("permitpier ")


def test_per_command_help_shows_syntax_and_a_worked_example(cli):
    for args, example in (
        (("project", "--help"), "permitpier project new"),
        (("checklist", "--help"), "permitpier checklist toggle 3 --project bay-dock"),
        (("checklist", "toggle", "--help"), "toggle 3 --project bay-dock"),
        (("zones", "--help"), "permitpier zones show high"),
        (("zones", "show", "--help"), "zones show high"),
        (("inspections", "--help"), "inspections signoff"),
        (("inspections", "signoff", "--help"), "--inspector"),
    ):
        result = cli(*args)
        assert result.code == 0, args
        assert "syntax" in result.stdout.lower(), args
        assert example in result.stdout, args
