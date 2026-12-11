#!/usr/bin/env python3
"""PermitPier - dock permit checklist, tidal zone setbacks and inspection sign-offs.

Single-file, standard-library command line tool for one builder on one laptop.
All state lives in one JSON file: ``~/.permitpier/data.json`` by default, or the
path given by ``--data`` / ``$PERMITPIER_DATA``. Every write goes to a temp file
in the same directory and is promoted with ``os.replace``, so an interrupted run
can never truncate the store.

Exit codes: 0 success, 1 user or data error, 2 argparse usage error.
Setback values are a fixed reference table, not a code ruling.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

__version__ = "1.0.0"

PROG = "permitpier"
SCHEMA_VERSION = 1

EXIT_OK = 0
EXIT_USER = 1
EXIT_USAGE = 2

DATA_PATH_ENV = "PERMITPIER_DATA"
DEFAULT_DATA_PATH = Path.home() / ".permitpier" / "data.json"

# --------------------------------------------------------------------------- #
# Committed design direction: calm-precise, terminal dark, monospace, compact.
# Aligned columns, box-drawing rules, and ONE accent for the primary status.
# accent: oklch(0.58 0.12 44) == #b4603a
# --------------------------------------------------------------------------- #

ACCENT_HEX = "#b4603a"
ACCENT_RGB = (180, 96, 58)
RULE_CHAR = "\u2500"
HEADER_RULE_CHAR = "\u2550"
RULE_WIDTH = 78

ZONE_DISCLAIMER = (
    "reference only: setback values are a fixed reference table, not a code ruling.",
    "verify against your local regulations and survey before you build.",
)


# --------------------------------------------------------------------------- #
# In-code constant tables: one source of truth for rendering and validation
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class ChecklistTemplateItem:
    item_id: int
    title: str


@dataclass(frozen=True)
class TidalZone:
    zone_key: str
    name: str
    setback_m: float
    note: str


@dataclass(frozen=True)
class InspectionStage:
    stage_key: str
    title: str
    order: int


CHECKLIST_TEMPLATE: Tuple[ChecklistTemplateItem, ...] = (
    ChecklistTemplateItem(1, "Site plan showing dock location and dimensions"),
    ChecklistTemplateItem(2, "Proof of riparian or littoral ownership"),
    ChecklistTemplateItem(3, "Piling, anchor and fastener specification"),
    ChecklistTemplateItem(4, "Deck load and flotation calculations"),
    ChecklistTemplateItem(5, "Setback distance to the tidal zone line"),
    ChecklistTemplateItem(6, "Erosion and sediment control plan"),
    ChecklistTemplateItem(7, "Electrical and utility routing approval"),
    ChecklistTemplateItem(8, "Neighbour notice and harbourmaster sign-off"),
)

TIDAL_ZONES: Tuple[TidalZone, ...] = (
    TidalZone("low", "Low intertidal", 3.0, "Sand flats, sheltered; clears eelgrass beds"),
    TidalZone("mid", "Mid intertidal", 6.0, "Mixed sand and gravel; stake above eelgrass"),
    TidalZone("high", "High intertidal", 9.5, "Cobble and rock; line above the wrack mark"),
    TidalZone("splash", "Splash and spray", 15.0, "Wave-exposed shore; individual review"),
    TidalZone("backshore", "Backshore and dune", 30.0, "Above the tide line; dune crest buffer"),
)

INSPECTION_STAGES: Tuple[InspectionStage, ...] = (
    InspectionStage("footings", "Footings", 1),
    InspectionStage("framing", "Framing & Deck", 2),
    InspectionStage("flotation", "Flotation", 3),
    InspectionStage("electrical", "Electrical & Utilities", 4),
    InspectionStage("final", "Final", 5),
)


class PermitPierError(Exception):
    """A user-facing failure: one line on stderr, exit code 1."""


# --------------------------------------------------------------------------- #
# Output helpers: results on stdout, notices and errors on stderr
# --------------------------------------------------------------------------- #


def _configure_streams() -> None:
    """Never die on a terminal that cannot encode a box-drawing character."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        with contextlib.suppress(ValueError, OSError):
            reconfigure(errors="replace")


