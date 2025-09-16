#!/bin/bash
set -e

OUTDIR="output"
./run.sh queries.txt $OUTDIR

echo "Checking outputs..."
test -f "$OUTDIR/papers.json" || { echo "papers.json missing"; exit 1; }
test -f "$OUTDIR/corpus_analysis.json" || { echo "corpus_analysis.json missing"; exit 1; }
test -f "$OUTDIR/processing.log" || { echo "processing.log missing"; exit 1; }

echo "All outputs present."