#!/bin/bash
set -euo pipefail
shopt -s nullglob

# shellcheck source-path=SCRIPTDIR source=samples.sh
source "$(dirname "${BASH_SOURCE[0]}")/samples.sh"

base_dir="$1"
input_dir="${3%/}"
file_log_dir="$base_dir/Software/file_log"

mkdir -p "$file_log_dir"

rm -f \
    "$file_log_dir/file_log.txt" \
    "$file_log_dir/all_file_log.txt" \
    "$file_log_dir/file_log_R1.txt" \
    "$file_log_dir/file_log_R2.txt"

for file1 in "$input_dir"/*; do
    if [[ -f "$file1" ]]; then
        if [[ "$file1" == *.fastq.gz ]] || [[ "$file1" == *.fastq ]] || [[ "$file1" == *.fq.gz ]] || [[ "$file1" == *.fq ]] || [[ "$file1" == *.bam ]]; then
            echo "$file1" >> "$file_log_dir/all_file_log.txt"
        else
            echo "Not a valid file type: $file1"
        fi
        case "$(read_number "$file1")" in
            1)
                echo "$file1" >> "$file_log_dir/file_log.txt"
                echo "$file1" >> "$file_log_dir/file_log_R1.txt"
                ;;
            2) echo "$file1" >> "$file_log_dir/file_log_R2.txt" ;;
        esac
    fi
done