def _color_enabled() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM", "") == "dumb":
        return False
    return sys.stdout.isatty()


def accent(text: str) -> str:
    """The single committed accent, used only for the primary status."""
    if not _color_enabled():
        return text
    red, green, blue = ACCENT_RGB
    return "\x1b[38;2;{};{};{}m{}\x1b[0m".format(red, green, blue, text)


def warn(message: str) -> None:
    sys.stderr.write("warning: %s\n" % message)
    sys.stderr.flush()


def note(message: str) -> None:
    sys.stderr.write("%s\n" % message)
    sys.stderr.flush()


def emit(line: str = "") -> None:
    sys.stdout.write(line + "\n")


def emit_json(payload: Any) -> None:
    sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def rule(width: int = RULE_WIDTH, char: str = RULE_CHAR) -> str:
    return char * width


def fit(text: str, width: int) -> str:
    """Truncate with an ellipsis so a row never wraps past the terminal width."""
    if len(text) <= width:
        return text
    return text[: max(0, width - 1)].rstrip() + "\u2026"


def join_row(cells: Sequence[str], widths: Sequence[int]) -> str:
    return "  ".join(cell.ljust(width) for cell, width in zip(cells, widths)).rstrip()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- #
# Data file: one JSON document, atomic saves, warn-once recovery
# --------------------------------------------------------------------------- #


def resolve_data_path(cli_value: Optional[str]) -> Path:
    """--data, then $PERMITPIER_DATA, then ~/.permitpier/data.json."""
    if cli_value:
        return Path(cli_value).expanduser()
    from_env = os.environ.get(DATA_PATH_ENV, "").strip()
    if from_env:
        return Path(from_env).expanduser()
    return DEFAULT_DATA_PATH


def empty_document() -> Dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "projects": []}


def _normalize_document(payload: Any) -> Optional[Dict[str, Any]]:
    """Accept a real PermitPier document; return None for anything else."""
    if not isinstance(payload, dict):
        return None
    projects = payload.get("projects")
    if not isinstance(projects, list):
        return None
    clean_projects: List[Dict[str, Any]] = []
    for entry in projects:
        if not isinstance(entry, dict):
            continue
        key, name = entry.get("key"), entry.get("name")
        if not isinstance(key, str) or not isinstance(name, str):
            continue
        items = entry.get("checklist")
        checklist = [
            item
            for item in (items if isinstance(items, list) else [])
            if isinstance(item, dict) and isinstance(item.get("item_id"), int)
        ]
        signed = entry.get("inspections")
        inspections = {
            stage_key: value
            for stage_key, value in (signed.items() if isinstance(signed, dict) else [])
            if isinstance(value, dict)
        }
        clean_projects.append(
            {
                "key": key,
                "name": name,
                "created_at": str(entry.get("created_at") or ""),
                "checklist": checklist,
                "inspections": inspections,
            }
        )
    version = payload.get("schema_version")
    return {
        "schema_version": version if isinstance(version, int) else SCHEMA_VERSION,
        "projects": clean_projects,
    }


def _recover_from_bad_file(path: Path, reason: str) -> None:
    backup = path.with_name(path.name + ".bak")
    try:
        shutil.copyfile(path, backup)
        backup_note = "copied to %s" % backup
    except OSError as exc:
        backup_note = "could not back up to %s (%s)" % (backup, exc.strerror or exc)
    warn("%s (%s); %s; continuing from an empty state" % (reason, path, backup_note))


def load_document(path: Path) -> Dict[str, Any]:
    """Load the store, warning exactly once and recovering from bad bytes."""
    try:
        raw = path.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
        # Nothing saved yet, or the parent of the path is not a directory;
        # the save path reports that case with the resolved path in the message.
        return empty_document()
    except OSError as exc:
        _recover_from_bad_file(path, "cannot read data file: %s" % (exc.strerror or exc))
        return empty_document()
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        _recover_from_bad_file(path, "data file is not valid JSON: %s" % exc)
        return empty_document()
    document = _normalize_document(payload)
    if document is None:
        _recover_from_bad_file(path, "data file is not a PermitPier document")
        return empty_document()
    return document


