#!/bin/bash
# Variants of one sample without navigation, for the MitoGEx desktop window.
# Usage: web_variants.sh <mitogex-root> <sample> > variants_<sample>.html

# shellcheck disable=SC2034  # read by report_lib.sh
BASE_DIR="$1"
SAMPLE="$2"
# shellcheck source=report_lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/report_lib.sh"

page_open "$SAMPLE variants - MitoGEx"
cat <<EOF
<main class="work"><section>
<h1 class="sr">$(html_text "$SAMPLE") variants</h1>
EOF
variant_section "$SAMPLE"
echo '</section></main>'
page_close
