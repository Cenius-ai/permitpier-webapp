# Using PermitPier

A walkthrough of every command, with the output each one produces.

## The screen you start on

```console
$ permitpier project list
No projects yet - nothing saved
──────────────────────────────────────────────────────────────────────────────
hint   : permitpier project new <name>
example: permitpier project new "Bay Dock"
```

Everything is per project, so start with one:

```console
$ permitpier project new "Bay Dock"
created project bay-dock - Bay Dock (8 checklist items, 0 of 5 signed)
hint: permitpier checklist --project bay-dock
```

The key (`bay-dock`) is a slug of the name; use it with `--project` everywhere
else. A duplicate name in any capitalisation is refused with exit code 1, and
nothing is written.

## The checklist (8 fixed items)

```console
$ permitpier checklist --project bay-dock
Bay Dock (bay-dock) - checklist
──────────────────────────────────────────────────────────────────────────────
  1. [ ] Site plan showing dock location and dimensions
  2. [ ] Proof of riparian or littoral ownership
  3. [ ] Piling, anchor and fastener specification
  4. [ ] Deck load and flotation calculations
  5. [ ] Setback distance to the tidal zone line
  6. [ ] Erosion and sediment control plan
  7. [ ] Electrical and utility routing approval
  8. [ ] Neighbour notice and harbourmaster sign-off
──────────────────────────────────────────────────────────────────────────────
0 of 8 done · inspections 0 of 5 signed
hint: permitpier checklist toggle <item> --project bay-dock
```

Toggle an item — it is saved immediately, with a `done_at` timestamp, and
survives the next run:

```console
$ permitpier checklist toggle 3 --project bay-dock
toggled 3 - [x] Piling, anchor and fastener specification · 1 of 8 done
```

Out-of-range items are refused and change nothing:

```console
$ permitpier checklist toggle 9 --project bay-dock
error: item must be between 1 and 8 (got 9) - nothing was saved
$ echo $?
1
```

## The tidal zone reference table

```console
$ permitpier zones
Tidal zone setback reference - 5 zones
══════════════════════════════════════════════════════════════════════════════
KEY        ZONE                SETBACK  NOTE
──────────────────────────────────────────────────────────────────────────────
low        Low intertidal      3.0 m    Sand flats, sheltered; clears eelgrass beds
mid        Mid intertidal      6.0 m    Mixed sand and gravel; stake above eelgrass
high       High intertidal     9.5 m    Cobble and rock; line above the wrack mark
splash     Splash and spray    15.0 m   Wave-exposed shore; individual review
backshore  Backshore and dune  30.0 m   Above the tide line; dune crest buffer
──────────────────────────────────────────────────────────────────────────────
reference only: setback values are a fixed reference table, not a code ruling.
verify against your local regulations and survey before you build.
```

Single zone:

```console
$ permitpier zones show high
high - High intertidal
──────────────────────────────────────────────────────────────────────────────
  setback : 9.5 m
  note    : Cobble and rock; line above the wrack mark
──────────────────────────────────────────────────────────────────────────────
reference only: setback values are a fixed reference table, not a code ruling.
verify against your local regulations and survey before you build.
```

An unknown key lists the five valid keys and exits 1. The zone table works with
no data file at all — it is an in-code constant, not a lookup service.

## Inspection sign-offs (5 fixed stages)

```console
$ permitpier inspections --project bay-dock
Bay Dock (bay-dock) - inspections
──────────────────────────────────────────────────────────────────────────────
  1. footings    [PENDING]  Footings
  2. framing     [PENDING]  Framing & Deck
  3. flotation   [PENDING]  Flotation
  4. electrical  [PENDING]  Electrical & Utilities
  5. final       [PENDING]  Final
──────────────────────────────────────────────────────────────────────────────
0 of 5 signed
hint: permitpier inspections signoff <stage> --project bay-dock
```

Sign one off. Interactively, it prompts; the date prompt defaults to today:

```console
$ permitpier inspections signoff flotation --project bay-dock
Inspector name: Dana Whitfield
Date [YYYY-MM-DD] [2026-05-18]:
signed off flotation - Flotation by Dana Whitfield on 2026-05-18 · 1 of 5 signed
```

Or non-interactively, for a script at the dock office:

```console
$ permitpier inspections signoff footings --project bay-dock \
    --inspector "Dana Whitfield" --date 2026-05-02
signed off footings - Footings by Dana Whitfield on 2026-05-02 · 2 of 5 signed
```

An empty inspector name is refused and nothing is written (exit 1). Re-signing an
already signed stage prints a one-line notice on stderr and replaces the
inspector and date:

```console
$ permitpier inspections signoff footings --project bay-dock --inspector "Marisol Vega"
note: footings was already signed off by Dana Whitfield on 2026-05-02 - overwriting
signed off footings - Footings by Marisol Vega on 2026-05-18 · 2 of 5 signed
```

## Everything at a glance

```console
$ permitpier project list
Projects - 3
──────────────────────────────────────────────────────────────────────────────
bay-dock           - Bay Dock            · checklist 6/8 · inspections 4/5
kelp-point-landing - Kelp Point Landing  · checklist 3/8 · inspections 2/5
gull-rock-pier     - Gull Rock Pier      · checklist 0/8 · inspections 0/5
──────────────────────────────────────────────────────────────────────────────
hint: permitpier project new <name>
```

## Scripting

```console
$ permitpier --json project list
[
  {
    "key": "bay-dock",
    "name": "Bay Dock",
    "created_at": "2026-05-18T09:14:02Z",
    "checklist_done": 6,
    "checklist_total": 8,
    "inspections_signed": 4,
    "inspections_total": 5
  }
]
```

`--json` works for `project list`, `checklist`, `zones`, `zones show`,
`inspections` and `inspections signoff`. Errors keep stdout empty and go to
stderr as one line with exit code 1 — safe for `| jq`.

## Where the data lives

`~/.permitpier/data.json`, unless you pass `--data PATH` or set
`$PERMITPIER_DATA`. It is plain, readable JSON with a `schema_version` field, it
is written atomically, and a corrupt file is backed up to `<file>.bak` with one
warning instead of crashing. Because it is the only store, its OS permissions are
the only access control — this is a single-user laptop tool.