def save_document(path: Path, document: Dict[str, Any]) -> None:
    """Write to a temp file in the same directory, then os.replace it in place."""
    payload = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    temp_path: Optional[str] = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle_fd, temp_path = tempfile.mkstemp(
            prefix=".%s." % path.name, suffix=".tmp", dir=str(path.parent)
        )
        with os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
        temp_path = None
    except OSError as exc:
        raise PermitPierError(
            "cannot write data file %s: %s" % (path, exc.strerror or exc)
        ) from exc
    finally:
        if temp_path is not None:
            with contextlib.suppress(OSError):
                os.unlink(temp_path)


# --------------------------------------------------------------------------- #
# Project registry helpers
# --------------------------------------------------------------------------- #


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "project"


def known_project_keys(document: Dict[str, Any]) -> List[str]:
    return [project["key"] for project in document["projects"]]


def known_keys_text(document: Dict[str, Any]) -> str:
    keys = known_project_keys(document)
    if not keys:
        return "none yet - create one with `permitpier project new <name>`"
    return ", ".join(keys)


def require_project(document: Dict[str, Any], key: Optional[str]) -> Dict[str, Any]:
    if not key:
        raise PermitPierError(
            "no project given - pass --project KEY (known projects: %s)"
            % known_keys_text(document)
        )
    wanted = key.strip()
    for project in document["projects"]:
        if project["key"] == wanted:
            return project
    raise PermitPierError(
        "unknown project '%s' - known projects: %s" % (wanted, known_keys_text(document))
    )


def build_checklist() -> List[Dict[str, Any]]:
    return [
        {"item_id": item.item_id, "title": item.title, "done": False, "done_at": None}
        for item in CHECKLIST_TEMPLATE
    ]


def create_project(document: Dict[str, Any], raw_name: str) -> Dict[str, Any]:
    name = " ".join(raw_name.split())
    if not name:
        raise PermitPierError("project name is required - nothing was saved")
    key = slugify(name)
    for existing in document["projects"]:
        if existing["key"] == key or existing["name"].strip().lower() == name.lower():
            raise PermitPierError(
                "project '%s' already exists with key %s - nothing was saved"
                % (existing["name"], existing["key"])
            )
    project = {
        "key": key,
        "name": name,
        "created_at": utc_now_iso(),
        "checklist": build_checklist(),
        "inspections": {},
    }
    document["projects"].append(project)
    return project


def checklist_counts(project: Dict[str, Any]) -> Tuple[int, int]:
    items = project.get("checklist", [])
    done = sum(1 for item in items if item.get("done"))
    return done, len(items)


def inspection_counts(project: Dict[str, Any]) -> Tuple[int, int]:
    signed = project.get("inspections", {})
    count = sum(1 for stage in INSPECTION_STAGES if stage.stage_key in signed)
    return count, len(INSPECTION_STAGES)


def toggle_checklist_item(project: Dict[str, Any], item_id: int) -> Dict[str, Any]:
    items = project.get("checklist", [])
    if not items:
        raise PermitPierError("no checklist items for this project - recreate the project")
    valid_range = len(items)
    if not 1 <= item_id <= valid_range:
        raise PermitPierError(
            "item must be between 1 and %d (got %d) - nothing was saved"
            % (valid_range, item_id)
        )
    for item in items:
        if item["item_id"] == item_id:
            item["done"] = not item.get("done")
            item["done_at"] = utc_now_iso() if item["done"] else None
            return item
    raise PermitPierError(
        "item must be between 1 and %d (got %d) - nothing was saved"
        % (valid_range, item_id)
    )


def require_stage(stage_key: str) -> InspectionStage:
    wanted = stage_key.strip().lower()
    for stage in INSPECTION_STAGES:
        if stage.stage_key == wanted:
            return stage
    raise PermitPierError(
        "unknown stage '%s' - valid stages: %s"
        % (stage_key, ", ".join(stage.stage_key for stage in INSPECTION_STAGES))
    )


