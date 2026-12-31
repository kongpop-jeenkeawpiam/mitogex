#!/bin/bash
# Writes every MitoGEx report page again from the results already on disk.
# The desktop app runs it after a run with chosen steps, and from File > Rebuild report pages.
# Usage: webIndex_rCRS.sh <mitogex-root>
set -eo pipefail

ROOT="${1:?Usage: webIndex_rCRS.sh <mitogex-root>}"
WEB="$ROOT/Software/scripts/Web"
OUT="$ROOT/Results/Web"
shopt -s nullglob
mkdir -p "$OUT"

# Write beside the old page first, so a failure never leaves a half-written report.
page() {
    local target="$1"
    shift
    bash "$@" > "$target.new"
    mv "$target.new" "$target"
    echo "Wrote $target"
}

haplogroups=("$ROOT/Results/Haplogroup"/*.txt)
if [ "${#haplogroups[@]}" -gt 0 ]; then
    page "$OUT/haplogroup.html" "$WEB/web_haplogroup.sh" "$ROOT"
fi

for contree in "$ROOT/Results/Phylogenetic/"*.fasta.contree; do
    page "$ROOT/Results/Phylogenetic/tree.html" "$WEB/web_tree.sh" "$ROOT" "$(basename "$contree" .fasta.contree)" "$contree"
done

for file in "$ROOT/Results/ANNOVAR"/*.hg38_multianno_clean.txt; do
    sample=$(basename "$file" .hg38_multianno_clean.txt)
    page "$OUT/sample_$sample.html" "$WEB/web_sample.sh" "$ROOT" "$sample"
    page "$OUT/variants_$sample.html" "$WEB/web_variants.sh" "$ROOT" "$sample"
done

page "$OUT/index.html" "$WEB/web_index.sh" "$ROOT"
