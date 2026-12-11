# PermitPier — complete Full-stack app command-line tool example app

This repository contains the complete source for **PermitPier**, an open-source command-line tool built with Full-stack app. PermitPier is a single-file, standard-library-only Python command-line tool for dock building permits. Everything PermitPier needs to run is here — code, seed data, install scripts. Apache-2.0-licensed — use PermitPier commercially, self-host it, or [remix PermitPier on cenius.ai](https://cenius.ai/marketplace/p/permitpier?ref=gh&utm_campaign=permitpier-webapp) to make it yours.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/permitpier?ref=gh&utm_campaign=permitpier-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/permitpier?ref=gh&utm_campaign=permitpier-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![PermitPier demo — command-line tool built with Full-stack app](.github/media/hero.gif)

📽 **[Demo video on cenius.ai](https://cenius.ai/marketplace/p/permitpier?ref=gh&utm_campaign=permitpier-webapp)** — the complete run-through · [MP4](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="PermitPier command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="PermitPier command-line tool screenshot 2"/>

## Architecture

`install.sh` provisions dependencies and seeds demo data so the app starts with something real to explore. The Full-stack app codebase (34 files) is self-contained — no external services needed to evaluate it. Top-level layout: `examples/`, `tests/`. For environment-specific setup, see [`INSTALL.md`](INSTALL.md).

## Features

- Dock building permit checklist
- Tidal zone setback reference table
- Inspection stage sign-offs
- Data file control and machine-readable output

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

A walkthrough of every command, with the output each one produces.

### The screen you start on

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

### The checklist (8 fixed items)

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

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### What does it take to self-host PermitPier?

Everything you need ships in this repo: clone it, run `./install.sh` to install dependencies and seed demo data, then follow [`INSTALL.md`](INSTALL.md) to start it. No external services required.

### Can I remove the PermitPier name and use my own?

White-labeling is supported: fork the MIT-licensed source and rebrand it yourself, or use [cenius.ai](https://cenius.ai/marketplace/p/permitpier?ref=gh&utm_campaign=permitpier-webapp) to make changes in a guided workspace — platform modifications come with full rebrand rights.

### Does the PermitPier license allow commercial use?

The code is under the Apache-2.0 license, which allows commercial use without restriction. You can build, sell, and deploy it freely. Full text: [LICENSE](LICENSE).

### What technologies are in PermitPier's stack?

Full-stack app end-to-end. Every file you need to run the app is here in this repository — code, configuration, seed data. Highlights include dock building permit checklist.

### Is PermitPier editable without a developer?

Open it on [cenius.ai](https://cenius.ai/marketplace/p/permitpier?ref=gh&utm_campaign=permitpier-webapp) and describe the changes you want in plain English — the platform modifies the app and gives you a new, downloadable build.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/permitpier?ref=gh&utm_campaign=permitpier-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix PermitPier on the marketplace](https://cenius.ai/marketplace/p/permitpier?ref=gh&utm_campaign=permitpier-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