def require_zone(zone_key: str) -> TidalZone:
    wanted = zone_key.strip().lower()
    for zone in TIDAL_ZONES:
        if zone.zone_key == wanted:
            return zone
    raise PermitPierError(
        "unknown zone '%s' - valid zones: %s"
        % (zone_key, ", ".join(zone.zone_key for zone in TIDAL_ZONES))
    )


# --------------------------------------------------------------------------- #
# Human renderers: aligned columns, box-drawing rules, compact rows
# --------------------------------------------------------------------------- #


def project_summary(project: Dict[str, Any]) -> Dict[str, Any]:
    done, total = checklist_counts(project)
    signed, signed_total = inspection_counts(project)
    return {
        "key": project["key"],
        "name": project["name"],
        "created_at": project.get("created_at", ""),
        "checklist_done": done,
        "checklist_total": total,
        "inspections_signed": signed,
        "inspections_total": signed_total,
    }


ROW_CHROME = (
    len(" - ")
    + len("  \u00b7 ")
    + len("checklist 8/8")
    + len(" \u00b7 ")
    + len("inspections 5/5")
)


def render_project_list(projects: Sequence[Dict[str, Any]]) -> None:
    if not projects:
        emit("No projects yet - nothing saved")
        emit(rule())
        emit("hint   : permitpier project new <name>")
        emit('example: permitpier project new "Bay Dock"')
        return
    summaries = [project_summary(project) for project in projects]
    key_width = min(24, max(len(row["key"]) for row in summaries))
    name_budget = max(12, RULE_WIDTH - key_width - ROW_CHROME)
    name_width = min(name_budget, max(len(row["name"]) for row in summaries))
    emit("Projects - %d" % len(summaries))
    emit(rule())
    for row in summaries:
        emit(
            ("%s - %s  \u00b7 checklist %d/%d \u00b7 inspections %d/%d"
             % (
                 fit(row["key"], key_width).ljust(key_width),
                 fit(row["name"], name_width).ljust(name_width),
                 row["checklist_done"],
                 row["checklist_total"],
                 row["inspections_signed"],
                 row["inspections_total"],
             )).rstrip()
        )
    emit(rule())
    emit("hint: permitpier project new <name>")


def render_checklist(project: Dict[str, Any]) -> None:
    done, total = checklist_counts(project)
    signed, signed_total = inspection_counts(project)
    emit("%s (%s) - checklist" % (fit(project["name"], 52), project["key"]))
    emit(rule())
    items = project.get("checklist", [])
    if not items:
        emit("No checklist items - recreate the project")
        emit(rule())
        emit("hint: permitpier project new <name>")
        return
    for item in items:
        mark = "[x]" if item.get("done") else "[ ]"
        emit("  %d. %s %s" % (item["item_id"], mark, fit(item["title"], 66)))
    emit(rule())
    emit(
        "%d of %d done \u00b7 inspections %d of %d signed"
        % (done, total, signed, signed_total)
    )
    emit("hint: permitpier checklist toggle <item> --project %s" % project["key"])


def render_zone_table() -> None:
    header = ("KEY", "ZONE", "SETBACK", "NOTE")
    rows = [
        (zone.zone_key, zone.name, "%.1f m" % zone.setback_m, zone.note)
        for zone in TIDAL_ZONES
    ]
    widths = [
        max(len(header[column]), *(len(row[column]) for row in rows))
        for column in range(len(header))
    ]
    emit("Tidal zone setback reference - %d zones" % len(TIDAL_ZONES))
    emit(rule(char=HEADER_RULE_CHAR))
    emit(join_row(header, widths))
    emit(rule())
    for row in rows:
        emit(join_row(row, widths))
    emit(rule())
    for line in ZONE_DISCLAIMER:
        emit(line)


def render_zone_detail(zone: TidalZone) -> None:
    emit("%s - %s" % (zone.zone_key, zone.name))
    emit(rule())
    emit("  setback : %.1f m" % zone.setback_m)
    emit("  note    : %s" % zone.note)
    emit(rule())
    for line in ZONE_DISCLAIMER:
        emit(line)


