#!/bin/bash
# Report page for one sample: its variants, with every other report one click away.
# Usage: web_sample.sh <mitogex-root> <sample> > sample_<sample>.html

BASE_DIR="$1"
SAMPLE="$2"
# shellcheck source=report_lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/report_lib.sh"

page_open "$SAMPLE variants - MitoGEx"
cat <<EOF
<div class="shell">
<header class="rail">
<a class="wordmark" href="index.html">MitoGEx</a>
<button type="button" class="btn menu-btn" aria-expanded="false">$(icon menu)Reports</button>
<nav aria-label="Reports">
<ul style="margin-top:18px"><li><a href="index.html">Sample list</a></li></ul>
<h2>$(html_text "$SAMPLE")</h2><ul>
<li><a href="#" data-home>Variants</a></li>
EOF
[ -f "$BASE_DIR/Results/Fastp/$SAMPLE/$SAMPLE.html" ] &&
    rail_link fastp "Read quality (fastp)" "$SAMPLE read quality (fastp)" "Fastp/$SAMPLE/$SAMPLE.html" "$SAMPLE.html"
# FastQC names its report after the read file, which may end in _1, _R1 or _R1_001.
for read in 1 2; do
    for end in "$read" "R$read" "R${read}_001"; do
        if [ -f "$BASE_DIR/Results/FastQC/$SAMPLE/${SAMPLE}_${end}_fastqc.html" ]; then
            rail_link "fastqc-$read" "Read quality, read $read (FastQC)" "$SAMPLE read $read quality (FastQC)" \
                "FastQC/$SAMPLE/${SAMPLE}_${end}_fastqc.html" "${SAMPLE}_${end}_fastqc.html"
            break
        fi
    done
done
rail_link alignment "Alignment quality" "$SAMPLE alignment quality (Qualimap)" \
    "AlignmentQuality/$SAMPLE/qualimapReport.html" "AlignmentQuality/$SAMPLE/qualimapReport.html"
echo '</ul>'
rail_cohort
cat <<EOF
</nav></header>
<main class="work">
<section id="home">
<div class="head"><h1>$(html_text "$SAMPLE")</h1><p class="quiet">Variants against GRCh38 chrM</p></div>
EOF
variant_section "$SAMPLE"
echo '</section>'
report_pane
echo '</main></div>'
page_close
