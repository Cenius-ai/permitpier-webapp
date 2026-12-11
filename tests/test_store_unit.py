"""Unit tests for the store helpers: atomic writes and document validation."""

from __future__ import annotations

import json

import pytest

import permitpier


def _project(key="bay-dock", name="Bay Dock"):
    return {"key": key, "name": name, "created_at": "", "checklist": [], "inspections": {}}


def test_save_creates_parent_directories(tmp_path):
    target = tmp_path / "a" / "b" / "data.json"

    permitpier.save_document(target, permitpier.empty_document())

    assert json.loads(target.read_text(encoding="utf-8")) == {
        "schema_version": 1,
        "projects": [],
    }


def test_round_trip(tmp_path):
    target = tmp_path / "data.json"
    document = permitpier.empty_document()
    document["projects"].append(_project())

    permitpier.save_document(target, document)

    assert permitpier.load_document(target)["projects"][0]["key"] == "bay-dock"


def test_load_missing_file_is_an_empty_document(tmp_path):
    assert permitpier.load_document(tmp_path / "nope.json") == permitpier.empty_document()


def test_replace_failure_keeps_the_previous_file_intact(tmp_path, monkeypatch):
    target = tmp_path / "data.json"
    document = permitpier.empty_document()
    document["projects"].append(_project())
    permitpier.save_document(target, document)
    before = target.read_bytes()

    def broken_replace(source, destination):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(permitpier.os, "replace", broken_replace)
    changed = permitpier.empty_document()
    changed["projects"].append(_project("other", "Other"))

    with pytest.raises(permitpier.PermitPierError) as excinfo:
        permitpier.save_document(target, changed)

    assert str(target) in str(excinfo.value)
    assert target.read_bytes() == before
    leftovers = [path.name for path in tmp_path.iterdir() if path.name.startswith(".data.json.")]
    assert leftovers == []


def test_document_normalisation_rejects_junk_and_keeps_real_rows():
    assert permitpier._normalize_document([]) is None
    assert permitpier._normalize_document({"projects": "nope"}) is None

    clean = permitpier._normalize_document(
        {
            "schema_version": 1,
            "projects": [
                {"key": "bay-dock", "name": "Bay Dock", "checklist": [], "inspections": {}},
                {"key": 7, "name": "broken"},
                "not a project",
            ],
        }
    )
    assert [project["key"] for project in clean["projects"]] == ["bay-dock"]


def test_slugify():
    assert permitpier.slugify("Bay Dock") == "bay-dock"
    assert permitpier.slugify("  Kelp  Point   Landing ") == "kelp-point-landing"
    assert permitpier.slugify("O'Neil's Wharf #2") == "o-neil-s-wharf-2"
    assert permitpier.slugify("***") == "project"


def test_inspection_counts_ignore_unknown_stage_keys():
    project = {
        "key": "bay-dock",
        "name": "Bay Dock",
        "checklist": [],
        "inspections": {"roofing": {"inspector": "x"}, "final": {"inspector": "y"}},
    }
    assert permitpier.inspection_counts(project) == (1, 5)