def inspection_rows(project: Dict[str, Any]) -> List[Dict[str, Any]]:
    signed = project.get("inspections", {})
    rows: List[Dict[str, Any]] = []
    for stage in INSPECTION_STAGES:
        record = signed.get(stage.stage_key) or {}
        status = "SIGNED" if stage.stage_key in signed else "PENDING"
        rows.append(
            {
                "stage_key": stage.stage_key,
                "title": stage.title,
                "order": stage.order,
                "status": status,
                "inspector": record.get("inspector"),
                "date": record.get("date"),
                "signed_at": record.get("signed_at"),
            }
        )
    return rows


def render_inspections(project: Dict[str, Any]) -> None:
    rows = inspection_rows(project)
    signed_count, signed_total = inspection_counts(project)
    emit("%s (%s) - inspections" % (fit(project["name"], 52), project["key"]))
    emit(rule())
    key_width = max(len(row["stage_key"]) for row in rows)
    title_width = max(len(row["title"]) for row in rows)
    for row in rows:
        marker = accent("[SIGNED ]") if row["status"] == "SIGNED" else "[PENDING]"
        detail = ""
        if row["status"] == "SIGNED":
            detail = "  - %s, %s" % (row["inspector"], row["date"])
        emit(
            ("  %d. %s  %s  %s%s"
             % (
                 row["order"],
                 row["stage_key"].ljust(key_width),
                 marker,
                 row["title"].ljust(title_width),
                 detail,
             )).rstrip()
        )
    emit(rule())
    emit("%d of %d signed" % (signed_count, signed_total))
    emit("hint: permitpier inspections signoff <stage> --project %s" % project["key"])


# --------------------------------------------------------------------------- #
# Inspection sign-off flow (interactive prompt, flags for scripted use)
# --------------------------------------------------------------------------- #


def prompt_line(label: str) -> Optional[str]:
    """Write the prompt to stderr so stdout stays clean for --json."""
    sys.stderr.write(label)
    sys.stderr.flush()
    line = sys.stdin.readline()
    if line == "":
        return None
    return line.strip()


def parse_iso_date(text: str) -> str:
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").date().isoformat()
    except ValueError as exc:
        raise PermitPierError(
            "date must be YYYY-MM-DD (got '%s') - nothing was saved" % text.strip()
        ) from exc


def ask_inspector(name_flag: Optional[str]) -> str:
    if name_flag is None:
        raw = prompt_line("Inspector name: ")
        name = (raw or "").strip()
    else:
        name = name_flag.strip()
    if not name:
        raise PermitPierError(
            "inspector name is required - nothing was saved "
            "(pass --inspector NAME for scripted use)"
        )
    return name


def ask_date(date_flag: Optional[str], scripted: bool) -> str:
    today = date.today().isoformat()
    if date_flag is not None:
        return parse_iso_date(date_flag)
    if scripted:
        return today
    raw = prompt_line("Date [YYYY-MM-DD] [%s]: " % today)
    if not raw:
        return today
    return parse_iso_date(raw)


def sign_off(
    project: Dict[str, Any],
    stage_key: str,
    name_flag: Optional[str],
    date_flag: Optional[str],
) -> Dict[str, Any]:
    stage = require_stage(stage_key)
    inspector = ask_inspector(name_flag)
    signed_date = ask_date(date_flag, scripted=name_flag is not None)
    inspections = project.setdefault("inspections", {})
    existing = inspections.get(stage.stage_key)
    if existing:
        note(
            "note: %s was already signed off by %s on %s - overwriting"
            % (
                stage.stage_key,
                existing.get("inspector", "an unnamed inspector"),
                existing.get("date", "an unknown date"),
            )
        )
    record = {
        "stage_key": stage.stage_key,
        "inspector": inspector,
        "date": signed_date,
        "signed_at": utc_now_iso(),
    }
    inspections[stage.stage_key] = record
    result = dict(record)
    result["stage"] = stage.title
    result["overwritten"] = bool(existing)
    signed_count, signed_total = inspection_counts(project)
    result["inspections_signed"] = signed_count
    result["inspections_total"] = signed_total
    return result


