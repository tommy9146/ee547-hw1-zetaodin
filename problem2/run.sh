#!/bin/bash
set -euo pipefail

if [ $# -ne 2 ]; then
  echo "Usage: $0 <query_file> <output_directory>"
  exit 1
fi

INPUT_FILE="$1"
OUTPUT_DIR="$2"

if [ ! -f "$INPUT_FILE" ]; then
  echo "Error: Input file $INPUT_FILE does not exist"
  exit 1
fi

mkdir -p "$OUTPUT_DIR"

# realpath fallback
abspath() {
  local target="$1"
  if [ -d "$target" ]; then
    (cd "$target" && pwd)
  else
    local dir; dir="$(dirname "$target")"
    local base; base="$(basename "$target")"
    (cd "$dir" && printf "%s/%s\n" "$(pwd)" "$base")
  fi
}

if command -v realpath >/dev/null 2>&1; then
  IN_ABS="$(realpath "$INPUT_FILE")"
  OUT_ABS="$(realpath "$OUTPUT_DIR")"
else
  IN_ABS="$(abspath "$INPUT_FILE")"
  OUT_ABS="$(abspath "$OUTPUT_DIR")"
fi

docker run --rm \
  --name arxiv-processor \
  -v "$IN_ABS":/data/input/queries.txt:ro \
  -v "$OUT_ABS":/data/output \
  arxiv-processor:latest