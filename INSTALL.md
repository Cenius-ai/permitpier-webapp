# Installing PermitPier

PermitPier is a single Python file with no third-party dependencies. Setup
installs one console command and exits; nothing runs in the background.

## Prerequisites (system level — install these yourself)

- **Python 3.8 or newer** with `pip`. Check with `python3 --version` and
  `python3 -m pip --version`.
- That's it. No database server, no compiler toolchain, no Node, no Docker.

If your operating system marks the system Python as "externally managed"
(Debian 12+, recent Ubuntu, Homebrew on macOS), use a virtual environment first:

```bash
python3 -m venv .venv
. .venv/bin/activate
```

then continue with the steps below.

## Step 1 — run the installer

```bash
bash install.sh
```

It upgrades `pip`/`setuptools`/`wheel`, runs `pip install --no-build-isolation -e .`,
verifies the module imports, prints the next commands, and **exits**. It is safe
to re-run. There is no migrate step and no seed step: PermitPier creates its data
file on first use.

## Step 2 — check it is installed

```bash
permitpier --version
permitpier --help
```

If the `permitpier` command is not on your `PATH` (a `--user` install), run the
file directly instead — it is the same program:

```bash
python3 permitpier.py --help
```

## Step 3 — run the offline demo (optional, recommended)

```bash
bash demo.sh
```

Creates two sample projects inside `.demo-data/` and walks every command,
including two deliberate error cases with exit code 1. Your real data file is not
touched.

## Step 4 — use it

```bash
permitpier project new "Bay Dock"
permitpier checklist --project bay-dock
permitpier checklist toggle 1 --project bay-dock
permitpier zones
permitpier inspections signoff footings --project bay-dock --inspector "Dana Whitfield"
```

Data lives at `~/.permitpier/data.json` unless you pass `--data PATH` or set
`$PERMITPIER_DATA`.

## Step 5 — run the tests (optional)

```bash
python3 -m pip install -r requirements-dev.txt   # pytest==8.3.4
python3 -m pytest
```

## Uninstall

```bash
python3 -m pip uninstall permitpier
rm -rf ~/.permitpier        # only if you also want to delete your data file
```

## Troubleshooting

| symptom | fix |
| --- | --- |
| `permitpier: command not found` | run `python3 permitpier.py ...`, or activate the venv you installed into |
| `error: externally-managed-environment` | create and activate a venv (see Prerequisites), then re-run `bash install.sh` |
| `error: cannot write data file /path/data.json: ...` | the line names the resolved path; pass `--data` to a writable location or fix the directory permissions |
| `warning: data file is not valid JSON ... copied to <file>.bak` | your data file was unreadable or corrupt; the bad bytes are kept next to it, the tool continued from an empty state |
| `error: unknown project 'x'` | the line lists known project keys; `permitpier project list` shows them all |
