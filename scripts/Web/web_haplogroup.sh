#!/bin/bash
# Haplogroups across all samples. Also writes Results/exported_haplogroup_data.txt.
# Usage: web_haplogroup.sh <mitogex-root> > haplogroup.html

BASE_DIR="$1"
TARGET_DIR="$BASE_DIR/Results/Haplogroup"
OUTPUT_FILE="$BASE_DIR/Results/exported_haplogroup_data.txt"
TREE_FILE="$BASE_DIR/Software/haplogrep3/trees/phylotree-fu-rcrs/1.2/tree.yaml"
# shellcheck source=report_lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/report_lib.sh"
shopt -s nullglob

# Population frequencies come with Haplogrep's tree. The page still works without them.
FREQUENCIES=""
if [ -f "$TREE_FILE" ] && command -v yq >/dev/null 2>&1; then
    FREQUENCIES=$(yq -r '.clusters[] | select(.frequencies != null) | .label as $l | .frequencies | to_entries | map("\($l),\(.key)=\(.value)") | .[]' "$TREE_FILE" 2>/dev/null |
        awk -F'[,=]' 'NF == 3 { printf "%s[\"%s\",\"%s\",%s]", (n++ ? "," : ""), $1, $2, $3 + 0 }')
fi

# result <haplogrep file> <qc file>: what the page shows of one sample, from the second line of
# both quoted, tab-separated files. Splits on quote-tab-quote, because the messages in the quality
# file hold tabs of their own. Separated by \037 because read would join empty fields at a tab.
result() {
    awk -F'"\t"' 'FNR == 2 {
            for (i = 1; i <= NF; i++) gsub(/["\r]/, "", $i)
            if (FILENAME == ARGV[1]) { name = $2; quality = $4; range = $5 } else { missing = $5; private = $6 }
        }
        END { OFS = "\037"; print name, quality, sprintf("%.4f", quality * 100), range, missing, private }' "$@" 2>/dev/null
}

ROWS=""
SAMPLES_JSON=""
printf 'Sample_Name\tHaplogroup\tQuality\tCoverage\tMissing_Mutations\tGlobal_Private_Mutations\n' > "$OUTPUT_FILE"
dash='<span class="none">–</span>'
for FILE in "$TARGET_DIR"/*.txt; do
    [[ "$FILE" == *.qc.txt ]] && continue
    SAMPLE=${FILE##*/}
    SAMPLE=${SAMPLE%.txt}
    QC="$TARGET_DIR/$SAMPLE.qc.txt"
    [ -f "$QC" ] || QC=/dev/null
    IFS=$'\037' read -r HAPLOGROUP QUALITY PERCENT RANGE MISSING PRIVATE < <(result "$FILE" "$QC")
    RANGE=${RANGE#1-}
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$SAMPLE" "$HAPLOGROUP" "$PERCENT" "$RANGE" "$MISSING" "$PRIVATE" >> "$OUTPUT_FILE"
    [ -n "$HAPLOGROUP" ] && SAMPLES_JSON+="${SAMPLES_JSON:+,}$(json_text "$HAPLOGROUP")"
    show() { if [ -n "$1" ]; then html_text "$1"; else printf '%s' "$dash"; fi; }
    ROWS+="<tr><th scope=\"row\" data-l=\"Sample\"><b>$(html_text "$SAMPLE")</b></th>
<td data-l=\"Haplogroup\">$(show "$HAPLOGROUP")</td>
<td data-l=\"Quality\" data-v=\"$QUALITY\" data-x=\"$QUALITY\"><span class=\"level num\"><i style=\"--v:${QUALITY:-0}\"></i>$(show "$QUALITY")</span></td>
<td class=\"num\" data-l=\"Coverage\">$(show "$RANGE")</td>
<td data-l=\"Missing mutations\">$(show "$MISSING")</td>
<td data-l=\"Global private mutations\">$(show "$PRIVATE")</td></tr>
"
done

page_open "Haplogroups - MitoGEx"
topbar "Haplogroups" "index.html"
echo '<main class="work">'
if [ -z "$ROWS" ]; then
    cat <<'EOF'
<div class="empty"><h2>No haplogroups yet</h2>
<p>Haplogrep 3 has not written a result. Run the haplogroup step, then open this page again.</p></div>
EOF
else
    cat <<EOF
<section>
<div class="head"><h1 style="font-size:1.5rem">Haplogroup distribution</h1>
<div class="seg" role="radiogroup" aria-label="Group samples by">
<label><input type="radio" name="view" value="clusters" checked><span>Clusters</span></label>
<label><input type="radio" name="view" value="haplogroups"><span>Haplogroups</span></label>
</div></div>
<ul class="legend" id="population-legend" hidden></ul>
<div class="table-wrap" id="distribution"></div>
EOF
    [ -z "$FREQUENCIES" ] && echo '<p class="quiet" style="margin-top:12px">Population frequencies are not shown because the Haplogrep tree file could not be read.</p>'
    cat <<EOF
</section>
<section class="section">
<h2>Samples</h2>
<div class="bar">
<label class="field">$(icon search)<span class="sr">Search samples</span><input type="search" placeholder="Search sample or haplogroup"></label>
<span class="quiet num" role="status" data-status></span>
$(export_menu)
</div>
<div class="table-wrap" role="region" aria-label="Haplogroup of each sample" tabindex="0">
<table id="haplogroup-samples" class="stackable">
<caption class="sr">Haplogroup of each sample</caption>
<thead><tr>
<th scope="col" data-sort="text">Sample</th>
<th scope="col" data-sort="text">Haplogroup</th>
<th scope="col" data-sort="number">Quality</th>
<th scope="col" data-sort="text">Coverage</th>
<th scope="col" data-sort="text">Missing mutations</th>
<th scope="col" data-sort="text">Global private mutations</th>
</tr></thead>
<tbody>
$ROWS</tbody></table></div>
<div class="empty" data-empty hidden><h2>No samples match</h2><p>Change the search, or <button type="button" class="btn" data-clear>Clear search</button></p></div>
</section>
<script type="application/json" id="haplogroup-data">{"samples":[$SAMPLES_JSON],"frequencies":[$FREQUENCIES]}</script>
EOF
fi
echo '</main>'
page_close