# --------------------------------------------------------------------------- #
# Command handlers: one function per command group
# --------------------------------------------------------------------------- #


def command_project(args: argparse.Namespace, data_path: Path, as_json: bool) -> int:
    action = getattr(args, "project_command", None)
    document = load_document(data_path)
    if action == "new":
        project = create_project(document, " ".join(args.name))
        save_document(data_path, document)
        if as_json:
            emit_json(project_summary(project))
            return EXIT_OK
        _, item_total = checklist_counts(project)
        signed, signed_total = inspection_counts(project)
        emit(
            "created project %s - %s (%d checklist items, %d of %d signed)"
            % (project["key"], project["name"], item_total, signed, signed_total)
        )
        emit("hint: permitpier checklist --project %s" % project["key"])
        return EXIT_OK
    projects = document["projects"]
    if as_json:
        emit_json([project_summary(project) for project in projects])
        return EXIT_OK
    render_project_list(projects)
    return EXIT_OK


def command_checklist(args: argparse.Namespace, data_path: Path, as_json: bool) -> int:
    action = getattr(args, "checklist_command", None)
    document = load_document(data_path)
    project = require_project(document, getattr(args, "project", None))
    if action == "toggle":
        item = toggle_checklist_item(project, args.item)
        save_document(data_path, document)
        done, total = checklist_counts(project)
        if as_json:
            payload = dict(item)
            payload.update({"project": project["key"], "done": done, "total": total})
            emit_json(payload)
            return EXIT_OK
        mark = "[x]" if item["done"] else "[ ]"
        emit(
            "toggled %d - %s %s \u00b7 %d of %d done"
            % (item["item_id"], mark, item["title"], done, total)
        )
        return EXIT_OK
    if as_json:
        emit_json(list(project.get("checklist", [])))
        return EXIT_OK
    render_checklist(project)
    return EXIT_OK


def command_zones(args: argparse.Namespace, as_json: bool) -> int:
    zone_key = getattr(args, "zone", None)
    if zone_key is not None:
        zone = require_zone(zone_key)
        if as_json:
            emit_json(
                {
                    "zone_key": zone.zone_key,
                    "name": zone.name,
                    "setback_m": zone.setback_m,
                    "note": zone.note,
                }
            )
            return EXIT_OK
        render_zone_detail(zone)
        return EXIT_OK
    if as_json:
        emit_json(
            [
                {
                    "zone_key": zone.zone_key,
                    "name": zone.name,
                    "setback_m": zone.setback_m,
                    "note": zone.note,
                }
                for zone in TIDAL_ZONES
            ]
        )
        return EXIT_OK
    render_zone_table()
    return EXIT_OK


def command_inspections(args: argparse.Namespace, data_path: Path, as_json: bool) -> int:
    action = getattr(args, "inspections_command", None)
    document = load_document(data_path)
    project = require_project(document, getattr(args, "project", None))
    if action == "signoff":
        result = sign_off(project, args.stage, args.inspector, args.date)
        save_document(data_path, document)
        if as_json:
            payload = {"project": project["key"]}
            payload.update(result)
            emit_json(payload)
            return EXIT_OK
        emit(
            "signed off %s - %s by %s on %s \u00b7 %d of %d signed"
            % (
                result["stage_key"],
                result["stage"],
                result["inspector"],
                result["date"],
                result["inspections_signed"],
                result["inspections_total"],
            )
        )
        return EXIT_OK
    if as_json:
        emit_json(inspection_rows(project))
        return EXIT_OK
    render_inspections(project)
    return EXIT_OK


def dispatch(args: argparse.Namespace) -> int:
    as_json = bool(getattr(args, "json_output", False))
    data_path = resolve_data_path(getattr(args, "data", None))
    command = getattr(args, "command", None)
    if command == "project":
        return command_project(args, data_path, as_json)
    if command == "checklist":
        return command_checklist(args, data_path, as_json)
    if command == "zones":
        return command_zones(args, as_json)
    if command == "inspections":
        return command_inspections(args, data_path, as_json)
    raise PermitPierError("no command given - see `permitpier --help`")


