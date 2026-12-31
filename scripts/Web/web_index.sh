#!/bin/bash
# Start page of a report set: every sample, its haplogroup and where its variants sit.
# Usage: web_index.sh <mitogex-root> > index.html

BASE_DIR="$1"
TARGET_DIR="$BASE_DIR/Results/ANNOVAR"
# shellcheck source=report_lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/report_lib.sh"

shopt -s nullglob
FILES=("$TARGET_DIR"/*.hg38_multianno.txt)

page_open "Samples - MitoGEx"
cat <<EOF
<div class="shell">
<header class="rail">
<a class="wordmark" href="index.html">MitoGEx</a>
<button type="button" class="btn menu-btn" aria-expanded="false">$(icon menu)Reports</button>
<nav aria-label="Reports">
<ul style="margin-top:18px"><li><a href="#" data-home>Sample list</a></li></ul>
EOF
rail_cohort
cat <<EOF
</nav></header>
<main class="work">
<section id="home">
<div class="head"><h1>Samples</h1></div>
EOF

if [ "${#FILES[@]}" -eq 0 ]; then
    cat <<'EOF'
<div class="empty"><h2>No samples have been annotated yet</h2>
<p>Samples appear here after variant calling and variant annotation finish.</p></div>
EOF
else
    cat <<EOF
<div class="bar">
<label class="field">$(icon search)<span class="sr">Search samples</span><input type="search" placeholder="Search sample or haplogroup"></label>
<button type="button" class="btn" data-filter="confirmed" aria-pressed="false">With MITOMAP confirmed variants</button>
<span class="quiet num" role="status" data-status></span>
$(export_menu)
</div>
<div class="table-wrap" role="region" aria-label="Samples" tabindex="0">
<table id="samples" class="stackable">
<caption class="sr">Samples in this report</caption>
<thead><tr>
<th scope="col" data-sort="text">Sample</th>
<th scope="col" data-sort="text">Haplogroup</th>
<th scope="col" data-sort="number">Variants</th>
<th scope="col" data-sort="number">MITOMAP confirmed</th>
<th scope="col" data-noexport style="width:46%">Position on the genome</th>
</tr></thead>
<tbody>
EOF
    LINES_JSON=""
    for FILE in "${FILES[@]}"; do
        SAMPLE=$(basename "$FILE" .hg38_multianno.txt)
        CLEAN="$TARGET_DIR/$SAMPLE.hg38_multianno_clean.txt"
        HAPLOGROUP=$(awk -F'\t' 'NR==2 {print $2}' "$BASE_DIR/Results/Haplogroup/$SAMPLE.txt" 2>/dev/null | tr -d '"\r')
        if [ -f "$CLEAN" ]; then
            read -r TOTAL CONFIRMED < <(awk -v mode=count -f "$REPORT_LIB_DIR/variants.awk" "$CLEAN")
            LINES_JSON+="${LINES_JSON:+,}$(json_text "$SAMPLE"):[$(awk -v mode=line -f "$REPORT_LIB_DIR/variants.awk" "$CLEAN")]"
        else
            # The first line of an ANNOVAR table is its header.
            TOTAL=$(awk 'NR > 1 && NF { n++ } END { print n + 0 }' "$FILE")
            CONFIRMED=""
        fi
        NAME=$(html_text "$SAMPLE")
        cat <<EOF
<tr data-confirmed="${CONFIRMED:-0}" data-find="$NAME $(html_text "$HAPLOGROUP")">
<th scope="row" data-l="Sample"><a href="sample_$NAME.html"><b>$NAME</b></a></th>
<td data-l="Haplogroup">$([ -n "$HAPLOGROUP" ] && html_text "$HAPLOGROUP" || echo '<span class="none">–</span>')</td>
<td class="num" data-l="Variants">$TOTAL</td>
<td class="num" data-l="MITOMAP confirmed">${CONFIRMED:-<span class="none">–</span>}</td>
<td class="wide" data-l="Position on the genome"><div class="mini" data-sample="$NAME"></div></td></tr>
EOF
    done
    cat <<EOF
</tbody></table></div>
<div class="empty" data-empty hidden><h2>No samples match</h2><p>Change the search, or <button type="button" class="btn" data-clear>Clear search and filters</button></p></div>
<ul class="legend" id="line-key" aria-label="Line colours" style="margin-top:16px"></ul>
<p class="quiet" style="max-width:72ch">Large stops have a MITOMAP disease record. Confirmed counts variants whose MITOMAP status is Cfrm.</p>
<script type="application/json" id="sample-lines">{$LINES_JSON}</script>
EOF
fi
echo '</section>'
report_pane
echo '</main></div>'
page_close
