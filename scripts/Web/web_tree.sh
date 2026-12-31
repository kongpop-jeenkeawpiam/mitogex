#!/bin/bash
# Interactive phylogenetic tree from an IQ-TREE consensus file.
# Usage: web_tree.sh <mitogex-root> <project> <contree-file> > tree.html

BASE_DIR="$1"
TREE_FILE="$3"
# shellcheck source=report_lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/report_lib.sh"
shopt -s nullglob
INDEX="../Web/index.html"
[ "${REPORT_ONLINE:-}" = 1 ] && INDEX="index.html"

if [ ! -f "$TREE_FILE" ]; then
    echo "Error: File '$TREE_FILE' not found." >&2
    page_open "Phylogenetic tree - MitoGEx"
    topbar "Phylogenetic tree" "$INDEX"
    cat <<'EOF'
<main class="work"><div class="empty"><h2>No tree to show</h2>
<p>IQ-TREE has not written a consensus tree. A tree needs at least three samples with haplogroup results.</p></div></main>
EOF
    page_close
    exit 0
fi

GROUPS_JSON=""
for FILE in "$BASE_DIR/Results/Haplogroup"/*.txt; do
    [[ "$FILE" == *.qc.txt ]] && continue
    HAPLOGROUP=$(awk -F'\t' 'NR == 2 { gsub(/["\r]/, "", $2); print $2 }' "$FILE")
    [ -n "$HAPLOGROUP" ] && GROUPS_JSON+="${GROUPS_JSON:+,}$(json_text "$(basename "$FILE" .txt)"):$(json_text "$HAPLOGROUP")"
done

BODY_CLASS="tree-body" page_open "Phylogenetic tree - MitoGEx" 'data-tree="1"'
topbar "Phylogenetic tree" "$INDEX"
cat <<EOF
<main class="tree-page">
<header>
<h1 class="sr">Phylogenetic tree</h1>
<div class="bar">
<label class="field">$(icon search)<span class="sr">Find a sample</span><input type="search" id="find" placeholder="Find sample or haplogroup"></label>
<label><span class="sr">Layout</span><select id="layout"><option value="radial">Radial</option><option value="rectangular">Rectangular</option><option value="circular">Circular</option><option value="diagonal">Diagonal</option></select></label>
<label class="check"><input type="checkbox" id="support" checked>Bootstrap support</label>
$([ -n "$GROUPS_JSON" ] && echo '<label class="check"><input type="checkbox" id="groups" checked>Haplogroups</label>')
<span class="quiet num" role="status" data-status></span>
<div class="push" style="display:flex;flex-wrap:wrap;gap:8px"><button type="button" class="btn" id="zoom-out">Zoom out</button><button type="button" class="btn" id="zoom-in">Zoom in</button><button type="button" class="btn" id="fit">Fit</button>
<div class="menu"><button type="button" class="btn" aria-expanded="false">$(icon export)Export</button><div class="menu-list" hidden><button type="button" id="save-png">Save as PNG</button><button type="button" id="save-svg">Save as SVG</button></div></div></div>
</div>
</header>
<svg id="tree" tabindex="0" role="img" aria-label="Phylogenetic tree. Drag or use the arrow keys to move, plus and minus to zoom, zero to fit."></svg>
</main>
<script type="application/json" id="tree-data">{"newick":$(json_text "$(tr -d '\r\n' < "$TREE_FILE")"),"haplogroups":{$GROUPS_JSON}}</script>
EOF
page_close tree.js
