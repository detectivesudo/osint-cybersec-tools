#!/usr/bin/env bash
set -euo pipefail
LC_ALL=C
export LC_ALL

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Manipulate and filter wordlists using standard Unix tools.

Options:
  -i FILE       Input wordlist (default: stdin)
  -o FILE       Output file (default: stdout)
  -d            Deduplicate lines
  -s            Sort alphabetically
  -l MIN:MAX    Filter lines by length range (e.g. 8:16)
  -u            Convert to uppercase
  -L            Convert to lowercase
  -c CHAR       Keep only lines containing CHAR
  -x PATTERN    Exclude lines matching grep pattern
  -m N          Limit output to first N lines
  -S            Print stats only (total, unique, avg length)
  -h            Show this help

Examples:
  $(basename "$0") -i rockyou.txt -d -s -l 8:16 -o filtered.txt
  cat hashes.txt | $(basename "$0") -d -s
  $(basename "$0") -i words.txt -S
EOF
    exit 0
}

INPUT=""
OUTPUT=""
DO_DEDUP=false
DO_SORT=false
LENGTH_MIN=""
LENGTH_MAX=""
DO_UPPER=false
DO_LOWER=false
FILTER_CHAR=""
EXCLUDE_PAT=""
LIMIT=""
STATS_ONLY=false

while getopts "i:o:dsl:uLc:x:m:Sh" opt; do
    case "$opt" in
        i) INPUT="$OPTARG" ;;
        o) OUTPUT="$OPTARG" ;;
        d) DO_DEDUP=true ;;
        s) DO_SORT=true ;;
        l)
            LENGTH_MIN="${OPTARG%%:*}"
            LENGTH_MAX="${OPTARG##*:}"
            ;;
        u) DO_UPPER=true ;;
        L) DO_LOWER=true ;;
        c) FILTER_CHAR="$OPTARG" ;;
        x) EXCLUDE_PAT="$OPTARG" ;;
        m) LIMIT="$OPTARG" ;;
        S) STATS_ONLY=true ;;
        h) usage ;;
        *) echo "Run with -h for usage." >&2; exit 2 ;;
    esac
done

if [[ -n "$INPUT" && ! -f "$INPUT" ]]; then
    echo "Error: input file not found: $INPUT" >&2
    exit 2
fi

read_input() {
    if [[ -n "$INPUT" ]]; then
        cat "$INPUT"
    else
        cat
    fi
}

if $STATS_ONLY; then
    read_input | awk '
    { total++; chars += length($0) }
    !seen[$0]++ { unique++ }
    END {
        printf "Total lines:  %d\n", total
        printf "Unique lines: %d\n", unique
        printf "Avg length:   %.1f\n", (total > 0) ? chars/total : 0
    }'
    exit 0
fi

# Each stage passes data through unchanged (cat) when its flag is unset,
# so the whole run is one streaming pipeline with no buffering in bash.
filter_length() {
    if [[ -n "$LENGTH_MIN" || -n "$LENGTH_MAX" ]]; then
        awk -v mn="${LENGTH_MIN:-0}" -v mx="${LENGTH_MAX:-99999}" 'length >= mn && length <= mx'
    else
        cat
    fi
}

filter_char() {
    if [[ -n "$FILTER_CHAR" ]]; then grep -F -- "$FILTER_CHAR" || true; else cat; fi
}

filter_exclude() {
    if [[ -n "$EXCLUDE_PAT" ]]; then grep -Ev -- "$EXCLUDE_PAT" || true; else cat; fi
}

convert_case() {
    if $DO_LOWER; then
        tr '[:upper:]' '[:lower:]'
    elif $DO_UPPER; then
        tr '[:lower:]' '[:upper:]'
    else
        cat
    fi
}

sort_dedup() {
    if $DO_DEDUP; then
        sort -u
    elif $DO_SORT; then
        sort
    else
        cat
    fi
}

limit_lines() {
    # awk instead of head so upstream stages don't get SIGPIPE under pipefail.
    if [[ -n "$LIMIT" ]]; then awk -v n="$LIMIT" 'NR <= n'; else cat; fi
}

run_pipeline() {
    read_input | filter_length | filter_char | filter_exclude | convert_case | sort_dedup | limit_lines
}

if [[ -n "$OUTPUT" ]]; then
    run_pipeline > "$OUTPUT"
    echo "Written to $OUTPUT" >&2
else
    run_pipeline
fi
