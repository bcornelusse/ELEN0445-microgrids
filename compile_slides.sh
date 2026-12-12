#!/usr/bin/env bash
# Compile the Beamer slide decks of ELEN0445 and summarize problems.
#
# Usage:
#   ./compile_slides.sh                 # compile every deck in slides/
#   ./compile_slides.sh 5_dcdc_rectifiers_and_chargers opt_2_RT   # only these decks
#   ./compile_slides.sh --keep-aux ...  # do not clean auxiliary files
#
# For each deck slides/<deck>/<deck>.tex, the PDF is written next to it and the
# full LaTeX log is copied to slides/_build_logs/<deck>.log (ignored by git via *.log).
# Works with the bash 3.2 shipped with macOS.

set -u

ROOT="$(cd "$(dirname "$0")" && pwd)"
SLIDES="$ROOT/slides"
LOGDIR="$SLIDES/_build_logs"
KEEP_AUX=0

DECKS=()
for arg in "$@"; do
  case "$arg" in
    --keep-aux) KEEP_AUX=1 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) DECKS+=("${arg%/}") ;;
  esac
done

if [ ${#DECKS[@]} -eq 0 ]; then
  for dir in "$SLIDES"/*/; do
    name="$(basename "$dir")"
    [ -f "$dir/$name.tex" ] && DECKS+=("$name")
  done
fi

command -v latexmk >/dev/null 2>&1 || { echo "latexmk not found (install MacTeX / TeX Live)"; exit 1; }
mkdir -p "$LOGDIR"

n_ok=0; n_fail=0
summary=""

for deck in "${DECKS[@]}"; do
  dir="$SLIDES/$deck"
  tex="$deck.tex"
  if [ ! -f "$dir/$tex" ]; then
    summary="$summary$(printf '%-40s %s' "$deck" 'MISSING (no slides/<deck>/<deck>.tex)')\n"
    n_fail=$((n_fail+1)); continue
  fi
  printf '=== %s ... ' "$deck"
  start=$(date +%s)
  (cd "$dir" && latexmk -pdf -interaction=nonstopmode -file-line-error "$tex" >/dev/null 2>&1)
  status=$?
  secs=$(( $(date +%s) - start ))
  log="$dir/$deck.log"
  errors=0; overfull=0; undef=0
  if [ -f "$log" ]; then
    cp "$log" "$LOGDIR/$deck.log"
    errors=$(grep -cE '^(!|.*:[0-9]+: )' "$log")
    overfull=$(grep -c '^Overfull' "$log")
    undef=$(grep -cE 'undefined|Undefined control sequence' "$log")
  fi
  if [ $status -eq 0 ] && [ "$errors" -eq 0 ]; then
    result="OK"; n_ok=$((n_ok+1))
  else
    result="FAIL"; n_fail=$((n_fail+1))
  fi
  echo "$result (${secs}s)"
  summary="$summary$(printf '%-40s %-5s errors=%-3s overfull=%-3s undefined=%-3s' "$deck" "$result" "$errors" "$overfull" "$undef")\n"
  if [ "$result" = "FAIL" ] && [ -f "$log" ]; then
    echo "    First errors (full log: slides/_build_logs/$deck.log):"
    grep -nE -A2 '^(!|.*:[0-9]+: )' "$log" | head -n 12 | sed 's/^/    /'
  fi
  if [ $KEEP_AUX -eq 0 ]; then
    (cd "$dir" && latexmk -c "$tex" >/dev/null 2>&1; \
      rm -f "$deck.bbl" "$deck.bcf" "$deck.run.xml" "$deck.blg" "$deck.nav" "$deck.snm" "$deck.vrb")
  fi
done

echo
echo "Summary"
printf "$summary"
echo "$n_ok OK, $n_fail failed. Logs in slides/_build_logs/"
[ $n_fail -eq 0 ]
