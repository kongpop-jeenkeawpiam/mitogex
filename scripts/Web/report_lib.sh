#!/bin/bash
# Shared parts of the MitoGEx report pages. Source this file, do not run it.
#
# Every page inlines its styles, scripts and font, so a report is one file that
# opens without a network and can be sent to someone on its own.
#
# REPORT_ONLINE=1 writes links for Results/Web_online, where collect_web.sh
# copies every report next to the pages. Otherwise links are relative to
# Results/Web, so the Results folder can be moved or mounted anywhere.

REPORT_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPORT_ASSETS="$REPORT_LIB_DIR/assets"

# html_text <text>: escape text for HTML content and attributes.
# Pages call this for every sample, so it runs in the shell itself. The replacements are
# quoted because bash 5.2 reads a bare & as the matched text.
html_text() {
    local text="$1"
    text=${text//&/"&amp;"}
    text=${text//</"&lt;"}
    text=${text//>/"&gt;"}
    text=${text//\"/"&quot;"}
    text=${text//\'/"&#39;"}
    printf '%s' "$text"
}

# json_text <text>: a quoted JSON string that is safe inside a <script> element.
json_text() {
    # The C locale makes the control characters a plain range of bytes.
    local LC_ALL=C text="$1"
    text=${text//\\/"\\\\"}
    text=${text//\"/"\\\""}
    text=${text//</"\\u003c"}
    text=${text//[$'\001'-$'\037']/ }
    printf '"%s"' "$text"
}

icon() {
    printf '<svg class="icon" aria-hidden="true"><use href="#i-%s"/></svg>' "$1"
}

# page_open <title> [html attributes]
page_open() {
    cat <<EOF
<!DOCTYPE html>
<html lang="en"${2:+ $2}>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$(html_text "$1")</title>
<script>if (/JavaFX/.test(navigator.userAgent)) document.documentElement.classList.add('in-app'); if (self !== top) document.documentElement.classList.add('framed');</script>
<style>
EOF
    cat "$REPORT_ASSETS/fonts.css" "$REPORT_ASSETS/report.css"
    printf '</style>\n</head>\n<body%s>\n' "${BODY_CLASS:+ class=\"$BODY_CLASS\"}"
    cat <<'EOF'
<svg width="0" height="0" style="position:absolute" aria-hidden="true">
<symbol id="i-search" viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/></symbol>
<symbol id="i-export" viewBox="0 0 24 24"><path d="M12 3v12M7 10.5l5 5 5-5M4 20h16"/></symbol>
<symbol id="i-columns" viewBox="0 0 24 24"><path d="M4 4h16v16H4zM10 4v16M15 4v16"/></symbol>
<symbol id="i-open" viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/></symbol>
<symbol id="i-down" viewBox="0 0 24 24"><path d="M5 9l7 7 7-7"/></symbol>
<symbol id="i-up" viewBox="0 0 24 24"><path d="M12 20V5M5 12l7-7 7 7"/></symbol>
<symbol id="i-to" viewBox="0 0 24 24"><path d="M4 12h15M13 6l6 6-6 6"/></symbol>
<symbol id="i-menu" viewBox="0 0 24 24"><path d="M4 7h16M4 12h16M4 17h16"/></symbol>
</svg>
EOF
}

# topbar <title> <link to the sample list>: brand and way back for pages opened on their own.
topbar() {
    printf '<header class="topbar"><a class="wordmark" href="%s">MitoGEx</a><p>%s</p><a class="back" href="%s">Sample list</a></header>\n' \
        "$2" "$(html_text "$1")" "$2"
}

# page_close [extra script file]
page_close() {
    echo '<script>'
    cat "$REPORT_ASSETS/report.js"
    echo '</script>'
    if [ -n "${1:-}" ]; then
        echo '<script>'
        cat "$REPORT_ASSETS/$1"
        echo '</script>'
    fi
    echo '</body>'
    echo '</html>'
}

# export_menu [with-columns]
export_menu() {
    if [ -n "${1:-}" ]; then
        cat <<EOF
<div class="menu push"><button type="button" class="btn" aria-expanded="false">$(icon columns)Columns</button><div class="menu-list" data-columns hidden></div></div>
<div class="menu">
EOF
    else
        echo '<div class="menu push">'
    fi
    cat <<EOF
<button type="button" class="btn" aria-expanded="false">$(icon export)Export</button>
<div class="menu-list" hidden>
<button type="button" data-export="copy">Copy table</button>
<button type="button" data-export="xlsx">Save as Excel (.xlsx)</button>
<button type="button" data-export="csv">Save as CSV</button>
<button type="button" data-export="print">Print or save as PDF</button>
</div></div>
EOF
}

# rail_link <pane id> <label> <page title> <file under Results> <online href> [source]
# The pipeline writes the haplogroup page after this one, so its link looks for the
# Haplogrep result (source) instead of the finished page.
rail_link() {
    local href="../$4" note=""
    [ "${REPORT_ONLINE:-}" = 1 ] && href="$5"
    compgen -G "$BASE_DIR/Results/${6:-$4}" >/dev/null || note="<small>Not made when this page was written</small>"
    printf '<li><a href="#%s" data-pane="%s" data-title="%s" data-src="%s">%s%s</a></li>\n' \
        "$1" "$1" "$(html_text "$3")" "$(html_text "$href")" "$(html_text "$2")" "$note"
}

# rail_cohort: links to the reports that cover every sample.
rail_cohort() {
    echo '<h2>All samples</h2><ul>'
    rail_link multiqc "Read quality" "Read quality, all samples (MultiQC)" "MultiQC/multiqc_report.html" "multiqc_report.html"
    rail_link multisample-qc "Alignment quality" "Alignment quality, all samples (Qualimap)" "MultiSample_QC/multisampleBamQcReport.html" "MultiSample_QC/multisampleBamQcReport.html"
    rail_link haplogroups "Haplogroups" "Haplogroups" "Web/haplogroup.html" "haplogroup.html" "Haplogroup/*.txt"
    rail_link tree "Phylogenetic tree" "Phylogenetic tree" "Phylogenetic/tree.html" "tree.html"
    echo '</ul>'
}

# pane: where the reports named in the rail open.
report_pane() {
    cat <<EOF
<section id="pane" hidden>
<div class="head"><h1></h1><a href="#" target="_blank" rel="noopener">Open in a new tab</a></div>
<iframe class="pane-frame" title="Report"></iframe>
</section>
EOF
}

# variant_section <sample>: genome line, filters, table and its data.
variant_section() {
    local sample="$1" clean="$BASE_DIR/Results/ANNOVAR/$1.hg38_multianno_clean.txt"
    if [ ! -f "$clean" ]; then
        cat <<EOF
<div class="empty"><h2>No annotated variants for $(html_text "$sample")</h2>
<p>The annotation step has not written a result for this sample. Run variant calling and variant annotation, then open this page again.</p></div>
EOF
        return
    fi
    if [ "$(awk 'NR > 1 && NF { n++ } END { print n + 0 }' "$clean")" -eq 0 ]; then
        cat <<EOF
<div class="empty"><h2>No variants found in $(html_text "$sample")</h2>
<p>Annotation finished and the result is empty: this sample matches the reference at every position that was called.</p></div>
EOF
        return
    fi
    cat <<EOF
<div class="line" id="line"></div>
<div class="bar">
<label class="field">$(icon search)<span class="sr">Search variants</span><input type="search" placeholder="Search position, gene or disease"></label>
<button type="button" class="btn" data-filter="disease" aria-pressed="false">With disease record</button>
<button type="button" class="btn" data-filter="pass" aria-pressed="false">PASS only</button>
<span class="quiet num" role="status" data-status></span>
$(export_menu columns)
</div>
<div class="table-wrap" role="region" aria-label="Variants" tabindex="0">
<table id="variants" class="stackable">
<caption class="sr">Variants found in $(html_text "$sample")</caption>
<thead><tr>
<th scope="col" data-fixed><span class="sr">Details</span></th>
<th scope="col" data-sort="number" data-fixed aria-sort="ascending">Position</th>
<th scope="col" data-sort="text">Change</th>
<th scope="col" data-sort="text">Gene</th>
<th scope="col" data-sort="number">Heteroplasmy</th>
<th scope="col" data-sort="text">MITOMAP disease</th>
<th scope="col" data-sort="text">MITOMAP status</th>
<th scope="col" data-sort="text">Filter</th>
<th scope="col" data-sort="number">References</th>
</tr></thead>
<tbody>
EOF
    awk -v mode=rows -f "$REPORT_LIB_DIR/variants.awk" "$clean"
    cat <<EOF
</tbody></table></div>
<div class="empty" data-empty hidden><h2>No variants match</h2><p>Change the search, or <button type="button" class="btn" data-clear>Clear search and filters</button></p></div>
<script type="application/json" id="variant-data">
{"sample":$(json_text "$sample"),"online":$([ "${REPORT_ONLINE:-}" = 1 ] && echo true || echo false),"rows":[
EOF
    awk -v mode=json -f "$REPORT_LIB_DIR/variants.awk" "$clean"
    echo ']}</script>'
}
