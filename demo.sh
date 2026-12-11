#!/usr/bin/env bash
# PermitPier offline demo: builds two dock permit packages from an empty data
# file, walks the checklist, prints the tidal zone table and signs off two
# inspection stages. Non-interactive and fully offline - safe to re-run.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
DATA="${DEMO_DATA:-$PWD/.demo-data/data.json}"
CLI=("$PYTHON" permitpier.py --data "$DATA")

# Fresh state every run, in its own demo file - the demo never touches your
# real ~/.permitpier/data.json.
rm -f "$DATA" "$DATA.bak"
rmdir .demo-data 2>/dev/null || true

say() { printf '\n$ %s\n' "$*"; }

say 'permitpier project new "Bay Dock"'
"${CLI[@]}" project new "Bay Dock"

say 'permitpier project new "Kelp Point Landing"'
"${CLI[@]}" project new "Kelp Point Landing"

say 'permitpier project list'
"${CLI[@]}" project list

say 'permitpier checklist --project bay-dock'
"${CLI[@]}" checklist --project bay-dock

for item in 1 3 5; do
  say "permitpier checklist toggle $item --project bay-dock"
  "${CLI[@]}" checklist toggle "$item" --project bay-dock
done

say 'permitpier checklist --project bay-dock'
"${CLI[@]}" checklist --project bay-dock

say 'permitpier zones'
"${CLI[@]}" zones

say 'permitpier zones show high'
"${CLI[@]}" zones show high

say 'permitpier inspections signoff footings --project bay-dock --inspector "Dana Whitfield"'
"${CLI[@]}" inspections signoff footings --project bay-dock --inspector "Dana Whitfield"

say 'permitpier inspections signoff flotation --project kelp-point-landing --inspector "Marisol Vega" --date 2026-05-18'
"${CLI[@]}" inspections signoff flotation --project kelp-point-landing \
  --inspector "Marisol Vega" --date 2026-05-18

say 'permitpier inspections signoff footings --project kelp-point-landing --inspector "Marisol Vega" --date 2026-05-02'
"${CLI[@]}" inspections signoff footings --project kelp-point-landing \
  --inspector "Marisol Vega" --date 2026-05-02

say 'permitpier inspections --project bay-dock'
"${CLI[@]}" inspections --project bay-dock

say 'permitpier inspections --project kelp-point-landing'
"${CLI[@]}" inspections --project kelp-point-landing

say 'permitpier project list'
"${CLI[@]}" project list

say 'permitpier --json project list'
"${CLI[@]}" --json project list

say 'permitpier checklist toggle 9 --project bay-dock   # out of range, exits 1'
set +e
"${CLI[@]}" checklist toggle 9 --project bay-dock
out_of_range=$?
set -e
printf 'exit code: %d\n' "$out_of_range"
if [ "$out_of_range" -ne 1 ]; then
  echo "demo failed: an out-of-range item must exit 1" >&2
  exit 1
fi

say 'permitpier zones show swamp   # unknown zone, exits 1'
set +e
"${CLI[@]}" zones show swamp
unknown_zone=$?
set -e
printf 'exit code: %d\n' "$unknown_zone"
if [ "$unknown_zone" -ne 1 ]; then
  echo "demo failed: an unknown zone must exit 1" >&2
  exit 1
fi

printf '\ndemo complete - data written to %s\n' "$DATA"
