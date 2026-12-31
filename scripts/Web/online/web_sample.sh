#!/bin/bash
# Sample page for the shared online copy: links point at files beside the page,
# and reference titles are loaded from the server.
# Usage: online/web_sample.sh <mitogex-root> <sample> > sample_<sample>.html

REPORT_ONLINE=1 exec bash "$(dirname "${BASH_SOURCE[0]}")/../web_sample.sh" "$@"