# --------------------------------------------------------------------------- #
# Argument parser: global --data / --json accepted before or after the command
# --------------------------------------------------------------------------- #

MAIN_DESCRIPTION = (
    "Dock building permit checklist, tidal zone setback reference and inspection\n"
    "sign-offs, kept in one JSON file on your own machine. No network, no account."
)

MAIN_EPILOG = """\
commands
  project      create and list dock projects
  checklist    show the eight-item dock permit checklist, toggle items
  zones        tidal zone setback reference table and single-zone lookup
  inspections  five-stage inspection list and sign-offs

data file
  --data PATH, then $PERMITPIER_DATA, then ~/.permitpier/data.json

exit codes
  0 success   1 user or data error   2 usage error

examples
  permitpier project new "Bay Dock"
  permitpier checklist toggle 3 --project bay-dock
  permitpier zones show high
  permitpier inspections signoff flotation --project bay-dock
  permitpier --json project list

setback values are a fixed reference table, not a code ruling.
"""

PROJECT_EPILOG = """\
syntax
  permitpier project new NAME [NAME ...]
  permitpier project list

example
  permitpier project new "Bay Dock"
"""

CHECKLIST_EPILOG = """\
syntax
  permitpier checklist --project KEY
  permitpier checklist toggle ITEM --project KEY

ITEM is the checklist line number, 1 to 8.

example
  permitpier checklist toggle 3 --project bay-dock
"""

ZONES_EPILOG = """\
syntax
  permitpier zones
  permitpier zones show ZONE

ZONE is one of: low, mid, high, splash, backshore.

example
  permitpier zones show high

setback values are a fixed reference table, not a code ruling.
"""

INSPECTIONS_EPILOG = """\
syntax
  permitpier inspections --project KEY
  permitpier inspections signoff STAGE --project KEY [--inspector NAME] [--date YYYY-MM-DD]

STAGE is one of: footings, framing, flotation, electrical, final.
Without --inspector / --date the command prompts, and the date prompt
defaults to today.

example
  permitpier inspections signoff flotation --project bay-dock --inspector "Dana Whitfield"
"""


def _global_flags() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--data",
        metavar="PATH",
        default=argparse.SUPPRESS,
        help="JSON data file to use (default: $PERMITPIER_DATA or ~/.permitpier/data.json)",
    )
    parent.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        default=argparse.SUPPRESS,
        help="print exactly one JSON document on stdout, for scripts",
    )
    return parent


def _project_flag() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--project",
        metavar="KEY",
        default=argparse.SUPPRESS,
        help="project key, e.g. bay-dock",
    )
    return parent


def _add_command(
    subparsers: Any,
    name: str,
    help_text: str,
    description: str,
    epilog: str,
    parents: Sequence[argparse.ArgumentParser],
) -> argparse.ArgumentParser:
    return subparsers.add_parser(
        name,
        help=help_text,
        description=description,
        epilog=epilog,
        parents=list(parents),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )


