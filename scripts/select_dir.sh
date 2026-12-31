#!/bin/bash
set -euo pipefail
shopt -s nullglob

base_dir="$1"
input_dir="$3"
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
    fi
done

for file2 in "$input_dir"/*_1*.gz "$input_dir"/*_1*.fastq "$input_dir"/*_1*.fq; do
    if [[ -f "$file2" ]]; then
        echo "$file2" >> "$file_log_dir/file_log.txt"
        echo "$file2" >> "$file_log_dir/file_log_R1.txt"
    fi
done

for file4 in "$input_dir"/*_2*.gz "$input_dir"/*_2*.fastq "$input_dir"/*_2*.fq; do
    if [[ -f "$file4" ]]; then
        echo "$file4" >> "$file_log_dir/file_log_R2.txt"
    fi
done