def build_parser() -> argparse.ArgumentParser:
    common = _global_flags()
    project_flag = _project_flag()
    parser = argparse.ArgumentParser(
        prog=PROG,
        description=MAIN_DESCRIPTION,
        epilog=MAIN_EPILOG,
        parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version", action="version", version="%s %s" % (PROG, __version__)
    )
    subparsers = parser.add_subparsers(dest="command", metavar="<command>")

    project_parser = _add_command(
        subparsers,
        "project",
        "create and list dock projects",
        "Create a dock project, or list every project with its counts.",
        PROJECT_EPILOG,
        [common],
    )
    project_actions = project_parser.add_subparsers(dest="project_command", metavar="<action>")
    new_parser = _add_command(
        project_actions,
        "new",
        "create a project and seed its eight checklist items",
        "Create a project from a name and seed its eight-item dock permit checklist.",
        (
            "syntax\n"
            "  permitpier project new NAME [NAME ...]\n"
            "\n"
            "example\n"
            '  permitpier project new "Bay Dock"\n'
        ),
        [common],
    )
    new_parser.add_argument(
        "name", nargs="+", metavar="NAME", help="project name, e.g. Bay Dock"
    )
    _add_command(
        project_actions,
        "list",
        "list every project with checklist and inspection counts",
        "List every project with its checklist and inspection counts.",
        "syntax\n  permitpier project list\n\nexample\n  permitpier project list --json\n",
        [common],
    )

    checklist_parser = _add_command(
        subparsers,
        "checklist",
        "show the eight-item dock permit checklist, toggle items",
        "Show the project's eight-item dock permit checklist.",
        CHECKLIST_EPILOG,
        [common, project_flag],
    )
    checklist_actions = checklist_parser.add_subparsers(
        dest="checklist_command", metavar="<action>"
    )
    toggle_parser = _add_command(
        checklist_actions,
        "toggle",
        "flip one checklist item and save immediately",
        "Flip one checklist item between done and not done, and save it.",
        (
            "syntax\n"
            "  permitpier checklist toggle ITEM --project KEY\n"
            "\n"
            "ITEM is the checklist line number, 1 to 8.\n"
            "\n"
            "example\n"
            "  permitpier checklist toggle 3 --project bay-dock\n"
        ),
        [common, project_flag],
    )
    toggle_parser.add_argument(
        "item", type=int, metavar="ITEM", help="checklist item number, 1 to 8"
    )

    zones_parser = _add_command(
        subparsers,
        "zones",
        "tidal zone setback reference table",
        "Print the five-zone tidal setback reference table.",
        ZONES_EPILOG,
        [common],
    )
    zones_actions = zones_parser.add_subparsers(dest="zones_command", metavar="<action>")
    show_parser = _add_command(
        zones_actions,
        "show",
        "print one tidal zone's setback and note",
        "Print one tidal zone's name, setback distance and note.",
        (
            "syntax\n"
            "  permitpier zones show ZONE\n"
            "\n"
            "ZONE is one of: low, mid, high, splash, backshore.\n"
            "\n"
            "example\n"
            "  permitpier zones show high\n"
        ),
        [common],
    )
    show_parser.add_argument(
        "zone", metavar="ZONE", help="zone key: low, mid, high, splash, backshore"
    )

    inspections_parser = _add_command(
        subparsers,
        "inspections",
        "five-stage inspection list and sign-offs",
        "List the five fixed dock inspection stages in order.",
        INSPECTIONS_EPILOG,
        [common, project_flag],
    )
    inspections_actions = inspections_parser.add_subparsers(
        dest="inspections_command", metavar="<action>"
    )
    signoff_parser = _add_command(
        inspections_actions,
        "signoff",
        "record an inspector name and date for one stage",
        "Record the inspector name and date for one inspection stage.",
        INSPECTIONS_EPILOG,
        [common, project_flag],
    )
    signoff_parser.add_argument(
        "stage",
        metavar="STAGE",
        help="stage key: footings, framing, flotation, electrical, final",
    )
    signoff_parser.add_argument(
        "--inspector", metavar="NAME", default=None, help="inspector name (skips the prompt)"
    )
    signoff_parser.add_argument(
        "--date", metavar="YYYY-MM-DD", default=None, help="sign-off date (default: today)"
    )
    return parser


# --------------------------------------------------------------------------- #
# Entry point: deterministic exit codes, no tracebacks
# --------------------------------------------------------------------------- #


def main(argv: Optional[Sequence[str]] = None) -> int:
    _configure_streams()
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if getattr(args, "command", None) is None:
        parser.print_help()
        return EXIT_OK
    try:
        return dispatch(args)
    except PermitPierError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return EXIT_USER
    except BrokenPipeError:
        with contextlib.suppress(OSError):
            sys.stdout.close()
        return EXIT_OK
    except KeyboardInterrupt:
        sys.stderr.write("\ninterrupted - nothing was saved\n")
        return EXIT_USER
    except Exception as exc:  # the CLI contract forbids tracebacks
        if os.environ.get("PERMITPIER_DEBUG"):
            raise
        sys.stderr.write("error: unexpected failure: %s\n" % exc)
        return EXIT_USER


if __name__ == "__main__":
    sys.exit(main())
